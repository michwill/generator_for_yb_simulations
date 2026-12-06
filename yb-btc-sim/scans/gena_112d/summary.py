"""Every cell of every grid against the live pool on the same paths, over the 22 rolling 112-day windows: Generator A's
paths pooled (median change and worst-10% change, with 90% intervals from resampling whole starts, since a start's
seeds share its history), how many starts' own Generator A median improves, and the real tapes: the mean change over
the 22 windows, how many improve, and where each window's real change falls among the same start's Generator A changes
(mean percentile, 50 if consistent; share inside the 10-90% band, 80% if consistent).

Metrics: yb_apy_trd_adj at a 20% pressure rate (the default), and with --metric: end (that, with the TRD open at the
window's end charged once: + ln(1 - TRD_end) / years), apy (yb_apy, no TRD or pressure), market (equity at the market
price against holding BTC, annualised).

usage: uv run python scans/gena_112d/summary.py [--grids refill,refillh,fee2,ema2] [--metric trd_adj|end|apy|market]
                                                [--boot 400]
"""

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "lib"))
from common import DEFAULT_GRIDS  # noqa: E402
from explorer import MKT, TRD_ADJ, Scan  # noqa: E402
from gridscan import LIVE_VALUES  # noqa: E402


def worst10(a):  # mean of the worst 10% over axis 0
    s = np.sort(a, axis=0)
    return s[:max(1, int(round(len(a) * 0.10)))].mean(axis=0)


def values(s: Scan, metric: str) -> np.ndarray:
    if metric == "trd_adj":
        return s.values(TRD_ADJ, 0.2)
    if metric == "end":
        trd_end = np.clip(s.m["yb_trd_final"], 0, 0.99)
        return np.expm1(np.log1p(s.values(TRD_ADJ, 0.2)) + np.log1p(-trd_end) * 365 / s.days)
    if metric == "apy":
        return s.m["yb_apy"]
    if metric == "market":
        return s.values(MKT, 0.2)
    raise SystemExit(f"--metric {metric}: trd_adj, end, apy or market")


def live_cell(s: Scan) -> tuple[int, int]:
    out = []
    for ax in (s.x, s.y):
        hit = np.where(np.isclose(np.asarray(ax.values, dtype=float), LIVE_VALUES[ax.key], rtol=1e-6, atol=0))[0]
        assert len(hit), f"{ax.key}: no live value"
        out.append(int(hit[0]))
    return tuple(out)


def table(lab, a, X, Y, f):
    print(f"  {lab}")
    print("  " + " " * 9 + "".join(f"{Y.fmt(y):>8}" for y in Y.values))
    for i, x in enumerate(X.values):
        print(f"  {X.fmt(x):>8} " + "".join(f.format(a[i, j]) for j in range(len(Y.values))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grids", default=",".join(DEFAULT_GRIDS))
    ap.add_argument("--metric", default="trd_adj")
    ap.add_argument("--boot", type=int, default=400)
    args = ap.parse_args()
    cells = []
    for g in args.grids.split(","):
        path = HERE / "results" / f"scan-{g}.npz"
        if not path.exists():
            print(f"\n{path.name}: missing")
            continue
        s, z = Scan(path), np.load(path)
        k, seed = z["start_index"], z["seed"]
        starts = np.unique(k)
        v = values(s, args.metric)
        li = live_cell(s)
        live = v[:, li[0], li[1]]
        d = v - live[:, None, None]
        gen, real = seed >= 0, seed < 0
        assert np.array_equal(np.sort(k[real]), starts), "a start without its real tape"
        rk = {kk: int(np.where(real & (k == kk))[0][0]) for kk in starts}
        per = {kk: np.where(gen & (k == kk))[0] for kk in starts}
        # pooled Generator A, with 90% intervals over resampled starts
        rng = np.random.default_rng(7)
        bm, bw = [], []
        for _ in range(args.boot):
            idx = np.concatenate([per[kk] for kk in rng.choice(starts, len(starts))])
            bm.append(np.median(d[idx], axis=0))
            bw.append(worst10(v[idx]) - worst10(live[idx][:, None, None]))
        med, wst = np.median(d[gen], axis=0), worst10(v[gen]) - worst10(live[gen][:, None, None])
        med_lo, wst_lo = np.percentile(bm, 5, axis=0), np.percentile(bw, 5, axis=0)
        start_med = np.array([np.median(d[per[kk]], axis=0) for kk in starts])
        dr = np.array([d[rk[kk]] for kk in starts])  # [start, x, y]
        pct = np.array([np.mean(d[per[kk]] < dr[n][None], axis=0) * 100 for n, kk in enumerate(starts)])
        X, Y = s.x, s.y
        print(f"\n=== {g} ({args.metric}): {gen.sum()} Generator A paths over {len(starts)} starts, 112 days each; "
              f"rows {X.label}; columns {Y.label}")
        print(f"live: Generator A median {np.median(live[gen]):.2%}, worst-10% mean {worst10(live[gen]):.2%}; real "
              f"windows mean {np.mean(live[real]):.2%} (min {np.min(live[real]):.2%}, max {np.max(live[real]):.2%})")
        for lab, a, f in [("Generator A median change vs live, pp", med * 100, "{:+8.2f}"),
                          ("  its 5% bound (resampling starts), pp", med_lo * 100, "{:+8.2f}"),
                          ("Generator A worst-10% change vs live, pp", wst * 100, "{:+8.2f}"),
                          ("  its 5% bound, pp", wst_lo * 100, "{:+8.2f}"),
                          ("starts whose Generator A median improves (of 22)", (start_med > 0).sum(axis=0), "{:8d}"),
                          ("real: mean change over the windows, pp", dr.mean(axis=0) * 100, "{:+8.2f}"),
                          ("real: windows that improve (of 22)", (dr > 0).sum(axis=0), "{:8d}"),
                          ("real change: mean percentile among its start's Generator A changes", pct.mean(axis=0), "{:8.0f}"),
                          ("real change inside its start's Generator A 10-90% band, share", ((pct >= 10) & (pct <= 90)).mean(axis=0), "{:8.0%}")]:
            table(lab, a, X, Y, f)
        mask = np.ones(med.shape, bool)
        mask[li] = False
        if s.x.key.startswith("pool.reserve"):
            mask[0] = False  # reserve 0: live
        ok = mask & np.isfinite(med) & np.isfinite(dr.mean(axis=0))
        c = np.corrcoef(med[ok], dr.mean(axis=0)[ok])[0, 1] if ok.sum() > 2 else np.nan
        cs = np.nanmean([np.corrcoef(start_med[n][ok], dr[n][ok])[0, 1] for n in range(len(starts))])
        print(f"  over the cells: correlation of the real mean change with the Generator A median {c:+.2f}; per start, "
              f"of the real change with that start's Generator A median, averaged {cs:+.2f}")
        for i, x in enumerate(X.values):
            for j, y in enumerate(Y.values):
                if mask[i, j]:
                    cells.append((g, f"{X.fmt(x)} / {Y.fmt(y)}", med[i, j], med_lo[i, j], wst[i, j], wst_lo[i, j],
                                  dr[:, i, j].mean(), int((dr[:, i, j] > 0).sum())))
    print(f"\n##### cells better than live on both the median and the worst 10% (5% bounds above zero), {args.metric}")
    good = [c for c in cells if c[3] > 0 and c[5] > 0]
    for c in sorted(good, key=lambda c: -c[2])[:40]:
        print(f"  {c[0]:7s} {c[1]:24s} median {c[2] * 100:+.2f} pp, worst 10% {c[4] * 100:+.2f} pp; real mean "
              f"{c[6] * 100:+.2f} pp, {c[7]}/22 windows better")
    if not good:
        print("  none")
    print(f"\n##### the front of median change against worst-10% change, every grid, {args.metric}")
    pts = [c for c in cells if np.isfinite(c[2]) and np.isfinite(c[4])]
    front = [c for c in pts if not any(o[2] >= c[2] and o[4] >= c[4] and (o[2] > c[2] or o[4] > c[4]) for o in pts)]
    for c in sorted(front, key=lambda c: -c[2]):
        print(f"  {c[0]:7s} {c[1]:24s} median {c[2] * 100:+.2f} pp [{c[3] * 100:+.2f}, .], worst 10% {c[4] * 100:+.2f} pp "
              f"[{c[5] * 100:+.2f}, .]; real mean {c[6] * 100:+.2f} pp, {c[7]}/22 windows better")


if __name__ == "__main__":
    main()
