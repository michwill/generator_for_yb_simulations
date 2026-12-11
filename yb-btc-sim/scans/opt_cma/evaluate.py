"""Evaluate one generation's candidates on paths. For each path id: build its 1 s feed and 12 s tape, run fxopt with
the candidates x the base-fee sweep as one grid (or the candidates alone, each at its own fee, when the generation
has no fees), keep the metrics the optimizer needs as <out>/<id>.npz (each an array
[candidates, fees]) and delete the inputs. Ids already done are skipped, so a run can be restarted.

  .venv/bin/python scans/opt_cma/evaluate.py --gen results/<run>/gen-0003.json --ids 1-500 --procs 6 --workers 24 \\
      --out results/<run>/eval/gen-0003

Sources (the generation file's "source"):
  f4    F4 seeds over 2026-01-01 .. 2026-12-05 20:00 as scans/lib builds them with SCAN_END=1205 (id 0: the real tape)
  gena  Generator A windows as scans/gena_112d builds them (id 100 k + s: start k, s = 0 the real tape, else seed s - 1)
  gena2y  Generator A's full-record calendar (2024-01-02, 1033 days, full-history donors: in-sample) cropped to
        2025-01-01 .. 2026-10-31, where its history ends, 668 days, and shifted to open at the real price (id = seed + 1;
        id 0 the real tape of that window)
  genay  Generator A by year: same-year donors on the extended source (generator_a/extended, GENA_SOURCE=extended), over
        a calendar-year window (SCAN_WINDOW=y2018 .. y2026), opening at the real price (id = seed + 1; id 0 the real
        tape of the year)
F4 over 2025-01-01 .. 2026-12-05 instead: SCAN_WINDOW=2025-26; one calendar year: SCAN_WINDOW=y<year>, F4 continued from
the real price on 1 January (scans/lib/gridscan.py; before 2024-11 the real seconds need SCAN_KLINES).
The oracle feed: the path itself, or for F4 as SCAN_ORACLE sets it (scans/lib/gridscan.py: pyth, shift<+-bp>).
"""

from __future__ import annotations

import os

os.environ.setdefault("SCAN_END", "1205")  # the F4 window to 2026-12-05: read by gridscan when it is imported

import argparse  # noqa: E402
import json  # noqa: E402
import multiprocessing as mp  # noqa: E402
import shutil  # noqa: E402
import socket  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
sys.path.insert(0, str(HERE))
from runner import EVALUATOR, FXOPT_CMD, SCRATCH, evaluator_wrapper, parse_ids  # noqa: E402
from gridscan import ORACLE, ROOT, T0, VOL_LEAN, WIN, WINDOW, YEAR_WINDOW, f4_window_path, oracle_for  # noqa: E402
from windows import Library, config_for, downscale, write_inputs  # noqa: E402
from space import FEE_KEY  # noqa: E402

sys.path.insert(0, str(ROOT / "synth"))
from show import load_run  # noqa: E402

OPT_METRICS = ["yb_apy", "yb_apy_par", "yb_par_valid", "yb_trd_log_avg", "yb_pressure_frac_avg", "yb_trd_max_7d",
               "yb_trd_max", "yb_trd_final", "yb_external_growth_eth", "yb_apy_gm60", "yb_apy_gm60_worst",
               "yb_apy_gm60_floor_share",
               "max_7d_rel_price_diff", "n_rebalances", "donated_apy", "elapsed_ms",
               # the research reserve and RPF driver (patches/twocrypto-reserve.patch; -1 while off)
               "pool_reserve_avg", "pool_reserve_min", "pool_rpf_eff_avg", "pool_rpf_profit_avg",
               "pool_regime_closed_share", "pool_detached_share"]
CAND_AXIS = "opt.candidate"
GENA2Y_T0, GENA2Y_DAYS = 1735689600, 668  # 2025-01-01 .. 2026-10-31 00:00 UTC, the end of Generator A's full record
GENA_FULL = ("2024-01-02", 1033, 1704153600)  # its full-record calendar: start, days, start in s
GEN: dict = {}
LIB: Library | None = None
WRAPPER: Path | None = None
POLICY: dict | None = None  # None: the live config's report_lean; else gridscan.VOL_LEAN
REPORT_LEAN_PARAMS = 9  # report_lean's parameter count: a candidate key policy_params.N with N >= 9 is vol_lean's


def policy_of(cands: list[dict]) -> dict | None:
    """vol_lean when any candidate sets one of its own parameters (space.py: vol_e, vol_hl, vol_min_fee), else None.
    The other candidates then run with vol_lean's defaults, elasticity 0: report_lean exactly."""
    for c in cands:
        if any(k.startswith("policy_params.") and int(k.split(".")[1]) >= REPORT_LEAN_PARAMS for k in c):
            return VOL_LEAN
    return None


def padded(cands: list[dict]) -> list[dict]:
    """The candidates with the same keys, as fxopt's mapping axis needs: a policy parameter one of them leaves out at
    the policy's default (vol_lean's own ones: elasticity 0, so report_lean exactly)."""
    keys = list(dict.fromkeys(k for c in cands for k in c))
    out = []
    for c in cands:
        missing = [k for k in keys if k not in c]
        if any(not (POLICY and k.startswith("policy_params.")) for k in missing):
            raise SystemExit(f"candidates set different keys: {missing}")
        out.append({**c, **{k: POLICY["defaults"][int(k.split(".")[1])] for k in missing}})
    return out


def build_path(i: int):
    """(window, per-second log series) of path i for the generation's source."""
    if GEN["source"] == "gena":
        sys.path.insert(0, str(HERE.parent / "gena_112d"))
        from common import H as GH, STARTS, split
        from run_scan import gena_log, real_log
        from windows import Window
        k, s = split(i)
        L = real_log(STARTS[k])
        if s == 0:
            return Window(f"g{k:02d}", STARTS[k], GH), L
        S, _ = gena_log(STARTS[k], s - 1)
        return Window(f"g{k:02d}", STARTS[k], GH), S - S[0] + L[0]
    if GEN["source"] == "gena2y":
        from windows import CACHE, E0, E1, Window
        win = Window("g2y", GENA2Y_T0, GENA2Y_DAYS * 24)
        n = win.nsec + 1
        close = np.memmap(CACHE, mode="r", dtype=np.float64, shape=(E1 - E0,))
        L0 = float(np.log(close[GENA2Y_T0 - 1 - E0]))  # the real price at the start, as real_price reads it
        if i == 0:
            return win, np.log(np.asarray(close[GENA2Y_T0 - 1 - E0:GENA2Y_T0 - 1 - E0 + n]))
        sys.path.insert(0, str(HERE.parent / "gena_112d"))
        from common import GENA_DIR
        if str(GENA_DIR) not in sys.path:
            sys.path.insert(0, str(GENA_DIR))
        from calendar_blocks import generate
        start, days, t_start = GENA_FULL
        a = GENA2Y_T0 - t_start
        p = generate(start, days, i - 1, "full-history")
        S = np.log(np.array(p.close[a:a + n, 0]))
        del p
        return win, S - S[0] + L0
    if i == 0:
        return WIN, LIB.L
    if GEN["source"] == "genay":
        return WIN, genay_log(i - 1) + LIB.L[0]
    logp, sig = f4_window_path(i, float(np.exp(LIB.L[0])))
    return WIN, downscale(LIB, logp, sig, np.random.default_rng([i, 104729]))


def genay_window() -> tuple[int, int]:
    """Generator A's window for the calendar-year window: from the Monday on or before 1 January, whole weeks to cover
    the scan window."""
    monday = T0 - ((T0 // 86400 + 3) % 7) * 86400  # 1970-01-01 was a Thursday
    days = -(-(T0 + WIN.nsec - monday) // (7 * 86400)) * 7
    return monday, days


def genay_log(seed: int) -> np.ndarray:
    """ln BTC of same-year Generator A seed `seed` over the scan window, opening at 0 (the extended source)."""
    os.environ["GENA_SOURCE"] = "extended"  # read when calendar_blocks is first imported in this process
    sys.path.insert(0, str(HERE.parent / "gena_112d"))
    from common import GENA_DIR
    if str(GENA_DIR) not in sys.path:
        sys.path.insert(0, str(GENA_DIR))
    from calendar_blocks import generate
    from calendar_blocks import _constants as GC
    assert GC.EXTENDED, "calendar_blocks was imported before GENA_SOURCE=extended was set"
    origin, days = genay_window()
    a = T0 - origin
    p = generate(origin, days, seed, "same-year")
    S = np.log(np.array(p.close[a:a + WIN.nsec + 1, 0]))
    del p
    return S - S[0]


def config(win, tape: Path, feed: Path, template: Path, run_id: str, workers: int) -> str:
    """The live fxopt config on this path's inputs, with the optimizer's metrics and the candidates x fees as axes."""
    out, section = [], ""
    for line in config_for(win, tape, feed, template, run_id).splitlines():
        key = line.split("=")[0].strip()
        if line.startswith("["):
            section = line.strip()
        if POLICY and section == "[compiled_policy]" and key in ("id", "header", "parameter_names"):
            line = {"id": f'id = "{POLICY["id"]}"', "header": f'header = "{POLICY["header"]}"',
                    "parameter_names": "parameter_names = [" + ", ".join(f'"{n}"' for n in POLICY["names"]) + "]"}[key]
        elif POLICY and section == "[candidate.defaults]" and key == "policy_params":
            line = f"policy_params = {POLICY['defaults']}"
        elif key == "evaluator":
            line = f'evaluator = "{WRAPPER}"'
        elif key == "metric_fields":
            line = "metric_fields = [" + ", ".join(f'"{m}"' for m in OPT_METRICS) + "]"
        elif key == "workers":
            line = f"workers = {workers}"
        elif key == "batch_size":  # fxopt sends one batch at a time and waits for all of it: 16 cells per evaluator
            line = f"batch_size = {max(8, 16 * workers)}"  # keep them busy (8 left 10 evaluators half idle)
        out.append(line)
    cands = "[" + ", ".join("{ " + ", ".join(f'"{k}" = {float(v)!r}' for k, v in c.items()) + " }"
                            for c in padded(GEN["candidates"])) + "]"
    out += ["", "[candidate.axes]", f'"{CAND_AXIS}" = {cands}']
    if GEN["fees"]:  # none: every candidate carries its own base fee (optimize.py --fee-mode searched)
        out.append(f'"{FEE_KEY}" = {[float(f) for f in GEN["fees"]]}')
    return "\n".join(out) + "\n"


def run_one(task: tuple[int, int, Path]) -> str:
    i, workers, out_dir = task
    dest = out_dir / f"{i:04d}.npz"
    if dest.exists():
        return f"{i:4d}: already done"
    t0 = time.time()
    win, S = build_path(i)
    work = SCRATCH / f"opt-{i:04d}-{socket.gethostname()}-{os.getpid()}"
    shutil.rmtree(work, ignore_errors=True)
    oracle = oracle_for(i, S) if GEN["source"] == "f4" else None
    tape, feed, template = write_inputs(win, S, work, oracle=oracle)
    del oracle
    del S
    cfg = work / "opt.toml"
    cfg.write_text(config(win, tape, feed, template, f"opt-{i:04d}", workers))
    t_build = time.time() - t0
    proc = subprocess.run(FXOPT_CMD + ["run", str(cfg), "--output", str(work / "run")], capture_output=True, text=True,
                          env={**os.environ, "MPLBACKEND": "Agg"})
    if proc.returncode:
        shutil.rmtree(work, ignore_errors=True)
        return f"{i:4d}: FAILED\n{proc.stdout[-1500:]}\n{proc.stderr[-3000:]}"
    m = load_run(work / "run")
    n, k = len(GEN["candidates"]), max(1, len(GEN["fees"]))
    swap = bool(GEN["fees"]) and sorted([CAND_AXIS, FEE_KEY])[0] != CAND_AXIS  # fxopt orders the axes by name
    grid = lambda a: (np.asarray(a, float).reshape(k, n).T if swap else np.asarray(a, float).reshape(n, k))  # noqa: E731
    res = {name: grid(m[name]) for name in OPT_METRICS if name in m}
    tmp = out_dir / f".{i:04d}.{os.getpid()}.npz"
    np.savez(tmp, status=grid(m["status"]), host=np.array(socket.gethostname()), build_s=t_build,
             run_s=time.time() - t0 - t_build, **res)
    os.replace(tmp, dest)
    shutil.rmtree(work, ignore_errors=True)
    return f"{i:4d}: built {t_build:.0f}s, {n} x {k} cells {time.time() - t0 - t_build:.0f}s on {socket.gethostname()}"


def main() -> None:
    global LIB, WRAPPER, POLICY
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gen", required=True)
    ap.add_argument("--ids", required=True)
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    GEN.update(json.loads(Path(args.gen).read_text()))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    POLICY = policy_of(GEN["candidates"])
    WRAPPER = evaluator_wrapper(Path(POLICY["evaluator"]) if POLICY else EVALUATOR)
    if GEN["source"] in ("f4", "genay"):
        if GEN["source"] == "genay" and not YEAR_WINDOW:
            raise SystemExit(f"genay: a calendar-year window (SCAN_WINDOW=y2018 .. y2026), not {WINDOW}")
        LIB = Library.load(WIN)  # before forking: the workers share it
    elif ORACLE != "binance":
        raise SystemExit(f"SCAN_ORACLE={ORACLE}: only for F4 paths")
    ids = [i for i in parse_ids(args.ids) if not (out_dir / f"{i:04d}.npz").exists()]
    print(f"{socket.gethostname()}: {Path(args.gen).name} ({POLICY['id'] if POLICY else 'report_lean'}): "
          f"{len(GEN['candidates'])} candidates x {len(GEN['fees'])} fees "
          f"on {len(ids)} paths ({GEN['source']}), {args.procs} at a time, {max(1, args.workers // args.procs)} evaluators each",
          flush=True)
    with mp.get_context("fork").Pool(args.procs) as pool:
        for msg in pool.imap_unordered(run_one, [(i, max(1, args.workers // args.procs), out_dir) for i in ids]):
            print(time.strftime("%H:%M:%S"), msg, flush=True)


if __name__ == "__main__":
    main()
