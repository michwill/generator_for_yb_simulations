"""On which extreme F4 paths do the picks that held up on both real feeds beat the picks that failed on Pyth, and what
do those paths look like? (user question, 2026-12-15)

Groups (realistic fees, below 120 bp): ROBUST = both real feeds under 20% at the own fee and at >= 80% of the sweep
fees within /1.6..x1.6; NOT = Pyth above 30% at the own fee and <= 40% of those fees under 20% on Pyth. Per held-out
F4 path: the gap D = mean peak TRD of NOT - of ROBUST. Extreme paths: both groups' mean peak >= 30%. A split-half check
(half of each group against the other halves) tests whether D is a property of the paths or noise. The paths with
the largest D among the extreme ones are then described by price-only features, against the other extreme paths, and
the real 2026 tape is placed on the same features.
Run from yb-btc-sim/:  SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 uv run python scans/opt_cma/results/discriminating_paths.py
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent.parent / "lib"), str(HERE.parent.parent.parent / "synth")]


def describe(lp: np.ndarray) -> dict:
    """Price-only features of an hourly log-price path."""
    n = len(lp)
    d72 = lp[72:] - lp[:-72]
    i = int(np.argmin(d72))                      # the worst 72 h fall starts at hour i
    typ72 = np.median(np.abs(d72))
    r = np.diff(lp)
    sig = np.std(r)
    pre = lp[i] - lp[max(0, i - 720)]            # the 30 days before it
    pre_vol = np.std(r[max(0, i - 168):i]) / sig if i > 24 else np.nan  # the week before, against the path's volatility
    post = lp[min(n - 1, i + 72 + 336)] - lp[i + 72]  # 14 days after its low
    run = np.maximum.accumulate(lp)
    dd = 1 - np.exp(lp - run)
    legs, inside = 0, False                      # separate drawdowns beyond 20% from the running high
    for x in dd:
        if x > 0.2 and not inside:
            legs, inside = legs + 1, True
        elif x < 0.05:
            inside = False
    rise_before = max((lp[k + 72] - lp[k] for k in range(max(0, i - 720), max(1, i - 72))), default=0.0)
    d24 = lp[24:] - lp[:-24]
    return {"72h fall, x typical": -d72[i] / typ72, "72h fall, %": 1 - np.exp(d72[i]), "crash day": i / 24,
            "30d before, %": np.expm1(pre), "vol the week before / path vol": pre_vol, "14d rebound, %": np.expm1(post),
            "max drawdown, %": dd.max(), "legs > 20%": legs, "year return, %": np.expm1(lp[-1] - lp[0]),
            "hourly vol, %": sig * 100, "largest 72h rise in the 30d before, %": np.expm1(rise_before),
            "24h fall, x typical": -d24.min() / np.median(np.abs(d24)), "time below the year start, share": np.mean(lp < lp[0])}


def feats(job):
    import gridscan as G
    seed, p0 = job
    lp, _ = G.f4_window_path(int(seed), p0)
    return describe(lp)


def main() -> None:
    os.chdir(HERE)
    rows = [r for r in json.load(open("all-picks-y2026-v14.json")) if not r["live"]]
    try:
        rows += [r for r in json.load(open("minmix-partial.json")) if r["label"].startswith("mix")]
    except FileNotFoundError:
        pass
    R, N = [], []
    for r in rows:
        if r["f4"]["fee"] >= 0.012:
            continue
        d = {}
        for sfx in ("-real-pyth", "-real"):
            P = np.load(f"{r['run']}/driver-static{sfx}-paths.npz"); z = np.load(f"{r['run']}/driver-static{sfx}.npz")
            f = P["fees"]; j = int(np.argmin(abs(f - z["own_fee"][0]))); d[sfx] = (f, P["trd_max"][0, 0, :], j)
        f, py, j = d["-real-pyth"]; _, bi, _ = d["-real"]
        band = (f >= f[j] / 1.6) & (f <= f[j] * 1.6)
        if py[j] < .2 and bi[j] < .2 and np.mean(((py < .2) & (bi < .2))[band]) >= .8:
            R.append(r)
        elif py[j] > .3 and np.mean((py < .2)[band]) <= .4:
            N.append(r)
    print("ROBUST:", ", ".join(r["label"] for r in R))
    print("NOT:   ", ", ".join(r["label"] for r in N))
    def peaks(group):
        out = []
        for r in group:
            P = np.load(f"{r['run']}/driver-static-paths.npz"); z = np.load(f"{r['run']}/driver-static.npz")
            j = int(np.argmin(abs(P["fees"] - z["own_fee"][0]))); out.append(P["trd_max"][:, 0, j].astype(float))
        return np.array(out)
    PR, PN = peaks(R), peaks(N)
    ids = np.load(f"{R[0]['run']}/driver-static-paths.npz")["ids"]
    D = PN.mean(0) - PR.mean(0)
    ext = (PR.mean(0) >= .3) & (PN.mean(0) >= .3)
    print(f"\n{len(ids)} F4 paths; extreme (both groups' mean peak >= 30%): {ext.sum()}")
    print(f"mean peak on all paths: ROBUST {PR.mean() * 100:.1f}, NOT {PN.mean() * 100:.1f}; on the extreme paths: "
          f"ROBUST {PR[:, ext].mean() * 100:.1f}, NOT {PN[:, ext].mean() * 100:.1f}")
    rng = np.random.default_rng(0); cs = []
    for _ in range(200):  # split-half: does each half of the groups find the same paths?
        a, b = rng.permutation(len(R)), rng.permutation(len(N))
        h = len(R) // 2, len(N) // 2
        D1 = PN[b[:h[1]]].mean(0) - PR[a[:h[0]]].mean(0); D2 = PN[b[h[1]:]].mean(0) - PR[a[h[0]:]].mean(0)
        cs.append(np.corrcoef(D1[ext], D2[ext])[0, 1])
    print(f"split-half consistency of the per-path gap on the extreme paths: r = {np.mean(cs):+.2f} "
          f"(5-95%: {np.percentile(cs, 5):+.2f} .. {np.percentile(cs, 95):+.2f})")
    cache = HERE / "december-like" / f"describe-v14-y2026-{ids[0]}-{ids[-1]}.npz"
    if cache.exists():
        F = np.load(cache, allow_pickle=True)["F"].item()
    else:
        import gridscan as G
        p0 = G.real_price(G.T0)
        with ProcessPoolExecutor(min(32, os.cpu_count() or 4)) as ex:
            fl = list(ex.map(feats, [(int(i), p0) for i in ids], chunksize=8))
        F = {k: np.array([f[k] for f in fl], dtype=float) for k in fl[0]}
        np.savez_compressed(cache, F=np.array(F, dtype=object), ids=ids)
    import gridscan as G
    from windows import klines
    close, e0, _ = klines()
    t = np.arange(G.T0, G.T0 + 3600 * (G.H + 1), 3600)
    real = describe(np.log(close[t - 1 - e0].astype(float)))
    e = np.flatnonzero(ext)
    top = e[D[e] >= np.percentile(D[e], 75)]     # the extreme paths where ROBUST beats NOT the most
    rest = e[D[e] < np.percentile(D[e], 75)]
    print(f"the gap on the extreme paths: median {np.median(D[e]) * 100:+.1f} pp; the top quarter ({len(top)} paths) "
          f"{np.median(D[top]) * 100:+.1f} pp")
    from scipy.stats import mannwhitneyu
    print(f"\n{'feature':40s} {'top-gap extreme':>16s} {'other extreme':>14s} {'all paths':>10s} {'p':>7s} | real 2026 (percentile among all)")
    for k, v in F.items():
        a, b = v[top], v[rest]
        p = mannwhitneyu(a[np.isfinite(a)], b[np.isfinite(b)]).pvalue
        print(f"{k:40s} {np.nanmedian(a):16.2f} {np.nanmedian(b):14.2f} {np.nanmedian(v):10.2f} {p:7.3f} | "
              f"{real[k]:.2f} ({np.mean(v <= real[k]) * 100:.0f}th)")


if __name__ == "__main__":
    main()
