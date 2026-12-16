"""The TRD trigger (pool.trd_detach: RPF 0 while TRD >= x with the scale above the oracle, unless the storm regime is on;
patches/twocrypto-trd-detach.patch + harness-yb-trd-detach.patch), first local check (user request, 2026-12-16).

g38c11 (its own driver) and live (its RPF driver switched on with storm RPF = calm RPF and g38c11's regime windows, so
it runs as live until the trigger fires), each at trd_detach 0 / 0.25% / 0.5% / 1% / 2%, on the 131 December-like
held-out F4 slides (premove_vol.py) and 200 other held-out paths (4001-5000, not December-like) for the yield cost.

    cd yb-btc-sim && SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 uv run python scans/opt_cma/results/trd_trigger_check.py
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib")]
OUT = HERE / "trd-trigger"
XS = (0.0, 0.0025, 0.005, 0.01, 0.02)


def main() -> None:
    import pps_trace as T
    names, (cand, live) = T.candidates("minmix-ms-y2026-v14-f20w-s0", "chosen")
    drv = {k: cand[k] for k in ("pool.regime_short_hl", "pool.regime_long_hl", "pool.regime_hot", "pool.rpf_update_s",
                                "pool.hot_exit")}
    live_drv = {**live, **drv, "pool.hot_rpf": live["pool.reserved_profit_fraction"]}
    C = [{**cand, "pool.trd_detach": x} for x in XS] + [{**live_drv, "pool.trd_detach": x} for x in XS]
    F = np.load(HERE / "december-like" / "premove-v14-y2026-4001-5000.npz")
    ids = np.arange(4001, 5001)
    slides = ids[(F["speed"] >= 8) & (F["t0_days"] >= 90)]
    other = ids[F["speed"] < 8][:200]
    OUT.mkdir(exist_ok=True)
    json.dump({"source": "f4", "candidates": C, "fees": []}, open(OUT / "gen.json", "w"))
    todo = [i for i in np.r_[slides, other] if not (OUT / "eval" / f"{i}.npz").exists()]
    if todo:
        subprocess.run([sys.executable, str(HERE.parent / "evaluate.py"), "--job", str(OUT / "gen.json"),
                        ",".join(map(str, todo)), str(OUT / "eval"), "--procs", "5", "--workers", "10"], check=True)
    get = lambda i, k: np.load(OUT / "eval" / f"{i}.npz")[k][:, 0]  # noqa: E731
    S = {k: np.array([get(i, k) for i in slides]) for k in ("yb_trd_max", "yb_apy", "pool_detached_share")}
    O = {k: np.array([get(i, k) for i in other]) for k in ("yb_trd_max", "yb_apy", "pool_detached_share")}
    print(f"{len(slides)} December-like slides, {len(other)} other paths")
    print(f"{'setting':22s} | slides: frozen  peak med  APY   on | other: APY   peak med  on")
    for j, c in enumerate(C):
        who = "g38c11" if j < len(XS) else "live (driver on)"
        x = XS[j % len(XS)]
        print(f"{who:16s} {x:5.2%} | {np.mean(S['yb_trd_max'][:, j] >= .3):12.0%} {np.median(S['yb_trd_max'][:, j]):8.1%} "
              f"{np.mean(S['yb_apy'][:, j]):5.2%} {np.mean(np.maximum(S['pool_detached_share'][:, j], 0)):4.0%} | "
              f"{np.mean(O['yb_apy'][:, j]):10.2%} {np.median(O['yb_trd_max'][:, j]):8.1%} "
              f"{np.mean(np.maximum(O['pool_detached_share'][:, j], 0)):4.0%}")


if __name__ == "__main__":
    main()
