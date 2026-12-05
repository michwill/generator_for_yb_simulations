"""Each regime-gate cell against two references on the same paths: the live pool (no reserve) and the 1% reserve with
no gate (scans/reserve_2026). Per window and grid: the F4 median of yb_apy_trd_adj at 20% and the mean of its worst
10%, the paired median change and the change in the worst-10% mean with bootstrap 90% intervals over the paths, the
average gap, the share of paths that depeg (a 7-day gap above 15%), the time the gate is closed, and the real tape.

The live pool is reserve 0 on the `hot` grid of the same window (every other grid has a 1% reserve); the ungated 1%
reserve is regime_hot = off on each grid (on `rate`, rate_lean's own ungated cell at each speed cap, and live is
report_lean's).

usage: uv run python scans/regime_2026/paired.py [--grids hot,trend,hl,rate] [--windows 2026,2025-26] [--boot 400]
"""

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import TRD_ADJ, Scan  # noqa: E402
from gridscan import REGIME_OFF  # noqa: E402


def worst10(a):  # mean of the worst 10% over axis 0
    s = np.sort(a, axis=0)
    return s[:max(1, int(round(len(a) * 0.10)))].mean(axis=0)


def name(grid, window):
    return "scan" + ("" if grid == "hot" else f"-{grid}") + ("" if window == "2026" else f"-{window}") + ".npz"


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grids", default="hot,trend,hl,rate")
    ap.add_argument("--windows", default="2026,2025-26")
    ap.add_argument("--boot", type=int, default=400)
    args = ap.parse_args()
    for w in args.windows.split(","):
        live_scan = Scan(HERE / "results" / name("hot", w))
        live_all = live_scan.values(TRD_ADJ, 0.2)[:, 0, 0]  # reserve 0: the live pool, every path
        for g in args.grids.split(","):
            path = HERE / "results" / name(g, w)
            if not path.exists():
                print(f"\n{path.name}: missing")
                continue
            s = Scan(path)
            v = s.values(TRD_ADJ, 0.2)
            f4, real = s.f4, s.real
            X, Y = s.x, s.y
            off = int(np.argmin(np.abs(Y.values - REGIME_OFF))) if Y.values.max() >= REGIME_OFF else None
            rng = np.random.default_rng(7)
            live = live_all[f4]
            print(f"\n=== {path.name} ({s.span}), {len(v[f4])} F4 paths: rows {X.label}; columns {Y.label}")
            print(f"live (no reserve): F4 median {np.median(live):.2%}, worst-10% mean {worst10(live):.2%}, real {live_all[real]:.2%}")
            med, wst = np.median(v[f4], axis=0), worst10(v[f4])
            gap = np.median(s.m["avg_rel_price_diff"][f4], axis=0)
            dep = np.mean(s.m["max_7d_rel_price_diff"][f4] > 0.15, axis=0)
            closed = np.median(s.m["pool_regime_closed_share"][f4], axis=0)
            par = np.median(s.m["yb_apy_par"][f4], axis=0)
            vs_live = paired(v[f4], live, rng, args.boot)
            tables = [("F4 median", med, "{:8.2%}"), ("worst-10% mean", wst, "{:8.2%}"),
                      ("median change vs live, pp", vs_live[0] * 100, "{:+8.2f}"),
                      ("worst-10% change vs live, pp", vs_live[3] * 100, "{:+8.2f}"),
                      ("yb_apy_par median", par, "{:8.2%}"), ("median avg gap", gap, "{:8.2%}"),
                      ("paths that depeg", dep, "{:8.0%}"), ("gate closed, median share", closed, "{:8.0%}"),
                      ("real tape", v[real], "{:8.2%}")]
            if off is not None:
                ug = paired(v[f4], v[f4][:, :, off], rng, args.boot) if v.ndim == 3 else None
                tables[4:4] = [("median change vs ungated (same row), pp", ug[0] * 100, "{:+8.2f}"),
                               ("worst-10% change vs ungated, pp", ug[3] * 100, "{:+8.2f}")]
            for lab, a, f in tables:
                print(f"  {lab}")
                print("  " + " " * 9 + "".join(f"{Y.fmt(y):>8}" for y in Y.values))
                for i, x in enumerate(X.values):
                    print(f"  {X.fmt(x):>8} " + "".join(f.format(a[i, j]) for j in range(len(Y.values))))
            # the cells that beat live on both counts, clear of the bootstrap noise
            m_lo, w_lo = vs_live[1], vs_live[4]
            ii, jj = np.where((m_lo > 0) & (w_lo > 0))
            print("  cells better than live on both the median and the worst 10% (90% intervals above zero): " +
                  (", ".join(f"{X.fmt(X.values[i])} / {Y.fmt(Y.values[j])} ({vs_live[0][i, j] * 100:+.2f} / "
                             f"{vs_live[3][i, j] * 100:+.2f})" for i, j in zip(ii, jj)) or "none"))


if __name__ == "__main__":
    main()
