"""Hold-and-release, a quick check (user request, 2026-12-16): earn a re-peg reserve while on peg, spend it only on a
trigger. Two versions, each at bands b = 0.5 / 1 / 2 / 3%:
  (a) static   pool.adjustment_step_min = b/5: the pool does not re-peg while |oracle / scale - 1| < b, in both
               directions (an existing parameter, live 1e-10; adjustment_step_max raised where needed so that
               step_min / step_max <= 0.6, or it could never re-peg)
  (b) driver   pool.hold_gap = b, hold_up = 10% (patches/twocrypto-hold.patch + harness-yb-hold.patch): the driver holds
               re-pegs (as an admin setting adjustment_step_min = adjustment_step_max) unless the regime is hot, the
               scale is >= b above the oracle (the price falling away) or the oracle >= 10% above the scale
for g38c11 and live (its RPF driver on with storm RPF = calm RPF and g38c11's regime windows: live until the driver
acts), on the held-out F4 v14 paths 4001-5000 (December-like: speed >= 8). Writes results/hold-check/.

    cd yb-btc-sim && SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 SCAN_KLINES=... .venv/bin/python \\
        scans/opt_cma/results/hold_check.py --hosts blade-a10,... [--ids 4001-5000] [--local --procs 2]
"""
import argparse
import json
import sys
from argparse import Namespace
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib")]
BANDS = (0.005, 0.01, 0.02, 0.03)
OUT = HERE / "hold-check"


def candidates():
    import pps_trace as T
    _, (cand, live) = T.candidates("minmix-ms-y2026-v14-f20w-s0", "chosen")
    drv = {k: cand[k] for k in ("pool.regime_short_hl", "pool.regime_long_hl", "pool.regime_hot", "pool.rpf_update_s",
                                "pool.hot_exit")}
    live = {**live, **drv, "pool.hot_rpf": live["pool.reserved_profit_fraction"]}
    names, C = [], []
    for who, base in (("g38c11", cand), ("live", live)):
        smax = base["pool.adjustment_step_max"]
        off = {"pool.adjustment_step_min": 1e-10, "pool.adjustment_step_max": smax, "pool.hold_gap": 0.0,
               "pool.hold_up": 0.1}
        names.append(f"{who} base")
        C.append({**base, **off})
        for b in BANDS:
            names.append(f"{who} (a) band {b:.1%}")
            C.append({**base, **off, "pool.adjustment_step_min": b / 5,
                      "pool.adjustment_step_max": max(smax, b / 5 / 0.6)})
        for b in BANDS:
            names.append(f"{who} (b) hold {b:.1%}")
            C.append({**base, **off, "pool.hold_gap": b})
    return names, C


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hosts", default="")
    ap.add_argument("--ids", default="4001-5000")
    ap.add_argument("--procs", type=int, default=16)
    ap.add_argument("--workers", type=int, default=112)
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    import optimize as O
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    names, C = candidates()
    json.dump({"source": "f4", "candidates": C, "fees": []}, open(out / "gen.json", "w"))
    json.dump(names, open(out / "names.json", "w"))
    lo, hi = map(int, a.ids.split("-")) if "-" in a.ids else (int(a.ids), int(a.ids))
    ids = list(range(lo, hi + 1))
    args = Namespace(hosts=a.hosts, procs=a.procs, workers=a.workers, stall=900, local=a.local, run="hold-check")
    got = O.evaluate_jobs([(out / "gen.json", out / "eval", ids, "f4")], args, out / "logs")[0]
    get = lambda k: np.array([np.load(out / "eval" / f"{i:04d}.npz")[k][:, 0] for i in got])  # noqa: E731
    mx, apy, w7, rel, nreb = (get(k) for k in ("yb_trd_max", "yb_apy", "yb_trd_max_7d", "pool_detached_share",
                                               "n_rebalances"))
    sp = np.load(HERE / "december-like" / "speed-v14-y2026-4001-5000-1000.npz")
    dec = np.isin(got, sp["ids"][sp["speed"] >= 8])
    n = len(got)
    w35 = lambda x: np.sort(x)[int(.65 * len(x)):].mean()  # noqa: E731
    print(f"{n} held-out F4 paths ({dec.sum()} December-like)")
    print(f"{'setting':24s} | {'APY':>6s} {'w35 week':>8s} {'frozen':>6s} | Dec-like: {'frozen':>6s} {'peak med':>8s} | "
          f"{'released':>8s} {'re-pegs':>7s}")
    for j, name in enumerate(names):
        print(f"{name:24s} | {apy[:, j].mean():6.2%} {w35(w7[:, j]):8.1%} {np.mean(mx[:, j] >= .3):6.0%} | "
              f"{'':9s} {np.mean(mx[dec, j] >= .3):6.0%} {np.median(mx[dec, j]):8.1%} | "
              f"{np.mean(rel[:, j]) if rel[:, j].min() >= 0 else float('nan'):8.0%} {np.mean(nreb[:, j]):7.0f}")


if __name__ == "__main__":
    main()
