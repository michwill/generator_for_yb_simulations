"""Run a scan's grid on each path: build its 1 s feed and 12 s tape, run fxopt locally on this machine, keep run.json +
results.npz (and the hourly path) under results/raw<suffix>/<id>/, delete the inputs. Ids already done are skipped, so
a run can be restarted. Called by each scan's run_scan.py:

  on one machine:  uv run python scans/<scan>/run_scan.py --ids 0-100 --procs 4 --workers 64
  over blades:     uv run python scans/<scan>/run_scan.py --ids 0-100 --dispatch blade-b6,blade-b8 \\
                       --procs 4 --workers 64        (ids split round-robin; nice 19; logs in results/logs<suffix>/)
  another grid / window: SCAN_GRID=<grid> SCAN_WINDOW=2025-26 uv run python scans/<scan>/run_scan.py ...

--procs paths are built and run at once on a machine, each fxopt run with --workers / --procs evaluators.
Scratch for the inputs (~0.35 GB per path in flight for 2026, ~0.75 GB from 2025): $SYNTH_SCRATCH or /tmp.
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
import tempfile
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gridscan import (END, F4_VARIANT, MIRROR, ORACLE, ROOT, T0, T1, T_2Y, WIN, WINDOW, Library, ScanSpec, crop_path, downscale,  # noqa: E402
                      oracle_for, real_price, write_inputs)

FXOPT = ROOT / "curve-fx-sim/curve-fx-optimization"
# fxopt from its venv directly when present: `uv run` on some blades hands Python a corrupted PATH
FXOPT_CMD = ([str(FXOPT / ".venv/bin/fxopt")] if (FXOPT / ".venv/bin/fxopt").exists()
             else ["uv", "run", "--project", str(FXOPT), "--no-sync", "fxopt"])
SCRATCH = Path(os.environ.get("SYNTH_SCRATCH", tempfile.gettempdir())) / "yb-scan-2026"
# the evaluator wrapper needs an executable filesystem: /tmp, not SYNTH_SCRATCH, which may be a noexec tmpfs (/dev/shm)
WRAPPER_DIR = Path(os.environ.get("SYNTH_WRAPPER_DIR", tempfile.gettempdir())) / "yb-scan-2026"
# the evaluator with the price-pressure and TRD metrics: scripts/build_pressure_evaluator.sh
EVALUATOR = ROOT / "build/curve-fx-arb-harness/build/report-lean/arb_evaluator_f64"
LIB: Library | None = None
WRAPPER: Path | None = None
SPEC: ScanSpec | None = None


def evaluator_wrapper(evaluator: Path) -> Path:
    """The evaluator behind a wrapper that clears LD_LIBRARY_PATH. On NixOS blades with nix-ld, the Python that runs
    fxopt passes nix-ld's library path to its children, and that libstdc++ can need a newer glibc than the one the
    evaluator was built against; without the variable the evaluator uses the libraries it was linked with. One wrapper
    per evaluator (its build directory names it), so scans of different policies can share a host."""
    WRAPPER_DIR.mkdir(parents=True, exist_ok=True)
    path = WRAPPER_DIR / f"arb_evaluator_f64-{evaluator.parent.name}"
    text = f"#!/bin/sh\nunset LD_LIBRARY_PATH\nexec {evaluator} \"$@\"\n"
    if not (path.exists() and path.read_text() == text):
        # written aside and renamed into place: another scan on this host may be executing the wrapper right now
        # (rewriting it in place fails with "Text file busy")
        tmp = path.with_name(f".{path.name}.{os.getpid()}")
        tmp.write_text(text)
        tmp.chmod(0o755)
        os.replace(tmp, path)
    return path


def parse_ids(text: str) -> list[int]:
    out = []
    for part in text.split(","):
        a, _, b = part.partition("-")
        out += list(range(int(a), int(b) + 1)) if b else [int(a)]
    return out


def done(i: int) -> bool:
    return (SPEC.raw / f"{i:03d}" / "results.npz").exists()


def run_one(task: tuple[int, int]) -> str:
    i, workers = task
    if done(i):
        return f"{i:3d}: already done"
    t0 = time.time()
    p0 = float(np.exp(LIB.L[0]))
    if i == 0:
        S, logp = LIB.L, LIB.L[::3600].copy()
    else:
        logp, sig = crop_path(i, real_price(T_2Y), p0)
        S = downscale(LIB, logp, sig, np.random.default_rng([i, 104729]))
    if MIRROR:  # upside down in log price, from the same opening price
        S, logp = 2 * S[0] - S, 2 * logp[0] - logp
    work = SCRATCH / f"{i:03d}-{socket.gethostname()}-{os.getpid()}"
    shutil.rmtree(work, ignore_errors=True)
    tape, feed, template = write_inputs(WIN, S, work, oracle=oracle_for(i, S))
    cfg = work / "grid.toml"
    cfg.write_text(SPEC.config(tape, feed, template, SPEC.run_id(i), workers, WRAPPER))
    t_build = time.time() - t0
    proc = subprocess.run(FXOPT_CMD + ["run", str(cfg), "--output", str(work / "run")], capture_output=True, text=True,
                          env={**os.environ, "MPLBACKEND": "Agg"})
    if proc.returncode:
        shutil.rmtree(work, ignore_errors=True)
        return f"{i:3d}: FAILED\n{proc.stdout[-1500:]}\n{proc.stderr[-3000:]}"
    dest = SPEC.raw / f"{i:03d}"
    tmp = SPEC.raw / f".{i:03d}.{os.getpid()}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    for name in ("run.json", "results.npz"):
        shutil.copy2(work / "run" / name, tmp / name)
    np.savez(tmp / "hourly.npz", logp=logp.astype(np.float64))
    (tmp / "path.json").write_text(json.dumps({"id": i, "kind": "real" if i == 0 else "f4", "seed": i, "T0": T0, "T1": T1,
                                               "p0": p0, "oracle": ORACLE, "mirror": MIRROR, "f4": F4_VARIANT, "host": socket.gethostname(), "build_s": t_build,
                                               "run_s": time.time() - t0 - t_build}))
    shutil.rmtree(dest, ignore_errors=True)
    tmp.rename(dest)
    shutil.rmtree(work, ignore_errors=True)
    return f"{i:3d}: built {t_build:.0f}s, grid {time.time() - t0 - t_build:.0f}s on {socket.gethostname()}"


def local(ids: list[int], procs: int, workers: int) -> None:
    global LIB, WRAPPER
    LIB = Library.load(WIN)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    WRAPPER = evaluator_wrapper(SPEC.evaluator or EVALUATOR)
    todo = [i for i in ids if not done(i)]
    print(f"{socket.gethostname()}: {SPEC.here.name} grid {SPEC.grid}, window {WINDOW} to {END}, oracle {ORACLE}{', mirrored' if MIRROR else ''}, F4 {F4_VARIANT}: {len(todo)} paths to run "
          f"({len(ids) - len(todo)} done), {procs} at a time, {max(1, workers // procs)} evaluators each", flush=True)
    with mp.get_context("fork").Pool(procs) as pool:
        for msg in pool.imap_unordered(run_one, [(i, max(1, workers // procs)) for i in todo]):
            print(time.strftime("%H:%M:%S"), msg, flush=True)


def dispatch(script: Path, ids: list[int], hosts: list[str], procs: int, workers: int) -> None:
    raw = SPEC.raw
    logs = raw.parent / ("logs" if raw.name == "raw" else f"logs-{raw.name}")
    logs.mkdir(parents=True, exist_ok=True)
    for k, host in enumerate(hosts):
        mine = [i for j, i in enumerate(ids) if j % len(hosts) == k]
        if not mine:
            continue
        cmd = (f"cd {ROOT} && SCAN_GRID={SPEC.grid} SCAN_WINDOW={WINDOW} SCAN_END={END} SCAN_ORACLE={ORACLE} SCAN_MIRROR={int(MIRROR)} SCAN_F4={F4_VARIANT} SCAN_RAW={raw} setsid -f nice -n 19 "
               f"{sys.executable} {script} --ids {','.join(map(str, mine))} --procs {procs} --workers {workers} "
               f"< /dev/null >> {logs}/{host}.log 2>&1")  # append: a redispatch keeps the log
        subprocess.run(["ssh", "-n", "-o", "BatchMode=yes", host, cmd], check=True, timeout=60)
        print(f"{host}: {len(mine)} paths, log {logs}/{host}.log")


def main(spec: ScanSpec, script: Path) -> None:
    """`script`: the scan's run_scan.py, which a dispatch runs on the remote hosts."""
    global SPEC
    SPEC = spec
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ids", default="0-100")
    ap.add_argument("--procs", type=int, default=4)
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--dispatch", default="", help="comma-separated hosts; ids split round-robin")
    args = ap.parse_args()
    ids = parse_ids(args.ids)
    if args.dispatch:
        dispatch(Path(script).resolve(), ids, args.dispatch.split(","), args.procs, args.workers)
    else:
        local(ids, args.procs, args.workers)
