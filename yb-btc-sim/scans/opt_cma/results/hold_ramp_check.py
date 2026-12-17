"""The release ramp after the limit, on found picks (2026-12-17, after hold_shape_check.py showed that spending below the
limit undoes the hold). Keep the binary hold below hold_up and, from hold_up on, ramp the speed up over hold_ramp
(pool.hold_ramp; twocrypto-hold-ramp.patch) with the shape f of hold_shape, instead of releasing at full speed at once.
Variants: the binary hold, and linear / quadratic / tanh ramps over 2% and 5%. The rest as hold_shape_check.py.

(hold_shape_check.py's description:) Instead of the binary hold
(no re-peg while the oracle is 0..hold_up above price_scale, full speed beyond), re-peg at the step cap
adjustment_step_max x f(x), x = (oracle / scale - 1) / hold_up (pool.hold_shape; twocrypto-hold-shape.patch):
1 linear, 2 quadratic, 3 hyperbolic x / (4 - 3x), 4 tanh(3x) / tanh(3); 0 the binary hold. For g40c11 and g23c13 at
their own settings otherwise, locally (4 workers): held-out F4 4001-4500, Generator A 2001-2250, both real tapes at
the fee x0.9 / 1 / 1.1, and the price_scale's smoothness on the real Pyth tape (pps_trace). Writes results/hold-ramp/.

    cd yb-btc-sim && SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 uv run python scans/opt_cma/results/hold_ramp_check.py [--no-gena]
"""
import json
import os
import sys
from argparse import Namespace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib")]
OUT = HERE / "hold-ramp"
PICKS = {"g40c11": "minhold-mix-y2026-v14-f25w-live", "g23c13": "minhold-w25-y2026-v14-f25w-live"}
SHAPES = {0: "binary hold", 1: "linear", 2: "quadratic", 4: "tanh"}
RAMPS = (0.02, 0.05)
FEE = "policy_params.0"


def candidates():
    import pps_trace as T
    names, C = [], []
    for who, run in PICKS.items():
        _, (cand, _) = T.candidates(run, "chosen")
        names.append(f"{who} binary hold")
        C.append({**cand, "pool.hold_shape": 0.0, "pool.hold_ramp": 0.0})
        for s, lab in SHAPES.items():
            if s == 0:
                continue
            for w in RAMPS:
                names.append(f"{who} {lab} ramp {w:.0%}")
                C.append({**cand, "pool.hold_shape": float(s), "pool.hold_ramp": w})
    return names, C


def main() -> None:
    import optimize as O
    gena = "--no-gena" not in sys.argv  # Generator A's source is on the cluster only (~/data/gena-native-ext)
    names, C = candidates()
    edge = [{**c, FEE: c[FEE] * f} for c in C for f in (0.9, 1.0, 1.1)]
    jobs = {"f4": ("f4", C, list(range(4001, 4501))), "gena": ("genay", C, list(range(2001, 2251))),
            "real": ("f4", edge, [0]), "real-pyth": ("f4", edge, [0])}
    for d, (src, cands, _) in jobs.items():
        (OUT / d).mkdir(parents=True, exist_ok=True)
        json.dump({"source": src, "candidates": cands, "fees": []}, open(OUT / d / "gen.json", "w"))
    # locally (measured 2026-12-17): the cost per path is ~4-5 s on one core (writing and parsing its 700 MB of inputs),
    # the threads only span that path's settings; 8 paths x 2 threads with the inputs in RAM (/dev/shm) did best
    # (46 paths/min, against 24 for 1 x 16 and 37 for 4 x 4 on disk)
    procs, workers = int(os.environ.get("LOCAL_PROCS", 8)), int(os.environ.get("LOCAL_WORKERS", 16))
    os.environ.setdefault("SYNTH_SCRATCH", "/dev/shm")
    args = Namespace(hosts="", procs=procs, workers=workers, stall=900, local=True, run="hold-ramp")
    O.evaluate_jobs([(OUT / d / "gen.json", OUT / d / "eval", jobs[d][2], jobs[d][0])
                     for d in (("f4", "gena", "real") if gena else ("f4", "real"))],
                    args, OUT / "logs")
    os.environ["SCAN_ORACLE"] = "pyth"
    O.evaluate_jobs([(OUT / "real-pyth" / "gen.json", OUT / "real-pyth" / "eval", [0], "f4")], args, OUT / "logs")
    os.environ["SCAN_ORACLE"] = "binance"
    load = lambda d, ids, k: np.array([np.load(OUT / d / "eval" / f"{i:04d}.npz")[k][:, 0] for i in ids])  # noqa: E731
    sp = np.load(HERE / "december-like" / "speed-v14-y2026-4001-5000-1000.npz")
    dec = (sp["speed"] >= 8)[:500]
    w = lambda x, q: np.sort(x)[int((1 - q) * len(x)):].mean()  # noqa: E731
    b90 = lambda x: np.sort(x)[:int(.9 * len(x))].mean()  # noqa: E731
    F = {k: load("f4", range(4001, 4501), k) for k in ("yb_apy", "yb_apy_gm60", "yb_trd_max_7d", "yb_trd_max",
                                                       "yb_pressure_frac_avg", "n_rebalances")}
    G = ({k: load("gena", range(2001, 2251), k) for k in ("yb_apy", "yb_trd_max_7d", "yb_trd_max")} if gena else
         {k: np.full((1, len(names)), np.nan) for k in ("yb_apy", "yb_trd_max_7d", "yb_trd_max")})
    R = {d: {k: load(d, [0], k)[0] for k in ("yb_trd_max", "yb_apy")} for d in ("real", "real-pyth")}
    lines = ["F4 held-out 4001-4500 / Generator A 2001-2250 / real 2026 (peak TRD at the fee x0.9 / 1 / 1.1)",
             f"{'setting':22s} | F4: {'APY':>5s} {'gm60':>5s} {'w25':>5s} {'w35':>5s} {'b90':>5s} {'Dec fr':>6s} {'re-pegs':>7s} | "
             f"GenA: {'APY':>5s} {'w35':>5s} {'b90':>5s} | {'Pyth peak':>14s} {'APY':>5s} | {'Binance peak':>14s} {'APY':>5s}"]
    for j, n in enumerate(names):
        rp = lambda d: "/".join(f"{R[d]['yb_trd_max'][3 * j + k] * 100:.0f}" for k in range(3))  # noqa: E731
        lines.append(f"{n:22s} | {F['yb_apy'][:, j].mean():8.2%} {np.median(F['yb_apy_gm60'][:, j]):5.2%} "
                     f"{w(F['yb_trd_max_7d'][:, j], .25):5.1%} {w(F['yb_trd_max_7d'][:, j], .35):5.1%} "
                     f"{b90(F['yb_trd_max_7d'][:, j]):5.1%} {np.mean(F['yb_trd_max'][dec, j] >= .3):6.0%} "
                     f"{np.mean(F['n_rebalances'][:, j]):7.0f} | {G['yb_apy'][:, j].mean():10.2%} "
                     f"{w(G['yb_trd_max_7d'][:, j], .35):5.1%} {b90(G['yb_trd_max_7d'][:, j]):5.1%} | "
                     f"{rp('real-pyth'):>14s} {R['real-pyth']['yb_apy'][3 * j + 1]:5.1%} | {rp('real'):>14s} "
                     f"{R['real']['yb_apy'][3 * j + 1]:5.1%}")
    (OUT / "summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
