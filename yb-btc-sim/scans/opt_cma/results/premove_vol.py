"""Does volatility just before a big fall help the pool follow it? (user question, 2026-12-16)

The idea: what keeps price_scale attached in a crash is a re-peg reserve built before it, and volatile markets before
the move might leave a bigger one than calm ones. Tested on the outcome, without the reserve itself: the held-out F4
v14 paths 4001-5000 (2026), each path's worst 72 h fall, and the volatility of the hourly log returns before it
  vol7 / vol30 / vol90   the standard deviation over the 7 / 30 / 90 days before the fall starts (annualised)
  vol7 / vol90           the last week against the quarter before (was it livelier just before?)
against whether each pick (all-picks-y2026-v14.json, at its own fee) and live followed: peak TRD under 30% over the
year. December-like paths only (the fall >= 8 of the path's own hourly standard deviations x sqrt(72)), starting at
least 90 days into the year. Also the real 2026 tape (Binance) for reference.

    cd yb-btc-sim && SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 uv run python scans/opt_cma/results/premove_vol.py
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.stats import rankdata, spearmanr

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent.parent / "lib"), str(HERE.parent.parent.parent / "synth"), str(HERE.parent)]
IDS = np.arange(4001, 5001)
D7, D30, D90 = 24 * 7, 24 * 30, 24 * 90
ANN = np.sqrt(24 * 365)


def features(lp: np.ndarray) -> dict:
    r = np.diff(lp)
    d = lp[72:] - lp[:-72]
    t0 = int(np.argmin(d))
    out = {"t0_days": t0 / 24, "fall": float(-d[t0]), "speed": float(-d[t0] / (np.std(r) * np.sqrt(72)))}
    for name, n in (("vol7", D7), ("vol30", D30), ("vol90", D90)):
        out[name] = float(np.std(r[t0 - n:t0]) * ANN) if t0 >= n else np.nan
    out["vol7/vol90"] = out["vol7"] / out["vol90"]
    out["trend7"] = float(lp[t0] - lp[t0 - D7]) if t0 >= D7 else np.nan
    return out


def one(seed: int) -> dict:
    import gridscan as G
    lp, _ = G.f4_window_path(int(seed), P0)
    return features(lp)


def init():
    global P0
    import gridscan as G
    P0 = G.real_price(G.T0)


def main() -> None:
    cache = HERE / "december-like" / "premove-v14-y2026-4001-5000.npz"
    if cache.exists():
        z = np.load(cache)
        F = {k: z[k] for k in z.files}
    else:
        with ProcessPoolExecutor(min(32, os.cpu_count() or 4), initializer=init) as ex:
            rows = list(ex.map(one, IDS, chunksize=8))
        F = {k: np.array([r[k] for r in rows]) for k in rows[0]}
        np.savez_compressed(cache, **F)
    # the real 2026 tape, hourly closes from the Binance klines
    import gridscan as G
    from windows import klines
    close, e0, _ = klines()
    ts = np.arange(G.T0, G.T1 + 1, 3600)
    real = features(np.log(close[ts - 1 - e0]))

    rows = json.load(open(HERE / "all-picks-y2026-v14.json"))
    picks = [r for r in rows if not r["live"]] + [r for r in rows if r["live"]][:1]
    TRD = []
    for r in picks:
        P = np.load(HERE / r["run"] / "driver-static-paths.npz")
        z = np.load(HERE / r["run"] / "driver-static.npz")
        assert np.array_equal(P["ids"], IDS)
        c = P["trd_max"].shape[1] - 1 if r["live"] else 0
        j = int(np.argmin(abs(P["fees"] - (0.003 if r["live"] else z["own_fee"][0]))))
        TRD.append(P["trd_max"][:, c, j].astype(float))
    TRD = np.array(TRD)                                   # picks x paths
    froze = TRD >= 0.3
    sel = (F["speed"] >= 8) & (F["t0_days"] >= 90)
    print(f"{sel.sum()} December-like paths with the fall at least 90 days in (of {np.sum(F['speed'] >= 8)} December-like)")
    print(f"real 2026 (Binance): worst 72 h fall {real['fall']:.1%} at day {real['t0_days']:.0f}, speed {real['speed']:.1f}; "
          + ", ".join(f"{k} {real[k]:.2f}" for k in ("vol7", "vol30", "vol90", "vol7/vol90")))
    for k in ("vol7", "vol30", "vol90", "vol7/vol90"):
        print(f"  its {k} sits at the {np.mean(F[k][sel] < real[k]):.0%} percentile of the December-like F4 paths")

    share = froze[:, sel].mean(0)                         # per path: the share of the 45 settings that froze
    print(f"\nper path, the share of the {len(picks)} settings (44 picks + live) that froze; Spearman rho with:")

    def partial(x, y, controls):  # rank partial correlation
        rx, ry = rankdata(x), rankdata(y)
        C = np.column_stack([np.ones(len(x))] + [rankdata(c) for c in controls])
        ex = rx - C @ np.linalg.lstsq(C, rx, rcond=None)[0]
        ey = ry - C @ np.linalg.lstsq(C, ry, rcond=None)[0]
        return np.corrcoef(ex, ey)[0, 1]

    ctl = [F["fall"][sel], F["t0_days"][sel]]
    rng = np.random.default_rng(0)
    for k in ("vol7", "vol30", "vol90", "vol7/vol90", "trend7", "fall", "t0_days"):
        x = F[k][sel]
        rho = spearmanr(x, share)[0]
        pr = partial(x, share, [c for c, n in zip(ctl, ("fall", "t0_days")) if n != k])
        null = np.percentile([abs(spearmanr(x, rng.permutation(share))[0]) for _ in range(500)], 95)
        print(f"  {k:12s} rho {rho:+.2f}  (given the fall size and its timing: {pr:+.2f}; chance |rho| {null:.2f})")

    # the freeze rate by tercile of the pre-fall volatility, for live and for the picks' median
    print("\nfrozen share by the 30-day volatility before the fall (terciles of the December-like paths):")
    x = F["vol30"][sel]
    q = np.quantile(x, [1 / 3, 2 / 3])
    bins = [x < q[0], (x >= q[0]) & (x < q[1]), x >= q[1]]
    names = [f"calm (< {q[0]:.0%} a year)", f"middle", f"volatile (>= {q[1]:.0%})"]
    for nm, b in zip(names, bins):
        fz = froze[:, sel][:, b].mean(1)
        print(f"  {nm:22s} {b.sum():3d} paths: live {fz[-1]:.0%}, picks median {np.median(fz[:-1]):.0%} "
              f"({np.percentile(fz[:-1], 10):.0%}-{np.percentile(fz[:-1], 90):.0%}); mean fall {F['fall'][sel][b].mean():.1%}")
    # per pick: does a livelier last week help?
    a = []
    for i in range(len(picks)):
        y = ~froze[i, sel]
        if 0 < y.sum() < len(y):
            rk = rankdata(F["vol30"][sel])
            a.append((rk[y].sum() - y.sum() * (y.sum() + 1) / 2) / (y.sum() * (~y).sum()))
    a = np.array(a)
    print(f"\nper setting, AUC of the 30-day volatility for following (0.5 = none): median {np.median(a):.2f}, "
          f"{np.mean(a > .5):.0%} of {len(a)} above 0.5")


if __name__ == "__main__":
    main()
