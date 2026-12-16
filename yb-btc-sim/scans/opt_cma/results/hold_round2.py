"""Hold-and-release, round 2 (user request, 2026-12-16, after hold_check.py): release gaps 0.1 / 0.25 / 0.5% x rally
limits (hold_up) 5 / 10 / 20%, for live (its RPF driver on, storm RPF = calm RPF, g38c11's regime windows) and five
picks (g38c11, g18c14: the mixed metric; g41c12: best 85%; g44c9: best 90%; g47c2: worst 35%), each also without the
hold, on held-out F4 v14 (4001-5000), Generator A 2026 (2001-2500) and the real 2026 tape with both feeds (at the own
fee and +-10%, the real-tape knife edge). Writes results/hold-round2/{f4,gena,real,real-pyth}/ and summary.txt.

    cd yb-btc-sim && SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 SCAN_KLINES=$HOME/data/gena-native-ext \\
        .venv/bin/python scans/opt_cma/results/hold_round2.py --hosts blade-a10,...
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
OUT = HERE / "hold-round2"
PICKS = {"g38c11": "minmix-ms-y2026-v14-f20w-s0", "g18c14": "minmix-ms-y2026-v14-f20w-s1",
         "g41c12": "minbody-ms-y2026-b85-v14-f25w-s3", "g44c9": "minbody-ms-y2026-b90-v14-f20w-s1",
         "g47c2": "mintail35-ms-y2026-v14-f25w-s1"}
GAPS, UPS = (0.001, 0.0025, 0.005), (0.05, 0.10, 0.20)
FEE = "policy_params.0"


def settings():
    import pps_trace as T
    out = {}
    for name, run in PICKS.items():
        _, (cand, live) = T.candidates(run, "chosen")
        out[name] = cand
        if name == "g38c11":
            drv = {k: cand[k] for k in ("pool.regime_short_hl", "pool.regime_long_hl", "pool.regime_hot",
                                        "pool.rpf_update_s", "pool.hot_exit")}
            out = {"live": {**live, **drv, "pool.hot_rpf": live["pool.reserved_profit_fraction"]}, **out}
    keys = {k: set(v) for k, v in out.items()}
    assert all(s == keys["live"] for s in keys.values()), {k: s ^ keys["live"] for k, s in keys.items()}
    return out


def candidates():
    names, C = [], []
    for who, base in settings().items():
        off = {"pool.hold_gap": 0.0, "pool.hold_up": 0.1}
        names.append((who, 0.0, 0.0))
        C.append({**base, **off})
        for g in GAPS:
            for u in UPS:
                names.append((who, g, u))
                C.append({**base, **off, "pool.hold_gap": g, "pool.hold_up": u})
    return names, C


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hosts", required=True)
    ap.add_argument("--report", action="store_true", help="only the summary from the results")
    a = ap.parse_args()
    import optimize as O
    names, C = candidates()
    edge = [{**c, FEE: c[FEE] * f} for c in C for f in (0.9, 1.0, 1.1)]
    jobs = {"f4": ("f4", C, list(range(4001, 5001))), "gena": ("genay", C, list(range(2001, 2501))),
            "real": ("f4", edge, [0]), "real-pyth": ("f4", edge, [0])}
    for d, (src, cands, _) in jobs.items():
        (OUT / d).mkdir(parents=True, exist_ok=True)
        json.dump({"source": src, "candidates": cands, "fees": []}, open(OUT / d / "gen.json", "w"))
    json.dump(names, open(OUT / "names.json", "w"))
    if not a.report:
        args = Namespace(hosts=a.hosts, procs=16, workers=112, stall=900, local=False, run="hold-round2")
        O.evaluate_jobs([(OUT / d / "gen.json", OUT / d / "eval", jobs[d][2], jobs[d][0]) for d in ("f4", "gena", "real")],
                        args, OUT / "logs")
        os.environ["SCAN_ORACLE"] = "pyth"
        O.evaluate_jobs([(OUT / "real-pyth" / "gen.json", OUT / "real-pyth" / "eval", [0], "f4")], args, OUT / "logs-pyth")
    load = lambda d, ids, k: np.array([np.load(OUT / d / "eval" / f"{i:04d}.npz")[k][:, 0] for i in ids])  # noqa: E731
    sp = np.load(HERE / "december-like" / "speed-v14-y2026-4001-5000-1000.npz")
    dec = sp["speed"] >= 8
    w35 = lambda x: np.sort(x)[int(.65 * len(x)):].mean()  # noqa: E731
    F = {k: load("f4", range(4001, 5001), k) for k in ("yb_apy", "yb_apy_gm60", "yb_trd_max_7d", "yb_trd_max",
                                                       "pool_detached_share")}
    G = {k: load("gena", range(2001, 2501), k) for k in ("yb_apy", "yb_trd_max_7d", "yb_trd_max")}
    R = {d: {k: load(d, [0], k)[0] for k in ("yb_trd_max", "yb_apy")} for d in ("real", "real-pyth")}
    lines = [f"F4: held-out 4001-5000 ({dec.sum()} December-like); Generator A 2001-2500; real 2026 tape, peak TRD at the "
             f"fee x0.9 / x1 / x1.1 (APY at x1)",
             f"{'setting':22s} | F4: {'APY':>5s} {'gm60':>5s} {'w35':>5s} {'frozen':>6s} {'Dec fr':>6s} {'rel':>4s} | "
             f"GenA: {'APY':>5s} {'w35':>5s} {'frozen':>6s} | {'Pyth peak':>17s} {'APY':>5s} | {'Binance peak':>17s} {'APY':>5s}"]
    for j, (who, g, u) in enumerate(names):
        lab = f"{who} " + ("base" if g == 0 else f"{g:.2%}/{u:.0%}")
        rel = F["pool_detached_share"][:, j]
        rp = lambda d: " / ".join(f"{R[d]['yb_trd_max'][3 * j + k]:4.0%}" for k in range(3))  # noqa: E731
        lines.append(f"{lab:22s} | {F['yb_apy'][:, j].mean():8.2%} {np.median(F['yb_apy_gm60'][:, j]):5.2%} "
                     f"{w35(F['yb_trd_max_7d'][:, j]):5.1%} {np.mean(F['yb_trd_max'][:, j] >= .3):6.0%} "
                     f"{np.mean(F['yb_trd_max'][dec, j] >= .3):6.0%} "
                     f"{(np.mean(rel) if rel.min() >= 0 else float('nan')):4.0%} | {G['yb_apy'][:, j].mean():10.2%} "
                     f"{w35(G['yb_trd_max_7d'][:, j]):5.1%} {np.mean(G['yb_trd_max'][:, j] >= .3):6.0%} | "
                     f"{rp('real-pyth'):>17s} {R['real-pyth']['yb_apy'][3 * j + 1]:5.1%} | {rp('real'):>17s} "
                     f"{R['real']['yb_apy'][3 * j + 1]:5.1%}")
    (OUT / "summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
