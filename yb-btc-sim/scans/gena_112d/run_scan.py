"""Run grids on Generator A's paths and the real tapes (scans/gena_112d/common.py): per path, build its 1 s feed and 12 s
tape once, run fxopt for each grid, keep run.json + results.npz (and the hourly path) under results/raw-<grid>/<id>/,
delete the inputs. Paths done for every grid are skipped, so a run can be restarted. Generator A reads its source
arrays from the cluster's shared /home (/home/george/derived/reversals/btc_eth_paths/native), so this runs there:

  on one machine:  .venv/bin/python scans/gena_112d/run_scan.py --ids all --procs 4 --workers 8
  over blades:     .venv/bin/python scans/gena_112d/run_scan.py --ids all --dispatch blade-a4,blade-a5 \\
                       --procs 4 --workers 8      (whole starts per host; nice 19; logs in results/logs/<host>.log)
  some grids:      --grids refill,fee2 (default refill,refillh,fee2,ema2)

--ids: all (every start, s = 0 .. 50), or ids / ranges of ids (100 k + s). Generator A fits its donor law once per start
and process (about 10 s), so a dispatch hands each host whole starts and a host runs them in order.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import ALL_IDS, DAYS, DEFAULT_GRIDS, DONORS, GENA_DIR, H, STARTS, GenASpec, split  # noqa: E402
from runner import EVALUATOR, FXOPT_CMD, ROOT, SCRATCH, evaluator_wrapper, parse_ids  # noqa: E402
from windows import CACHE, E0, E1, Window, config_for, write_inputs  # noqa: E402

SPECS: list[GenASpec] = []
WRAPPERS: dict[str, Path] = {}  # grid -> its evaluator behind the wrapper


def done(i: int, spec: GenASpec) -> bool:
    return (spec.raw / f"{i:04d}" / "results.npz").exists()


def real_log(t0: int) -> np.ndarray:
    """ln BTCUSDT at t0 + s, s = 0 .. H * 3600: the close of the kline of second t0 + s - 1 (synth/windows.py)."""
    close = np.memmap(CACHE, mode="r", dtype=np.float64, shape=(E1 - E0,))
    a = t0 - 1 - E0
    L = np.log(np.asarray(close[a:a + H * 3600 + 1]))
    assert not np.isnan(L).any(), f"{t0}: missing klines"
    return L


def gena_log(t0: int, seed: int) -> tuple[np.ndarray, dict]:
    """ln BTC of Generator A seed `seed` over the window (H * 3600 + 1 seconds from t0) and a lineage summary."""
    if str(GENA_DIR) not in sys.path:
        sys.path.insert(0, str(GENA_DIR))
    from calendar_blocks import generate
    p = generate(t0, DAYS, seed, DONORS)
    S = np.log(p.close[:, 0])
    blocks = p.lineage["blocks"]
    info = {"p0_gena": float(p.close[0, 0]),
            "continuation": float(np.mean([b["continuation"] for b in blocks if b["continuation_eligible"]])),
            "max_week_share": float(p.lineage["max_single_source_week_share"]),
            "drift_per_s": float(p.lineage["fitted_parameters"]["drift_per_second"][0])}
    return S, info


def run_one(task: tuple[int, int]) -> str:
    i, workers = task
    todo = [spec for spec in SPECS if not done(i, spec)]
    if not todo:
        return f"{i:04d}: already done"
    t0 = time.time()
    k, s = split(i)
    start = STARTS[k]
    win = Window(f"g{k:02d}", start, H)
    L = real_log(start)
    info = {}
    if s == 0:
        S = L
    else:
        S, info = gena_log(start, s - 1)
        assert len(S) == len(L), (len(S), len(L))
        info["p0_shift_bp"] = float((L[0] - S[0]) * 1e4)
        S = S - S[0] + L[0]  # open at the real tape's price (Generator A opens at the same real close)
    logp = S[::3600].copy()
    work = SCRATCH / f"gena-{i:04d}-{socket.gethostname()}-{os.getpid()}"
    shutil.rmtree(work, ignore_errors=True)
    tape, feed, template = write_inputs(win, S, work)
    del S
    t_build = time.time() - t0
    msgs = []
    for spec in todo:
        t1 = time.time()
        cfg = work / f"grid-{spec.grid}.toml"
        cfg.write_text(spec.adapt(config_for(win, tape, feed, template, spec.run_id(i)), workers, WRAPPERS[spec.grid]))
        out = work / f"run-{spec.grid}"
        proc = subprocess.run(FXOPT_CMD + ["run", str(cfg), "--output", str(out)], capture_output=True, text=True,
                              env={**os.environ, "MPLBACKEND": "Agg"})
        if proc.returncode:
            msgs.append(f"{spec.grid} FAILED\n{proc.stdout[-1500:]}\n{proc.stderr[-3000:]}")
            continue
        dest, tmp = spec.raw / f"{i:04d}", spec.raw / f".{i:04d}.{os.getpid()}"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        for name in ("run.json", "results.npz"):
            shutil.copy2(out / name, tmp / name)
        np.savez(tmp / "hourly.npz", logp=logp.astype(np.float64))
        (tmp / "path.json").write_text(json.dumps({
            "id": i, "start_index": k, "T0": start, "T1": start + H * 3600, "kind": "real" if s == 0 else "gena",
            "seed": s - 1 if s else None, "donors": DONORS if s else None, "p0": float(np.exp(L[0])), **info,
            "host": socket.gethostname(), "build_s": t_build, "run_s": time.time() - t1}))
        shutil.rmtree(dest, ignore_errors=True)
        tmp.rename(dest)
        shutil.rmtree(out, ignore_errors=True)
        msgs.append(f"{spec.grid} {time.time() - t1:.0f}s")
    shutil.rmtree(work, ignore_errors=True)
    return f"{i:04d}: built {t_build:.0f}s, " + ", ".join(msgs) + f" on {socket.gethostname()}"


def local(ids: list[int], procs: int, workers: int) -> None:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    WRAPPERS.update({spec.grid: evaluator_wrapper(spec.evaluator or EVALUATOR) for spec in SPECS})
    todo = sorted(i for i in ids if not all(done(i, spec) for spec in SPECS))
    first = datetime.fromtimestamp(STARTS[split(todo[0])[0]], timezone.utc) if todo else None
    print(f"{socket.gethostname()}: {HERE.name} grids {','.join(sp.grid for sp in SPECS)}: {len(todo)} paths to run "
          f"({len(ids) - len(todo)} done){f', from the start {first:%Y-%m-%d}' if first else ''}, {procs} at a time, "
          f"{max(1, workers // procs)} evaluators each", flush=True)
    with mp.get_context("fork").Pool(procs) as pool:  # in id order: the processes share a start's donor fit
        for msg in pool.imap_unordered(run_one, [(i, max(1, workers // procs)) for i in todo]):
            print(time.strftime("%H:%M:%S"), msg, flush=True)


def dispatch(ids: list[int], hosts: list[str], procs: int, workers: int) -> None:
    logs = HERE / "results" / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    starts = sorted({split(i)[0] for i in ids})
    for j, host in enumerate(hosts):
        mine = [i for i in ids if starts.index(split(i)[0]) % len(hosts) == j]
        if not mine:
            continue
        cmd = (f"cd {ROOT} && setsid -f nice -n 19 {sys.executable} {Path(__file__).resolve()} "
               f"--grids {','.join(sp.grid for sp in SPECS)} --ids {','.join(map(str, mine))} --procs {procs} "
               f"--workers {workers} < /dev/null >> {logs}/{host}.log 2>&1")  # append: a redispatch keeps the log
        subprocess.run(["ssh", "-n", "-o", "BatchMode=yes", host, cmd], check=True, timeout=60)
        print(f"{host}: {len(mine)} paths (starts {sorted({split(i)[0] for i in mine})}), log {logs}/{host}.log")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ids", default="all")
    ap.add_argument("--grids", default=",".join(DEFAULT_GRIDS))
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--dispatch", default="", help="comma-separated hosts; whole starts per host")
    args = ap.parse_args()
    SPECS.extend(GenASpec(g) for g in args.grids.split(","))
    ids = ALL_IDS if args.ids == "all" else parse_ids(args.ids)
    if args.dispatch:
        dispatch(ids, args.dispatch.split(","), args.procs, args.workers)
    else:
        local(ids, args.procs, args.workers)


if __name__ == "__main__":
    main()
