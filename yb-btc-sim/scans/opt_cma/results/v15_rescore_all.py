"""Every candidate point we have, re-scored on F4 v15 (user request, 2026-12-17: which metric distinguishes best on v15,
in terms of signal to noise). The 44 picks of all-picks-y2026-v14.json, the hold picks (the mixed metric at 1.5-3%, the
worst 10/15/20/25% at 2.5%, the ramp run, the two v15 runs) and live at 30 bp, each at its own fee, on the held-out
F4 v15 paths 4001-5000; per path every metric the evaluator writes. The analysis is metric_snr_v15.py.

    cd yb-btc-sim && SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v15 SCAN_KLINES=... .venv/bin/python \\
        scans/opt_cma/results/v15_rescore_all.py --hosts blade-a10,...
"""
import argparse
import json
import sys
from argparse import Namespace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib")]
OUT = HERE / "v15-rescore-all"
HOLD = {"hold mix 1.5% g49c7": "minhold-mix-y2026-v14-f15w-live", "hold mix 1.5% g39c0": "minhold-mix-y2026-v14-f15w-h20pick",
        "hold mix 2% mean": "minhold-mix-y2026-v14-f20w-live", "hold mix 2% g37c1": "minhold-mix-y2026-v14-f20w-g44c9",
        "hold mix 2.5% g40c11": "minhold-mix-y2026-v14-f25w-live", "hold mix 2.5% g38c10": "minhold-mix-y2026-v14-f25w-g47c2",
        "hold mix 3% g45c11": "minhold-mix-y2026-v14-f30w-live", "hold mix 3% g45c4": "minhold-mix-y2026-v14-f30w-g40c11",
        "hold w10 g49c15": "minhold-w10-y2026-v14-f25w-live", "hold w10 mean": "minhold-w10-y2026-v14-f25w-g40c11",
        "hold w15 g43c5": "minhold-w15-y2026-v14-f25w-live", "hold w15 g42c13": "minhold-w15-y2026-v14-f25w-g40c11",
        "hold w20 g26c0": "minhold-w20-y2026-v14-f25w-live", "hold w20 g48c1": "minhold-w20-y2026-v14-f25w-g40c11",
        "hold w25 g23c13": "minhold-w25-y2026-v14-f25w-live", "hold w25 g49c9": "minhold-w25-y2026-v14-f25w-g40c11",
        "hold ramp g49c4": "minhold-ramp-mix-y2026-v14-f25w-g49c15",
        "hold v15 g48c4": "minhold-mix-y2026-v15-f25w-live", "hold v15 g43c15": "minhold-mix-y2026-v15-f25w-g40c11"}


def candidates():
    import pps_trace as T
    import driver as D
    rows = json.load(open(HERE / "all-picks-y2026-v14.json"))
    picks = [(r["label"], r["run"]) for r in rows if not r["live"]] + list(HOLD.items())
    names, C, live = [], [], None
    for lab, run in picks:
        if not (HERE / run / "chosen.json").exists():
            print("skip (no chosen.json):", lab, run)
            continue
        _, (cand, lv) = T.candidates(run, "chosen")
        names.append(lab)
        C.append(cand)
        live = live or lv
    names.append("live (30 bp)")
    C.append(live)
    return names, D.same_keys(C)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hosts", required=True)
    a = ap.parse_args()
    import optimize as O
    names, C = candidates()
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump({"source": "f4", "candidates": C, "fees": []}, open(OUT / "gen.json", "w"))
    json.dump(names, open(OUT / "names.json", "w"))
    print(len(C), "candidates")
    args = Namespace(hosts=a.hosts, procs=48, workers=128, stall=900, local=False, run="v15-rescore-all")
    got = O.evaluate_jobs([(OUT / "gen.json", OUT / "eval", list(range(4001, 5001)), "f4")], args, OUT / "logs")[0]
    print(len(got), "paths done")


if __name__ == "__main__":
    main()
