"""Every cell of every grid against the live pool on the same paths, per window: the F4 median of yb_apy_trd_adj at 20%
and the mean of its worst 10%, the paired median change and the change in the worst-10% mean with bootstrap 90%
intervals over the paths, the change against the grid's ungated column (hold 0 / volatility gate off) where it has
one, the share of paths that depeg (a 7-day gap above 15%), the gate's closed share and shocks a year, and the real
tape: its value, its change against live, and where that change falls among the F4 paths' changes (percentile).

The live pool is the grid's own live cell where it has one (fee, ema, regime, the finer grids), else reserve 0 on
the `hold` grid of the same window (identical in every grid that contains it). --f4 nochop reads the runs on the same
seeds with the post-shock chop off (results/scan<...>-nochop.npz).
At the end, per window: the cells whose median and worst-10% changes are both above zero with 90% confidence, and the
cells on the front of median change against worst-10% change over every grid, with their real-tape changes.

usage: uv run python scans/chop_2026/paired.py [--grids hold,quiet,...] [--windows 2026,2025-26] [--boot 400]
                                               [--f4 chop|nochop]
"""

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import TRD_ADJ, Scan  # noqa: E402
from gridscan import END_SUFFIX, LIVE_VALUES, REGIME_OFF  # noqa: E402

GRIDS = "hold,quiet,follow,k,rate,regime,holds,quiets,regimes,static,fee,ema"


def worst10(a):  # mean of the worst 10% over axis 0
    s = np.sort(a, axis=0)
    return s[:max(1, int(round(len(a) * 0.10)))].mean(axis=0)


def name(grid, window, f4="chop"):
    return ("scan" + ("" if grid == "hold" else f"-{grid}") + ("" if window == "2026" else f"-{window}") + END_SUFFIX
            + ("" if f4 == "chop" else f"-{f4}") + ".npz")


def own_live(s):
    """The grid's live cell (i, j) if both axes contain the live value exactly, else None."""
    out = []
    for ax in (s.x, s.y):
        lv = LIVE_VALUES.get(ax.key)
        hit = np.where(np.isclose(np.asarray(ax.values, dtype=float), lv, rtol=1e-6, atol=0))[0] if lv is not None else []
        if not len(hit):
            return None
        out.append(int(hit[0]))
    return tuple(out)


def paired(v, ref, rng, boot):
    """v [paths, x, y], ref [paths] or [paths, x] (one reference per row): median of v - ref and change in the
    worst-10% mean, with 90% bootstrap intervals."""
    ref = ref.reshape(ref.shape + (1,) * (v.ndim - ref.ndim))
    d = v - ref
    idx = rng.integers(0, len(v), size=(boot, len(v)))
    bm = np.array([np.median(d[b], axis=0) for b in idx])
    bw = np.array([worst10(v[b]) - worst10(ref[b]) for b in idx])
    return (np.median(d, axis=0), *np.percentile(bm, [5, 95], axis=0),
            worst10(v) - worst10(ref), *np.percentile(bw, [5, 95], axis=0))


def ungated_col(s):
    """The column of the ungated reserve: hold 0 on the shock grids, the volatility gate off on `regime`."""
    yv = np.asarray(s.y.values, dtype=float)
    if "regime_hot" in s.y.key:
        return int(np.argmin(np.abs(yv - REGIME_OFF)))
    if "shock_hold" in s.y.key and 0 in yv:
        return int(np.where(yv == 0)[0][0])
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grids", default=GRIDS)
    ap.add_argument("--windows", default="2026,2025-26")
    ap.add_argument("--boot", type=int, default=400)
    ap.add_argument("--f4", default="chop")
    args = ap.parse_args()
    for w in args.windows.split(","):
        hp = HERE / "results" / name("hold", w, args.f4)
        hold = Scan(hp) if hp.exists() else None  # only needed for grids without their own live cell
        cells = []  # (grid, label, median change, its 5% bound, tail change, its 5% bound, real change, F4 pct)
        for g in args.grids.split(","):
            path = HERE / "results" / name(g, w, args.f4)
            if not path.exists():
                print(f"\n{path.name}: missing")
                continue
            s = Scan(path)
            lc = own_live(s)
            if lc is not None:
                live_scan, li = s, lc
            else:
                assert hold is not None and np.array_equal(s.ids, hold.ids), "paths differ from the hold grid's"
                live_scan, li = hold, (0, 0)  # reserve 0: the live pool
            live_all = live_scan.values(TRD_ADJ, 0.2)[:, li[0], li[1]]
            days = s.days
            v = s.values(TRD_ADJ, 0.2)
            f4, real = s.f4, s.real
            X, Y = s.x, s.y
            rng = np.random.default_rng(7)
            live = live_all[f4]
            print(f"\n=== {path.name} ({s.span}), {len(f4)} F4 paths: rows {X.label}; columns {Y.label}")
            print(f"live: F4 median {np.median(live):.2%}, worst-10% mean {worst10(live):.2%}, "
                  f"depeg {np.mean(live_scan.m['max_7d_rel_price_diff'][f4, li[0], li[1]] > 0.15):.0%}, real {live_all[real]:.2%}")
            vs_live = paired(v[f4], live, rng, args.boot)
            d_real = v[real] - live_all[real]
            d_f4 = v[f4] - live[:, None, None]
            pct = np.mean(d_f4 < d_real[None], axis=0) * 100  # where the real change falls among the F4 changes
            tables = [("F4 median", np.median(v[f4], axis=0), "{:8.2%}"), ("worst-10% mean", worst10(v[f4]), "{:8.2%}"),
                      ("median change vs live, pp", vs_live[0] * 100, "{:+8.2f}"),
                      ("worst-10% change vs live, pp", vs_live[3] * 100, "{:+8.2f}"),
                      ("paths that depeg", np.mean(s.m["max_7d_rel_price_diff"][f4] > 0.15, axis=0), "{:8.0%}"),
                      ("real tape", v[real], "{:8.2%}"), ("real change vs live, pp", d_real * 100, "{:+8.2f}"),
                      ("real change: percentile among F4 changes", pct, "{:8.0f}")]
            if np.isfinite(s.m["pool_regime_closed_share"]).any() and np.nanmax(s.m["pool_regime_closed_share"]) >= 0:
                tables.insert(5, ("gate closed, median share", np.median(s.m["pool_regime_closed_share"][f4], axis=0), "{:8.0%}"))
            if "pool_shock_count" in s.m and np.nanmax(s.m["pool_shock_count"]) >= 0:
                tables.insert(5, ("shocks a year, median", np.median(s.m["pool_shock_count"][f4], axis=0) * 365 / days, "{:8.0f}"))
            ug = ungated_col(s)
            if ug is not None:
                u = paired(v[f4], v[f4][:, :, ug], rng, args.boot)
                tables[4:4] = [("median change vs ungated (same row), pp", u[0] * 100, "{:+8.2f}"),
                               ("worst-10% change vs ungated, pp", u[3] * 100, "{:+8.2f}")]
            for lab, a, f in tables:
                print(f"  {lab}")
                print("  " + " " * 9 + "".join(f"{Y.fmt(y):>8}" for y in Y.values))
                for i, x in enumerate(X.values):
                    print(f"  {X.fmt(x):>8} " + "".join(f.format(a[i, j]) for j in range(len(Y.values))))
            for i, x in enumerate(X.values):
                for j, y in enumerate(Y.values):
                    cells.append((g, f"{X.fmt(x)} / {Y.fmt(y)}", vs_live[0][i, j], vs_live[1][i, j], vs_live[3][i, j],
                                  vs_live[4][i, j], d_real[i, j], pct[i, j]))
        print(f"\n##### {w}: cells better than live on both the median and the worst 10% (90% intervals above zero)")
        good = [c for c in cells if c[3] > 0 and c[5] > 0]
        for c in sorted(good, key=lambda c: -c[2])[:40]:
            print(f"  {c[0]:7s} {c[1]:28s} median {c[2] * 100:+.2f} pp, worst 10% {c[4] * 100:+.2f} pp; "
                  f"real {c[6] * 100:+.2f} pp (F4 percentile {c[7]:.0f})")
        if not good:
            print("  none")
        print(f"\n##### {w}: the front of median change against worst-10% change, every grid")
        pts = [c for c in cells if np.isfinite(c[2]) and np.isfinite(c[4])]
        front = [c for c in pts if not any(o[2] >= c[2] and o[4] >= c[4] and (o[2] > c[2] or o[4] > c[4]) for o in pts)]
        for c in sorted(front, key=lambda c: -c[2]):
            print(f"  {c[0]:7s} {c[1]:28s} median {c[2] * 100:+.2f} pp [{c[3] * 100:+.2f}, .], worst 10% {c[4] * 100:+.2f} pp "
                  f"[{c[5] * 100:+.2f}, .]; real {c[6] * 100:+.2f} pp (F4 percentile {c[7]:.0f})")


if __name__ == "__main__":
    main()
