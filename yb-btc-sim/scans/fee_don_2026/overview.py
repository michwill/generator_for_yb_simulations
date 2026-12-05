"""Overview figure of the donation x base fee scan (results/scan.npz): the pool's donation APY x report_lean's base fee,
every other parameter live (capture 0.875, RPF 0.45, the driver 2 h / 5 h / 42 bp). Rows: the APR with the final value
discounted by TRD and net of the pressure cost (yb_apy_trd_adj at --rate), the APR net of the pressure cost
(yb_apy_par_adj), the market-marked APR over BTC (yb_market_apy) and the average gap between price_scale and the price.
Columns: the real tape, the F4 median, the mean of the worst 10% of F4 paths, and a profile along the base fee at the
live donation. The base fee is geometric (steps of 2^(1/4)) and drawn on a log scale.

usage: uv run python scans/fee_don_2026/overview.py [--rate 0.2]   -> results/overview.png and tables
       uv run python scans/fee_don_2026/overview.py --scan 2025-26   -> results/overview-2025-26.png
       uv run python scans/fee_don_2026/overview.py --scan fine      -> the fine grid (also fine-2025-26)
"""

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import Normalize, TwoSlopeNorm  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import ADJ, GEN, INK, INK2, MKT, MUTED, REAL, SURFACE, TRD_ADJ, Scan, summarize  # noqa: E402


def best(a: np.ndarray, lower_better: bool = False):
    i = np.unravel_index(np.nanargmin(a) if lower_better else np.nanargmax(a), a.shape)
    return i, a[i]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=float, default=0.20)
    ap.add_argument("--scan", default="", help="results/scan-<SCAN>.npz; default results/scan.npz")
    args = ap.parse_args()
    s = Scan(HERE / f"results/scan{'-' + args.scan if args.scan else ''}.npz")
    X, Y, L, f4, R = s.x, s.y, s.live, s.f4, s.real
    gap = s.m["avg_rel_price_diff"]
    rows = [(f"x GM(1 - TRD), net of incentives at {args.rate:.0%}", s.values(TRD_ADJ, args.rate), False),
            (f"net of incentives at {args.rate:.0%}", s.values(ADJ, args.rate), False),
            ("marked at the market price, over BTC", s.values(MKT, args.rate), False),
            ("average gap |price_scale / price - 1| (lower is better)", gap, True)]
    cell = lambda i: f"{X.fmt(X.values[i[0]])} / {Y.fmt(Y.values[i[1]])}"  # noqa: E731

    print(f"{s.span}: {X.label} x {Y.label}; live {cell(L)}")
    print(f"\nbest cells (and the live cell)")
    for name, v, low in rows:
        for lab, a in (("real", v[R]), ("F4 median", summarize(v[f4], "percentile", 50)),
                       ("F4 mean", summarize(v[f4], "mean", 0)), ("F4 p10", summarize(v[f4], "percentile", 90 if low else 10)),
                       ("F4 worst 10% mean", summarize(v[f4], "worst", 10, low))):
            i, val = best(a, low)
            print(f"  {name[:28]:28s} {lab:18s} {cell(i):>18s}: {val:7.2%}  (live {a[L]:7.2%})")
    print(f"\nalong the base fee at the live donation {X.fmt(X.values[L[0]])}: F4 median / worst-10% mean / real")
    hdr = ["TRD+pressure", "pressure", "market", "avg gap", "rebalances (F4 median)"]
    print(f"  {'base fee':>8}  " + "  ".join(f"{h:>26}" for h in hdr[:4]) + f"  {hdr[4]}")
    for j in range(len(Y.values)):
        cols = []
        for _, v, low in rows:
            x = v[f4][:, L[0], j]
            w = summarize(x[:, None, None], "worst", 10, low)[0, 0]  # the mean of the worst 10% of paths
            cols.append(f"{np.median(x):7.2%} {w:8.2%} {v[R, L[0], j]:8.2%}")
        print(f"  {Y.fmt(Y.values[j]):>8}  " + "  ".join(f"{c:>26}" for c in cols) +
              f"  {np.median(s.m['n_rebalances'][f4][:, L[0], j]):7.0f}")

    plt.rcParams.update({"font.size": 9.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 10, "axes.titleweight": "bold",
                         "axes.titlelocation": "left", "figure.facecolor": SURFACE, "axes.facecolor": SURFACE})
    height = 1.5 + 4.5 * len(rows)
    fig = plt.figure(figsize=(19, height))
    gs = fig.add_gridspec(len(rows), 4, width_ratios=[1, 1, 1, 1.15], wspace=0.42, hspace=0.62, left=0.04,
                          right=0.985, top=1 - 1.57 / height, bottom=0.63 / height)
    dx, dy = X.at[1] - X.at[0], Y.at[1] - Y.at[0]
    extent = [X.at[0] - dx / 2, X.at[-1] + dx / 2, Y.at[0] - dy / 2, Y.at[-1] + dy / 2]
    heads = []
    for k, (name, v, low) in enumerate(rows):
        letter = "ABCD"[k]
        maps = [(f"Real {s.name} tape", v[R]), (f"F4, {len(f4)} paths: median", summarize(v[f4], "percentile", 50)),
                ("F4: mean of the worst 10%", summarize(v[f4], "worst", 10, low))]
        allv = np.concatenate([m[np.isfinite(m)].ravel() for _, m in maps])
        lo, hi = np.percentile(allv, [2, 98])
        norm = TwoSlopeNorm(0, lo, hi) if lo < 0 < hi and not low else Normalize(lo, hi)
        cmap = "jet_r" if low else "jet"
        for c, (title, m) in enumerate(maps):
            sub = gs[k, c].subgridspec(1, 2, width_ratios=[1, 0.05], wspace=0.06)
            ax, cb = fig.add_subplot(sub[0, 0]), fig.add_subplot(sub[0, 1])
            im = ax.imshow(m.T, origin="lower", extent=extent, aspect="auto", cmap=cmap, norm=norm,
                           interpolation="nearest")
            i, val = best(m, low)
            for mec, mew in ((SURFACE, 3.6), (INK, 1.6)):
                ax.plot(X.at[i[0]], Y.at[i[1]], "o", ms=8, mfc="none", mec=mec, mew=mew)
            ax.plot(X.at[L[0]], Y.at[L[1]], "*", ms=12, mfc=SURFACE, mec=INK, mew=1.2)
            ax.set_title(f"{letter}{c + 1}. {title}\nbest {cell(i)}: {val:.1%}; live {m[L]:.1%}")
            ax.set_xlabel(X.label)
            ax.set_ylabel(Y.label)
            X.format_ticks(ax.xaxis)
            Y.format_ticks(ax.yaxis)
            fig.colorbar(im, cax=cb, format=matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ax = fig.add_subplot(gs[k, 3])
        x = v[f4][:, L[0], :]
        lo_, med, hi_ = np.percentile(x, [10, 50, 90], axis=0)
        worst = summarize(x[:, :, None], "worst", 10, low)[:, 0]
        ax.fill_between(Y.at, lo_, hi_, color=GEN, alpha=0.18, lw=0, label="F4: 10-90% of paths")
        ax.plot(Y.at, med, color=GEN, lw=2.2, label="F4 median")
        ax.plot(Y.at, worst, color=GEN, lw=1.4, ls="--", label="F4: mean of the worst 10%")
        ax.plot(Y.at, v[R, L[0], :], color=REAL, lw=2.2, label=f"real {s.name}")
        if not low:
            ax.axhline(0, color=INK2, lw=0.8)
        ax.axvline(Y.at[L[1]], color=INK, lw=0.8, ls=":")
        ax.text(Y.at[L[1]] + 0.05, 0.99, "live", transform=ax.get_xaxis_transform(), fontsize=8, color=INK2, va="top")
        ax.set_xlabel(f"{Y.label} (donation {X.fmt(X.values[L[0]])})")
        Y.format_ticks(ax.xaxis)
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ax.grid(True, color="#e4e3df", lw=0.6)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_title(f"{letter}4. Along the base fee at the live donation")
        ax.legend(frameon=True, facecolor=SURFACE, edgecolor="none", framealpha=0.85, fontsize=8, loc="best")
        heads.append((ax, f"{letter}. {'YB APR ' if k < 3 else ''}{name}"))
    for ax, text in heads:
        fig.text(0.01, ax.get_position().y1 + 0.55 / height, text, fontsize=11.5, fontweight="bold", color=INK)
    fig.suptitle(f"cbBTC, {s.span} ({s.days:.0f} days): donation APY x base fee, live otherwise (capture 0.875, "
                 "RPF 0.45, driver 2 h / 5 h / 42 bp). Circle: best cell; star: live", x=0.01, y=1 - 0.16 / height, ha="left", fontsize=12, fontweight="bold", color=INK)
    out = HERE / f"results/overview{'-' + args.scan if args.scan else ''}.png"
    fig.savefig(out, dpi=110)
    print("wrote", out)


if __name__ == "__main__":
    main()
