"""What does the ramp itself contribute? (user question, 2026-12-17) A paired ablation of the ramp-fit pick
(minhold-ramp-mix-y2026-v14-f25w-g49c15, chosen): the pick as found, and the same with both ramp widths 0 (the binary
hold at its own rally limit and release gap), and also with only the upward or only the downward ramp kept. Held-out
F4 v14 (4001-5000), Generator A 2026 (2001-2500) and the real 2026 tape with both feeds at the fee x0.9 / 1 / 1.1, on
the cluster. Writes results/ramp-ablation/{f4,gena,real,real-pyth}/ and summary.txt.

    cd yb-btc-sim && SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 SCAN_KLINES=$HOME/data/gena-native-ext \\
        .venv/bin/python scans/opt_cma/results/ramp_ablation.py --hosts blade-a10,...
"""
import argparse
import json
import os
import sys
from argparse import Namespace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib")]
OUT = HERE / "ramp-ablation"
RUN = "minhold-ramp-mix-y2026-v14-f25w-g49c15"
FEE = "policy_params.0"


def candidates():
    import pps_trace as T
    _, (cand, _) = T.candidates(RUN, "chosen")
    up, dn = cand["pool.hold_ramp"], cand["pool.hold_ramp_down"]
    variants = [(f"as found (up {up:.2%}, down {dn:.2%})", up, dn), ("no ramp (both 0)", 0.0, 0.0),
                ("only the upward ramp", up, 0.0), ("only the downward ramp", 0.0, dn)]
    return [n for n, _, _ in variants], [{**cand, "pool.hold_ramp": u, "pool.hold_ramp_down": d} for _, u, d in variants]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hosts", required=True)
    ap.add_argument("--procs", type=int, default=48)
    ap.add_argument("--workers", type=int, default=128)
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    import optimize as O
    names, C = candidates()
    edge = [{**c, FEE: c[FEE] * f} for c in C for f in (0.9, 1.0, 1.1)]
    jobs = {"f4": ("f4", C, list(range(4001, 5001))), "gena": ("genay", C, list(range(2001, 2501))),
            "real": ("f4", edge, [0]), "real-pyth": ("f4", edge, [0])}
    for d, (src, cands, _) in jobs.items():
        (OUT / d).mkdir(parents=True, exist_ok=True)
        json.dump({"source": src, "candidates": cands, "fees": []}, open(OUT / d / "gen.json", "w"))
    if not a.report:
        args = Namespace(hosts=a.hosts, procs=a.procs, workers=a.workers, stall=900, local=False, run="ramp-ablation")
        O.evaluate_jobs([(OUT / d / "gen.json", OUT / d / "eval", jobs[d][2], jobs[d][0]) for d in ("f4", "gena", "real")],
                        args, OUT / "logs")
        os.environ["SCAN_ORACLE"] = "pyth"
        O.evaluate_jobs([(OUT / "real-pyth" / "gen.json", OUT / "real-pyth" / "eval", [0], "f4")], args, OUT / "logs-pyth")
    load = lambda d, ids, k: np.array([np.load(OUT / d / "eval" / f"{i:04d}.npz")[k][:, 0] for i in ids])  # noqa: E731
    sp = np.load(HERE / "december-like" / "speed-v14-y2026-4001-5000-1000.npz")
    dec = sp["speed"] >= 8
    w = lambda x, q: np.sort(x)[int((1 - q) * len(x)):].mean()  # noqa: E731
    b90 = lambda x: np.sort(x)[:int(.9 * len(x))].mean()  # noqa: E731
    F = {k: load("f4", range(4001, 5001), k) for k in ("yb_apy", "yb_apy_gm60", "yb_trd_max_7d", "yb_trd_max", "n_rebalances")}
    G = {k: load("gena", range(2001, 2501), k) for k in ("yb_apy", "yb_trd_max_7d", "yb_trd_max")}
    R = {d: {k: load(d, [0], k)[0] for k in ("yb_trd_max", "yb_apy")} for d in ("real", "real-pyth")}
    lines = ["F4 held-out 4001-5000 / Generator A 2001-2500 / real 2026 (peak TRD at the fee x0.9 / 1 / 1.1), the pick of "
             + RUN, f"{'variant':34s} | F4: {'APY':>5s} {'gm60':>5s} {'w35':>5s} {'b90':>5s} {'mix':>5s} {'Dec fr':>6s} "
             f"{'re-pegs':>7s} | GenA: {'APY':>5s} {'w35':>5s} {'b90':>5s} {'loss':>5s} | {'Pyth peak':>12s} {'APY':>5s} | "
             f"{'Binance peak':>12s} {'APY':>5s}"]
    for j, n in enumerate(names):
        t7, g7 = F["yb_trd_max_7d"][:, j], G["yb_trd_max_7d"][:, j]
        rp = lambda d: "/".join(f"{R[d]['yb_trd_max'][3 * j + k] * 100:.0f}" for k in range(3))  # noqa: E731
        lines.append(f"{n:34s} | {F['yb_apy'][:, j].mean():8.2%} {np.median(F['yb_apy_gm60'][:, j]):5.2%} {w(t7, .35):5.1%} "
                     f"{b90(t7):5.1%} {np.sqrt(w(t7, .35) * b90(t7)):5.1%} {np.mean(F['yb_trd_max'][dec, j] >= .3):6.0%} "
                     f"{np.mean(F['n_rebalances'][:, j]):7.0f} | {G['yb_apy'][:, j].mean():10.2%} {w(g7, .35):5.1%} "
                     f"{b90(g7):5.1%} {np.mean(G['yb_trd_max'][:, j] >= 1):5.1%} | {rp('real-pyth'):>12s} "
                     f"{R['real-pyth']['yb_apy'][3 * j + 1]:5.1%} | {rp('real'):>12s} {R['real']['yb_apy'][3 * j + 1]:5.1%}")
    (OUT / "summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
