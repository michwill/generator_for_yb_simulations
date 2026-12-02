"""Yield against price tracking over the donation x RPF grid: for each cell, the F4 median yb_apy_par against the share
of F4 paths whose worst 7-day gap stays within a threshold; the frontier is the best median yield reachable at each
required share. The live cell and the real 2026 tape are marked.

usage: uv run python scans/don_rpf_2026/frontier.py [--metric yb_apy_par] [--stat median]  -> results/frontier.png
"""

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import INK, INK2, MUTED, REAL, STATS, SURFACE, Scan  # noqa: E402

THRESHOLDS = [(0.15, "#257de0"), (0.20, "#f47230"), (0.30, "#00b894")]  # fixed categorical order


def frontier(share, value, levels):
    return np.array([np.nanmax(np.where(share >= lv, value, np.nan)) if (share >= lv).any() else np.nan
                     for lv in levels])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--metric", default="yb_apy_par")
    ap.add_argument("--stat", default="median", choices=list(STATS))
    args = ap.parse_args()
    s = Scan(HERE / "results/scan.npz")
    v = STATS[args.stat](s.m[args.metric][s.f4])
    gap = s.m["max_7d_rel_price_diff"]
    levels = np.linspace(0, 1, 101)
    plt.rcParams.update({"font.size": 9.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 10.5, "axes.titleweight": "bold",
                         "axes.titlelocation": "left", "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
                         "axes.grid": True, "grid.color": "#e4e3df", "grid.linewidth": 0.6, "axes.spines.top": False,
                         "axes.spines.right": False})
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(17, 5.2), gridspec_kw={"width_ratios": [1.15, 1, 0.8]})
    share15 = (gap[s.f4] <= 0.15).mean(axis=0)
    a.scatter(share15.ravel(), v.ravel(), s=7, color=MUTED, alpha=0.6, lw=0, label="grid cells (gap ≤ 15%)")
    print(f"frontier of the F4 {args.stat} {args.metric} at each required share of paths within the gap threshold")
    for thr, col in THRESHOLDS:
        sh = (gap[s.f4] <= thr).mean(axis=0)
        f = frontier(sh, v, levels)
        a.plot(levels, f, color=col, lw=2.2, label=f"frontier, gap ≤ {thr:.0%}")
        print(f"  gap <= {thr:.0%}: " + ", ".join(f"{lv:.0%} -> {f[int(lv * 100)]:.2%}" for lv in (0.25, 0.5, 0.75, 0.9)))
    L = s.live
    a.scatter([share15[L]], [v[L]], s=110, marker="*", color=INK, zorder=5,
              label=f"live cell: {v[L]:.2%}, {share15[L]:.0%} of paths within 15%")
    a.axvline(0.9, color=INK2, lw=0.8, ls=":")
    a.set_xlabel("share of F4 paths with worst 7-day gap within the threshold")
    a.set_ylabel(f"F4 {args.stat} {args.metric}")
    a.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    a.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    a.set_title("A. Yield vs price tracking over the grid (100 F4 variants of 2026)")
    a.legend(frameon=False, fontsize=8.5, loc="upper right")
    # B: profile along RPF at the live donation, F4 band and real
    j = np.arange(len(s.rpf))
    allv = s.m[args.metric][s.f4][:, L[0], :]
    lo, med, hi = np.nanpercentile(allv, [10, 50, 90], axis=0)
    b.fill_between(s.rpf, lo, hi, color="#f47230", alpha=0.18, lw=0, label="F4: 10-90% of paths")
    b.plot(s.rpf, med, color="#f47230", lw=2.2, label="F4 median")
    rv = s.m[args.metric][s.real, L[0], :]
    rgap = gap[s.real, L[0], :]
    b.plot(s.rpf, rv, color=REAL, lw=2.2, label="real 2026")
    b.scatter(s.rpf[rgap > 0.15], rv[rgap > 0.15], s=22, facecolor=SURFACE, edgecolor=REAL, zorder=4,
              label="real 2026, gap > 15%")
    b.axvline(s.rpf[L[1]], color=INK, lw=0.8, ls=":")
    b.set_xlabel("RPF (donation APY at the live 0.55%)")
    b.set_ylabel(args.metric)
    b.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    b.set_title("B. Along RPF at the live donation")
    b.legend(frameon=False, fontsize=8.5, loc="upper left")
    del j
    for thr, col in THRESHOLDS:
        c.plot(s.rpf, (gap[s.f4][:, L[0], :] <= thr).mean(axis=0), color=col, lw=2.2, label=f"F4 paths with gap ≤ {thr:.0%}")
    c.axvline(s.rpf[L[1]], color=INK, lw=0.8, ls=":")
    c.set_ylim(0, 1)
    c.set_xlabel("RPF (donation APY at the live 0.55%)")
    c.set_ylabel("share of F4 paths")
    c.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    c.set_title("C. Price tracking along RPF")
    c.legend(frameon=False, fontsize=8.5, loc="upper right")
    fig.suptitle("cbBTC, 2026-01-01 .. 2026-11-30: what yield each level of price tracking allows", x=0.01, ha="left",
                 fontsize=12, fontweight="bold", color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(HERE / "results/frontier.png", dpi=130)
    print("wrote", HERE / "results/frontier.png")


if __name__ == "__main__":
    main()
