"""Evaluate a set of picks, each at its own fee, and live, on chosen F4 seeds: one batch on the blades, no search (user
request, 2026-12-15: a stress set of F4 paths as bearish as the real 2026). The picks are the rows of a compare_picks.py
--json file (each run's chosen.json point, decoded under its own run's bounds).

    SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 .venv/bin/python scans/opt_cma/stress_eval.py --name stress-bear-y2026 \
        --picks scans/opt_cma/results/all-picks-y2026-v14.json --ids-file scans/opt_cma/results/stress-bear-y2026/ids.txt \
        --hosts blade-a3,blade-a4 --procs 16 --workers 112

Writes results/<name>/{gen.json,paths.npz}: per path and pick, trd_adj, the worst-week TRD (trd7), the peak (trd_max).
"""
import argparse
import json
import sys
from argparse import Namespace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "lib")]
import optimize as O  # noqa: E402
from space import run_candidate, run_live  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True)
    ap.add_argument("--picks", nargs="+", required=True, help="compare_picks.py --json files (live rows skipped)")
    ap.add_argument("--ids-file", required=True, help="the F4 seeds, one per line")
    ap.add_argument("--hosts", required=True)
    ap.add_argument("--procs", type=int, default=16)
    ap.add_argument("--workers", type=int, default=112)
    a = ap.parse_args()
    out_dir = HERE / "results" / a.name
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = [r for f in a.picks for r in json.load(open(f)) if not r["live"]]
    labels, cands = [], []
    for r in rows:
        run = HERE / "results" / r["run"]
        cfg = json.loads((run / "config.json").read_text())
        ch = json.loads((run / "chosen.json").read_text())
        cands.append(run_candidate(cfg, ch if isinstance(ch, list) else ch["u"]))
        labels.append(r["label"])
    cfg0 = json.loads((HERE / "results" / rows[0]["run"] / "config.json").read_text())
    cands.append(run_live(cfg0))
    labels.append("live (30 bp)")
    ids = [int(x) for x in Path(a.ids_file).read_text().split()]
    gen = out_dir / "gen.json"
    gen.write_text(json.dumps({"source": "f4", "candidates": cands, "fees": []}))
    ev = out_dir / "eval"
    args = Namespace(hosts=a.hosts, procs=a.procs, workers=a.workers, stall=900, local=False, run=a.name,
                     cache_inputs="", source="f4")
    got = O.evaluate_jobs([(gen, ev, ids, "f4")], args, out_dir / "logs")[0]
    A, T, ext = O.summarise(ev, got, len(cands), 1, O.days_of("f4"))
    np.savez_compressed(out_dir / "paths.npz", ids=np.array(got), labels=np.array(labels), trd_adj=A[:, :, 0],
                        trd7=T[:, :, 0], trd_max=ext["yb_trd_max"][:, :, 0].astype(float),
                        apy=ext["yb_apy"][:, :, 0].astype(float))
    print(f"{a.name}: {len(got)} of {len(ids)} paths, {len(cands)} candidates -> {out_dir / 'paths.npz'}")


if __name__ == "__main__":
    main()
