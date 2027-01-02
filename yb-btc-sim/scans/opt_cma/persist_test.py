"""[persist_test.py] persist.py against the per-generation route: the same generation files evaluated both ways on the
same paths (optimize.evaluate_jobs), every path's result compared (all keys but host / build_s / run_s), and each
generation timed. The persistent daemons start on the first generation and are stopped at the end.

  python persist_test.py --gens <gen-0001.json,gen-0002.json,...> --out <dir> --hosts ... [--ids 1-2000]
  (from scans/opt_cma; SCAN_* as the search's dispatch sets them)
"""
import argparse
import json
import shutil
import sys
import time
from argparse import Namespace
from pathlib import Path

import numpy as np

sys.path[:0] = [".", "../lib"]
import optimize as O  # noqa: E402
from runner import parse_ids  # noqa: E402

SKIP = {"host", "build_s", "run_s", "elapsed_ms"}  # elapsed_ms: the evaluator's own wall clock


def compare(a: Path, b: Path, ids: list[int]) -> tuple[int, int, list[str]]:
    """Per-path files of the classic route (a) against persist.py's bundles (b), unpacked as optimize.py does."""
    same, diff, notes = 0, 0, []
    got = {}
    for f in b.glob("bundle-*.npz"):
        got.update(O.load_bundle(f))
    for i in ids:
        fa = a / f"{i:04d}.npz"
        if not fa.exists() or i not in got:
            notes.append(f"{i}: missing {'classic' if not fa.exists() else 'persistent'}")
            diff += 1
            continue
        za, zb = np.load(fa), got[i]
        ka, kb = set(za.files) - SKIP, set(zb) - SKIP
        bad = sorted(ka ^ kb) + [k for k in sorted(ka & kb) if not np.array_equal(za[k], zb[k], equal_nan=True)]
        if bad:
            diff += 1
            if len(notes) < 5:
                notes.append(f"{i}: {bad[:6]}")
        else:
            same += 1
    return same, diff, notes


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gens", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--hosts", required=True)
    ap.add_argument("--ids", default="1-2000")
    ap.add_argument("--procs", type=int, default=64)
    ap.add_argument("--workers", type=int, default=128)
    ap.add_argument("--compare", type=int, default=99, help="run the per-generation route too for the first N")
    a = ap.parse_args()
    out = Path(a.out).resolve()
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    ids = parse_ids(a.ids)
    args = Namespace(hosts=a.hosts, procs=a.procs, workers=a.workers, stall=60.0, local=False, run="ptest",
                     cache_inputs="wf")
    gens = [Path(g).resolve() for g in a.gens.split(",")]
    g0 = json.loads(gens[0].read_text())
    O.WF.clear()
    O.WF.update(g0["wf"])
    times = {"classic": [], "persistent": []}
    for k, gf in enumerate(gens):
        for mode in (("classic", "persistent") if k < a.compare else ("persistent",)):
            O.PERSIST_DIR = (out / "persist") if mode == "persistent" else None
            if O.PERSIST_DIR is not None:
                O.PERSIST_DIR.mkdir(parents=True, exist_ok=True)
            d = out / mode / gf.stem
            d.mkdir(parents=True)
            t = time.time()
            got = O.evaluate_jobs([(gf, d, ids, "wf")], args, out / "logs")[0]
            times[mode].append(time.time() - t)
            print(f"{gf.name} {mode:10s}: {len(got)} paths in {times[mode][-1]:5.1f} s", flush=True)
        if k >= a.compare:
            continue
        same, diff, notes = compare(out / "classic" / gf.stem, out / "persistent" / gf.stem, ids)
        print(f"{gf.name}: {same} paths identical, {diff} different" + (f" - {notes}" if notes else ""), flush=True)
    O.persist_stop(out / "persist")
    O.PERSIST_DIR = None
    print("times (s): " + "; ".join(f"{m} {', '.join(f'{t:.1f}' for t in v)}" for m, v in times.items()))


if __name__ == "__main__":
    main()
