"""Which statistic of the per-path worst-week TRD tells the hold-and-release picks from the earlier ones best, for its
noise? (user question, 2026-12-16)

Picks as hold_metrics.py (44 earlier, 6 hold), at their own fees, on held-out F4 (4001-5000) and Generator A
(2001-2500). For each statistic:
  gap        the earlier picks' mean minus the hold picks' mean (positive: the hold picks lower = better)
  SNR paths  gap / its bootstrap standard error over paths (1000 resamples of the paths, the same for every pick):
             how far the gap stands above the noise of a finite path set
  SNR picks  gap / the pooled spread of the statistic within the two groups (Cohen's d): how cleanly the groups
             separate, pick by pick
  overlap    how many earlier picks are better than the worst hold pick

    cd yb-btc-sim && SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 uv run python scans/opt_cma/results/metric_snr.py
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib"), str(HERE)]
import compare_picks as C  # noqa: E402
from hold_metrics import HOLD  # noqa: E402


def stats(W: np.ndarray) -> dict:
    """W: picks x paths (sorted along paths inside)."""
    W = np.sort(W, axis=1)
    n = W.shape[1]
    best = lambda q: W[:, :int(n * q)].mean(1)  # noqa: E731
    worst = lambda q: W[:, n - int(n * q):].mean(1)  # noqa: E731
    return {"best 50%": best(.5), "best 85%": best(.85), "best 90%": best(.9),
            "sqrt(b50 x b90)": np.sqrt(best(.5) * best(.9)), "worst 10%": worst(.10), "worst 25%": worst(.25),
            "worst 35%": worst(.35), "worst 50%": worst(.5), "sqrt(w35 x b90)": np.sqrt(worst(.35) * best(.9)),
            "mean (all)": W.mean(1), "share >= 30%": (W >= .3).mean(1), "median": np.median(W, axis=1)}


def main() -> None:
    rows = json.load(open(HERE / "all-picks-y2026-v14.json"))
    earlier = [(r["run"], False) for r in rows if not r["live"]]
    hold = [(run, False) for run in HOLD]
    rng = np.random.default_rng(0)
    for sfx, src in (("", "F4 held-out"), ("-gena", "Generator A")):
        def trd7(run, live):
            P, _, j, c = C.col(run, sfx, live)
            return P["trd7"][:, c, j].astype(float)
        W = np.array([trd7(r, lv) for r, lv in earlier + hold])
        ne = len(earlier)
        S = stats(W)
        B = 1000
        boot = {m: [] for m in S}
        n = W.shape[1]
        for _ in range(B):
            idx = rng.integers(0, n, n)
            Sb = stats(W[:, idx])
            for m in S:
                boot[m].append(Sb[m][:ne].mean() - Sb[m][ne:].mean())
        print(f"\n{src}: {ne} earlier picks vs {len(hold)} hold picks ({n} paths)")
        print(f"{'statistic':16s} {'earlier':>8s} {'hold':>7s} {'gap':>7s} {'SNR paths':>9s} {'SNR picks':>9s} {'overlap':>8s}")
        res = []
        for m, v in S.items():
            e, h = v[:ne], v[ne:]
            gap = e.mean() - h.mean()
            se = np.std(boot[m])
            sd = np.sqrt(((ne - 1) * e.var(ddof=1) + (len(h) - 1) * h.var(ddof=1)) / (ne + len(h) - 2))
            res.append((gap / sd, m, e.mean(), h.mean(), gap, gap / se, int(np.sum(e < h.max()))))
        for d, m, e, h, gap, snr, ov in sorted(res, reverse=True):
            scale = 1 if m == "share >= 30%" else 100
            print(f"{m:16s} {e * scale:8.2f} {h * scale:7.2f} {gap * scale:+7.2f} {snr:9.1f} {d:9.1f} {ov:5d}/{ne}")


if __name__ == "__main__":
    main()
