"""Do the v14 picks hold up on F4 v15? (user, 2026-12-17: v15 is the more realistic generator, "we do not want to fool
ourselves") Every pick at its own fee, and live at 30 bp, on the held-out F4 v15 paths 4001-5000 (SCAN_F4=v15), with the
statistics of compare_picks.py: the worst 35% and best 90% of the worst-week TRD and their geometric mean (the mixed
metric), the score (median gm60 less the peg expense), the mean APY and the net yield, the share of paths losing their
redemption value, the share of paths above 30% peak TRD. Picks: the hold picks from v14 (g40c11, g49c15, g23c13),
the earlier no-hold picks (g38c11, g44c9, g47c2, g41c12), and the v15 picks (minhold-mix-y2026-v15-f25w-*).

    cd yb-btc-sim && SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v15 SCAN_KLINES=... .venv/bin/python \\
        scans/opt_cma/results/v15_rescore.py --hosts blade-a10,...
"""
import argparse
import json
import sys
from argparse import Namespace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib")]
OUT = HERE / "v15-rescore"
RATE = 0.2
PICKS = {"g48c4 (v15, from live)": "minhold-mix-y2026-v15-f25w-live",
         "v15 from g40c11": "minhold-mix-y2026-v15-f25w-g40c11",
         "g40c11 (v14 hold, mixed)": "minhold-mix-y2026-v14-f25w-live",
         "g49c15 (v14 hold, worst 10%)": "minhold-w10-y2026-v14-f25w-live",
         "g23c13 (v14 hold, worst 25%)": "minhold-w25-y2026-v14-f25w-live",
         "g38c11 (v14 no hold, mixed)": "minmix-ms-y2026-v14-f20w-s0",
         "g44c9 (v14 no hold, best 90%)": "minbody-ms-y2026-b90-v14-f20w-s1",
         "g47c2 (v14 no hold, worst 35%)": "mintail35-ms-y2026-v14-f25w-s1",
         "g41c12 (v14 no hold, best 85%)": "minbody-ms-y2026-b85-v14-f25w-s3"}


def candidates():
    import pps_trace as T
    import driver as D
    names, C, live = [], [], None
    for lab, run in PICKS.items():
        if not (HERE / run / "chosen.json").exists():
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
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    import optimize as O
    names, C = candidates()
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump({"source": "f4", "candidates": C, "fees": []}, open(OUT / "gen.json", "w"))
    json.dump(names, open(OUT / "names.json", "w"))
    ids = list(range(4001, 5001))
    if not a.report:
        args = Namespace(hosts=a.hosts, procs=48, workers=128, stall=900, local=False, run="v15-rescore")
        O.evaluate_jobs([(OUT / "gen.json", OUT / "eval", ids, "f4")], args, OUT / "logs")
    get = lambda k: np.array([np.load(OUT / "eval" / f"{i:04d}.npz")[k][:, 0] for i in ids])  # noqa: E731
    t7, mx, apy, gm, pr = (get(k) for k in ("yb_trd_max_7d", "yb_trd_max", "yb_apy", "yb_apy_gm60", "yb_pressure_frac_avg"))
    n = len(ids)
    lines = [f"F4 v15 held-out 4001-5000 ({n} paths), each pick at its own fee", f"{'pick':32s} | {'w35':>5s} {'b90':>5s} "
             f"{'mix':>5s} {'score':>6s} {'APY':>6s} {'net':>6s} {'loss':>5s} {'>30%':>5s}"]
    for j, lab in enumerate(names):
        w = np.sort(t7[:, j])
        w35, b90 = w[n - int(.35 * n):].mean(), w[:int(.9 * n)].mean()
        ok = (gm[:, j] >= 0) & (pr[:, j] >= 0)
        sc = np.nanmedian(np.where(ok, np.expm1(np.log1p(np.where(ok, gm[:, j], 0)) - RATE * np.where(ok, pr[:, j], 0)), np.nan))
        ap_ = np.mean(apy[:, j])
        net = np.expm1(np.log1p(ap_) - RATE * np.mean(np.maximum(pr[:, j], 0)))
        lines.append(f"{lab:32s} | {w35:5.1%} {b90:5.1%} {np.sqrt(w35 * b90):5.1%} {sc:6.2%} {ap_:6.2%} {net:6.2%} "
                     f"{np.mean(mx[:, j] >= 1):5.1%} {np.mean(mx[:, j] >= .3):5.0%}")
    (OUT / "summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
