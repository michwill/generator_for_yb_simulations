"""Which metric tells candidate points apart best on F4 v15, for its noise? (user question, 2026-12-17)

From v15_rescore_all.py: 64 settings (the 44 earlier picks, 19 hold picks, live), each at its own fee, on the held-out
F4 v15 paths 4001-5000. For each statistic of the per-path worst-week TRD (and the score and net yield for reference),
with 400 bootstrap resamples of the paths (the same resample for every setting):
  SNR all      the spread of the statistic across the 64 settings beyond the path noise, over that noise:
               sqrt(var_across - mean SE^2) / mean SE; how reliably it ranks candidate points in general
  resolved     the share of the 2016 pairs of settings whose difference is more than 2 bootstrap standard errors of that
               (paired) difference
  hold SNR     the gap between the no-hold and the hold picks' means over its bootstrap standard error, and the gap over
               the pooled spread within the two groups (pick by pick), and the overlap (no-hold picks better than the
               worst hold pick)
Writes results/v15-rescore-all/snr.txt.

    cd yb-btc-sim && python3 scans/opt_cma/results/metric_snr_v15.py      (with v15-rescore-all/eval fetched)
"""
import itertools
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
D = HERE / "v15-rescore-all"
RATE = 0.2


def stats(T7, MX, GM, PR, AP):
    """[settings] per statistic from [settings, paths] arrays; lower is better except score and net (negated)."""
    W = np.sort(T7, axis=1)
    n = W.shape[1]
    best = lambda q: W[:, :int(n * q)].mean(1)  # noqa: E731
    worst = lambda q: W[:, n - int(n * q):].mean(1)  # noqa: E731
    ok = (GM >= 0) & (PR >= 0)
    adj = np.where(ok, np.expm1(np.log1p(np.where(ok, GM, 0)) - RATE * np.where(ok, PR, 0)), np.nan)
    out = {"best 50%": best(.5), "best 85%": best(.85), "best 90%": best(.9), "sqrt(b50 x b90)": np.sqrt(best(.5) * best(.9)),
           "median": np.median(W, axis=1), "mean (all)": W.mean(1)}
    for q in (.10, .15, .20, .25, .35, .50):
        out[f"worst {q:.0%}"] = worst(q)
    out["sqrt(w35 x b90)"] = np.sqrt(worst(.35) * best(.9))
    out["sqrt(w25 x b90)"] = np.sqrt(worst(.25) * best(.9))
    out["share peak >= 30%"] = (MX >= .3).mean(1)
    out["score (-)"] = -np.nanmedian(adj, axis=1)
    out["net (-)"] = -np.expm1(np.log1p(AP.mean(1)) - RATE * np.maximum(PR, 0).mean(1))
    return out


def main() -> None:
    names = json.load(open(D / "names.json"))
    ids = list(range(4001, 5001))
    Z = [np.load(D / "eval" / f"{i:04d}.npz") for i in ids]
    get = lambda k: np.array([z[k][:, 0] for z in Z]).T  # noqa: E731  [settings, paths]
    T7, MX, GM, PR, AP = (get(k) for k in ("yb_trd_max_7d", "yb_trd_max", "yb_apy_gm60", "yb_pressure_frac_avg", "yb_apy"))
    S = stats(T7, MX, GM, PR, AP)
    rng = np.random.default_rng(0)
    B = 400
    boot = {m: [] for m in S}
    n = T7.shape[1]
    for _ in range(B):
        k = rng.integers(0, n, n)
        Sb = stats(T7[:, k], MX[:, k], GM[:, k], PR[:, k], AP[:, k])
        for m in S:
            boot[m].append(Sb[m])
    hold = np.array([x.startswith("hold") for x in names])
    live = np.array([x.startswith("live") for x in names])
    nohold = ~hold & ~live
    pairs = list(itertools.combinations(range(len(names)), 2))
    rows = []
    for m, v in S.items():
        Bm = np.array(boot[m])                                  # [B, settings]
        se = Bm.std(0)
        noise = np.mean(se)
        signal = np.sqrt(max(np.var(v) - np.mean(se ** 2), 0.0))
        diffs = np.array([[Bm[:, a] - Bm[:, b] for a, b in pairs]])[0]  # [pairs, B]
        dv = np.array([v[a] - v[b] for a, b in pairs])
        resolved = np.mean(np.abs(dv) > 2 * diffs.std(1))
        gap = v[nohold].mean() - v[hold].mean()
        gse = (Bm[:, nohold].mean(1) - Bm[:, hold].mean(1)).std()
        sd = np.sqrt(((nohold.sum() - 1) * v[nohold].var(ddof=1) + (hold.sum() - 1) * v[hold].var(ddof=1))
                     / (nohold.sum() + hold.sum() - 2))
        overlap = int(np.sum(v[nohold] < v[hold].max()))
        rows.append((signal / noise, m, resolved, gap / gse, gap / sd, overlap))
    lines = [f"F4 v15 held-out {n} paths; {len(names)} settings ({hold.sum()} hold, {nohold.sum()} no-hold, live); "
             f"{B} bootstrap resamples", f"{'statistic':20s} {'SNR all':>8s} {'resolved':>8s} | {'hold SNR paths':>14s} "
             f"{'hold SNR picks':>14s} {'overlap':>8s}"]
    for snr, m, res, hp, hk, ov in sorted(rows, reverse=True):
        lines.append(f"{m:20s} {snr:8.1f} {res:8.0%} | {hp:14.1f} {hk:14.1f} {ov:5d}/{nohold.sum()}")
    (D / "snr.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
