"""Does donation buy robustness against freezing, and at what yield? (user question, 2026-12-16) From the stage-1 map
(mingeo-map-y2026-v14: 2048 Sobol points, donation 0-6%, F4 v14 paths 1-500 with their worst weeks saved): each point's
share of December-like paths (a 72 h fall of 8+ standard deviations) with a worst week of 30%+ (the freeze proxy),
against its donation, score and APY.
Run from yb-btc-sim/:  SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 uv run python scans/opt_cma/results/donation_tradeoff.py
"""
import glob
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent.parent / "lib"), str(HERE.parent.parent.parent / "synth"), str(HERE.parent)]
R = HERE / "mingeo-map-y2026-v14"


def speed(a):
    import gridscan as G
    lp, _ = G.f4_window_path(int(a[0]), a[1])
    sh = np.std(np.diff(lp))
    return float(-np.min(lp[72:] - lp[:-72]) / (sh * np.sqrt(72)))


def main() -> None:
    import gridscan as G
    from scipy.stats import rankdata
    ids = np.load(R / "gen-0000.npz")["ids"]
    cache = HERE / "december-like" / f"speed-map-{ids[0]}-{ids[-1]}.npz"
    if cache.exists():
        sp = np.load(cache)["speed"]
    else:
        p0 = G.real_price(G.T0)
        with ProcessPoolExecutor(16) as ex:
            sp = np.array(list(ex.map(speed, [(int(i), p0) for i in ids], chunksize=8)))
        np.savez_compressed(cache, ids=ids, speed=sp)
    dec = sp >= 8
    H = [json.loads(line) for line in open(R / "history.jsonl")]
    T = {int(Path(f).stem[4:]): np.load(f)["trd7"][:, :, 0] for f in sorted(glob.glob(str(R / "gen-[0-9][0-9][0-9][0-9].npz")))}
    dkey = next(k for k in H[0]["params"] if "donation" in k)
    don = np.array([h["params"][dkey] for h in H])
    fee = np.array([h["fee"] for h in H]); score = np.array([h["raw"] for h in H])
    apy = np.array([h.get("apy_at_fee", np.nan) for h in H])
    frz = np.array([np.mean(T[h["gen"]][dec, h["c"]] >= 0.30) for h in H])
    frz_all = np.array([np.mean(T[h["gen"]][:, h["c"]] >= 0.30) for h in H])
    live = T[0][:, -1]
    print(f"map: {len(H)} points on {len(ids)} paths ({dec.sum()} December-like); freeze proxy: the share of December-like "
          f"paths with a worst week of 30%+ (live: {np.mean(live[dec] >= .3):.0%}; all paths {np.mean(live >= .3):.0%})")
    bins = [0, 0.001, 0.005, 0.01, 0.02, 0.04, 0.061]
    print(f"{'donation':>13s} {'points':>6s} | {'freeze Dec-like':>15s} {'freeze all':>10s} | {'score':>7s} {'APY':>6s} | {'score >= 2%':>11s}")
    for a, b in zip(bins[:-1], bins[1:]):
        m = (don >= a) & (don < b)
        print(f"{a:5.1%} - {b:5.1%} {m.sum():6d} | {np.nanmedian(frz[m]):15.0%} {np.nanmedian(frz_all[m]):10.0%} | "
              f"{np.nanmedian(score[m]) * 100:6.2f}% {np.nanmedian(apy[m]) * 100:5.2f}% | {np.mean(score[m] >= 0.02):11.1%}")
    ok = np.isfinite(frz) & np.isfinite(score)
    X = np.column_stack([rankdata(don[ok]), rankdata(fee[ok]), np.ones(ok.sum())]) / ok.sum()
    for name, y in (("freeze, Dec-like", frz[ok]), ("score", score[ok]), ("APY", apy[ok])):
        c = np.linalg.lstsq(X, rankdata(y) / ok.sum(), rcond=None)[0]
        print(f"  rank regression of {name:16s} on donation and fee: donation {c[0]:+.2f}, fee {c[1]:+.2f}")
    # among points that keep the yield: the best freeze rates, and their donations
    good = ok & (score >= 0.02)
    o = np.argsort(frz[good])[:10]
    print(f"\nthe 10 lowest freeze rates among the {good.sum()} points with a score of 2%+:")
    for i in np.flatnonzero(good)[o]:
        print(f"  freeze {frz[i]:.0%} (all {frz_all[i]:.0%}), donation {don[i]:.2%}, fee {fee[i] * 1e4:.0f} bp, score {score[i]:.2%}, APY {apy[i]:.2%}")


if __name__ == "__main__":
    main()
