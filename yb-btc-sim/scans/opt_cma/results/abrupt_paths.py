"""Do picks that hold up on the real Pyth feed differ on paths with abrupt moves? (user question, 2026-12-15)

Each held-out F4 v14 path (4001-5000) is described by price only: its largest fall and largest rise over 1, 6, 24 and
72 hours, each in units of the path's own median absolute move over that horizon. For each measure, the top 10% and
25% most abrupt paths form a subset; each pick's damage there (mean peak TRD, mean worst-week TRD) is rank-correlated
with its real Pyth robustness (the mean Pyth peak over the sweep fees within /1.6..x1.6 of its own fee), against a
permutation threshold. The real 2026 tape gets the same measures, to place it among the paths.
Run from yb-btc-sim/:  SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 uv run python scans/opt_cma/results/abrupt_paths.py
"""
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent.parent / "lib"), str(HERE.parent.parent.parent / "synth")]
H = (1, 6, 24, 72)


def features(lp: np.ndarray) -> dict:
    out = {}
    for k in H:
        d = lp[k:] - lp[:-k]
        typ = np.median(np.abs(d))
        out[f"fall {k}h"] = -d.min() / typ
        out[f"rise {k}h"] = d.max() / typ
        out[f"move {k}h"] = np.abs(d).max() / typ
    return out


def path_features(job):
    import gridscan as G
    seed, p0 = job
    lp, _ = G.f4_window_path(int(seed), p0)
    return features(lp)


def main() -> None:
    os.chdir(HERE)
    rows = [r for r in json.load(open("all-picks-y2026-v14.json")) if not r["live"]]
    try:
        rows += [r for r in json.load(open("minmix-partial.json")) if r["label"].startswith("mix")]
    except FileNotFoundError:
        pass
    ids = np.load(f"{rows[0]['run']}/driver-static-paths.npz")["ids"]
    cache = HERE / "december-like" / f"abrupt-v14-y2026-{ids[0]}-{ids[-1]}.npz"
    if cache.exists():
        z = np.load(cache, allow_pickle=True); F = z["F"].item()
    else:
        import gridscan as G
        p0 = G.real_price(G.T0)
        with ProcessPoolExecutor(min(32, os.cpu_count() or 4)) as ex:
            fl = list(ex.map(path_features, [(int(i), p0) for i in ids], chunksize=8))
        F = {k: np.array([f[k] for f in fl]) for k in fl[0]}
        np.savez_compressed(cache, F=np.array(F, dtype=object), ids=ids)
    # the real 2026 tape (the scan's window), from the hourly Binance closes the scans use
    import gridscan as G
    from windows import klines
    close, e0, _ = klines()
    t = np.arange(G.T0, G.T0 + 3600 * (G.H + 1), 3600)
    real = features(np.log(close[t - 1 - e0].astype(float)))
    # targets and per-pick damage on each subset
    target, peak, week = [], [], []
    for r in rows:
        P = np.load(f"{r['run']}/driver-static-real-pyth-paths.npz"); z = np.load(f"{r['run']}/driver-static-real-pyth.npz")
        f = P["fees"]; j = int(np.argmin(abs(f - z["own_fee"][0]))); own = f[j]; band = (f >= own / 1.6) & (f <= own * 1.6)
        target.append(P["trd_max"][0, 0, band].mean())
        P = np.load(f"{r['run']}/driver-static-paths.npz"); z = np.load(f"{r['run']}/driver-static.npz")
        j = int(np.argmin(abs(P["fees"] - z["own_fee"][0])))
        assert np.array_equal(P["ids"], ids)
        peak.append(P["trd_max"][:, 0, j].astype(float)); week.append(P["trd7"][:, 0, j].astype(float))
    target, peak, week = np.array(target), np.array(peak), np.array(week)
    from scipy.stats import spearmanr
    tests = {}
    for k, v in F.items():
        for top in (10, 25):
            m = v >= np.percentile(v, 100 - top)
            for name, A in (("peak", peak), ("worst week", week)):
                tests[(k, top, name)] = A[:, m].mean(1)
                tests[(k, top, name + ", the rest")] = A[:, ~m].mean(1)
    rng = np.random.default_rng(0)
    V = np.array(list(tests.values()))
    rank = lambda x: np.argsort(np.argsort(x, -1), -1).astype(float)  # noqa: E731
    Rv, Rt = rank(V), rank(target)
    def corr(X, t):
        Xc = X - X.mean(1, keepdims=True); tc = t - t.mean(-1, keepdims=True)
        return (Xc @ tc.T) / np.sqrt((Xc ** 2).sum(1, keepdims=True) * (tc ** 2).sum(-1))
    rho = corr(Rv, Rt[None])[:, 0]
    null = np.abs(corr(Rv, np.array([rng.permutation(Rt) for _ in range(1000)]))).max(0)
    print(f"{len(rows)} picks, {len(ids)} F4 paths; {len(tests)} subset statistics; chance level for the best |rho|: "
          f"{np.percentile(null, 95):.2f}")
    print("\nthe real 2026 tape among the F4 paths (its percentile on each abruptness measure):")
    print("  " + "  ".join(f"{k} {real[k]:.0f}x ({np.mean(F[k] <= real[k]) * 100:.0f}th)" for k in F))
    print("\nbest subsets (positive rho: less damage there goes with more robustness on Pyth):")
    keys = list(tests)
    for i in np.argsort(-rho)[:10]:
        k, top, name = keys[i]; print(f"  rho {rho[i]:+.2f}  top {top}% by {k:9s}: mean {name}")
    print("most negative:")
    for i in np.argsort(rho)[:5]:
        k, top, name = keys[i]; print(f"  rho {rho[i]:+.2f}  top {top}% by {k:9s}: mean {name}")
    # the two pairs on the most abrupt paths
    labs = [r["label"] for r in rows]
    pairs = [l for l in labs if any(t in l for t in ("g39c6", "g72c8", "g38c11", "g18c14"))]
    print("\nthe pairs: mean peak TRD on the top-10% most abrupt paths by each measure (and on all paths)")
    print(f"  {'':24s} {'all':>6s} " + " ".join(f"{k:>9s}" for k in F))
    for l in pairs:
        i = labs.index(l)
        print(f"  {l:24s} {peak[i].mean() * 100:6.1f} " + " ".join(
            f"{peak[i][F[k] >= np.percentile(F[k], 90)].mean() * 100:9.1f}" for k in F))


if __name__ == "__main__":
    main()
