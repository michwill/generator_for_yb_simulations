"""Overview figure of a reserve scan (results/scan<suffix>.npz): the reserve against the driver (trend gate or fast EMA
half-life) or against the gap from which it may be spent, over 2026, every other parameter live. Rows: the APR with the
final value discounted by TRD and net of the pressure cost (yb_apy_trd_adj at --rate), the fundamental APR
(yb_apy_par, which the reserve spent lowers), the average gap between price_scale and the price, and the lowest level
the reserve reaches (as a share of LP value). Columns: the real tape, the F4 median, the mean of the worst 10% of F4
paths, and a profile along the reserve at one value of the other axis (live trend gate / fast half-life; 4% gap).

usage: uv run python scans/reserve_2026/overview.py [--scan fast|gap] [--rate 0.2]   -> results/overview<-scan>.png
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
from explorer import GEN, INK, INK2, MUTED, REAL, SURFACE, TRD_ADJ, Scan, summarize  # noqa: E402

PROFILE_AT = {"policy_params.6": 0.0042, "policy_params.4": 7200, "pool.reserve_gap": 0.04,
              "policy_params.4=5": 86400, "policy_params.4x5": 8.0}


def best(a: np.ndarray, lower_better: bool = False):
    i = np.unravel_index(np.nanargmin(a) if lower_better else np.nanargmax(a), a.shape)
    return i, a[i]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=float, default=0.20)
    ap.add_argument("--scan", default="", help="results/scan-<SCAN>.npz (fast, gap); default results/scan.npz (gate)")
    args = ap.parse_args()
    s = Scan(HERE / f"results/scan{'-' + args.scan if args.scan else ''}.npz")
    X, Y, L, f4, R = s.x, s.y, s.live, s.f4, s.real
    jp = int(np.argmin(np.abs(Y.values - PROFILE_AT[Y.key])))  # the profile's value of the other axis
    rows = [(f"YB APR x GM(1 - TRD), net of incentives at {args.rate:.0%}", s.values(TRD_ADJ, args.rate), False),
            ("YB APR at fundamental value (yb_apy_par), the reserve spent included", s.m["yb_apy_par"], False),
            ("average gap |price_scale / price - 1| (lower is better)", s.m["avg_rel_price_diff"], True),
            ("lowest reserve level, share of LP value", s.m["pool_reserve_min"], False)]
    cell = lambda i: f"{X.fmt(X.values[i[0]])} / {Y.fmt(Y.values[i[1]])}"  # noqa: E731

    print(f"{s.span}: {X.label} x {Y.label}; live {cell(L)}; profile at {Y.fmt(Y.values[jp])}")
    print("\nbest cells (and the live cell)")
    for name, v, low in rows[:3]:
        for lab, a in (("real", v[R]), ("F4 median", summarize(v[f4], "percentile", 50)),
                       ("F4 mean", summarize(v[f4], "mean", 0)), ("F4 p10", summarize(v[f4], "percentile", 90 if low else 10)),
                       ("F4 worst 10% mean", summarize(v[f4], "worst", 10, low))):
            i, val = best(a, low)
            print(f"  {name[:30]:30s} {lab:18s} {cell(i):>16s}: {val:7.2%}  (live {a[L]:7.2%})")
    print(f"\nalong the reserve at {Y.fmt(Y.values[jp])}: F4 median / worst-10% mean / real")
    print(f"  {'reserve':>8}  " + "  ".join(f"{h:>26}" for h in ("TRD+pressure", "par", "avg gap", "lowest reserve"))
          + "  rebalances (F4 median)")
    for a in range(len(X.values)):
        cols = []
        for _, v, low in rows:
            x = v[f4][:, a, jp]
            w = np.sort(x)[::-1][:10].mean() if low else np.sort(x)[:10].mean()
            cols.append(f"{np.median(x):7.2%} {w:8.2%} {v[R, a, jp]:8.2%}")
        print(f"  {X.fmt(X.values[a]):>8}  " + "  ".join(f"{c:>26}" for c in cols)
              + f"  {np.median(s.m['n_rebalances'][f4][:, a, jp]):7.0f}")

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
        maps = [(f"Real {s.name} tape", v[R]), ("F4, 100 paths: median", summarize(v[f4], "percentile", 50)),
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
            if k < 3:
                i, val = best(m, low)
                for mec, mew in ((SURFACE, 3.6), (INK, 1.6)):
                    ax.plot(X.at[i[0]], Y.at[i[1]], "o", ms=8, mfc="none", mec=mec, mew=mew)
                ax.set_title(f"{letter}{c + 1}. {title}\nbest {cell(i)}: {val:.1%}; live {m[L]:.1%}")
            else:
                ax.set_title(f"{letter}{c + 1}. {title}\nlive {m[L]:.2%}")
            ax.plot(X.at[L[0]], Y.at[L[1]], "*", ms=12, mfc=SURFACE, mec=INK, mew=1.2)
            ax.axhline(Y.at[jp], color=SURFACE, lw=0.8, ls=":")
            ax.set_xlabel(X.label)
            ax.set_ylabel(Y.label)
            X.format_ticks(ax.xaxis)
            Y.format_ticks(ax.yaxis)
            fig.colorbar(im, cax=cb, format=matplotlib.ticker.PercentFormatter(1.0, decimals=1 if k == 3 else 0))
        ax = fig.add_subplot(gs[k, 3])
        x = v[f4][:, :, jp]
        lo_, med, hi_ = np.percentile(x, [10, 50, 90], axis=0)
        worst = (np.sort(x, axis=0)[::-1] if low else np.sort(x, axis=0))[:10].mean(axis=0)
        ax.fill_between(X.at, lo_, hi_, color=GEN, alpha=0.18, lw=0, label="F4: 10-90% of paths")
        ax.plot(X.at, med, color=GEN, lw=2.2, label="F4 median")
        ax.plot(X.at, worst, color=GEN, lw=1.4, ls="--", label="F4: mean of the worst 10%")
        ax.plot(X.at, v[R, :, jp], color=REAL, lw=2.2, label=f"real {s.name}")
        if k == 3:
            ax.plot(X.at, X.values, color=INK2, lw=0.8, ls=":", label="the initial reserve")
        elif not low:
            ax.axhline(0, color=INK2, lw=0.8)
        ax.set_xlabel(f"{X.label} ({Y.fmt(Y.values[jp])})")
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=1 if k == 3 else 0))
        ax.grid(True, color="#e4e3df", lw=0.6)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_title(f"{letter}4. Along the reserve at {Y.fmt(Y.values[jp])}")
        ax.legend(frameon=True, facecolor=SURFACE, edgecolor="none", framealpha=0.85, fontsize=8, loc="best")
        heads.append((ax, f"{letter}. {name}"))
    for ax, text in heads:
        fig.text(0.01, ax.get_position().y1 + 0.55 / height, text, fontsize=11.5, fontweight="bold", color=INK)
    fig.suptitle(f"cbBTC, {s.span} ({s.days:.0f} days): an initial reserve (refilled by dynamic RPF) x "
                 f"{Y.label.split(',')[0]}, live otherwise. Circle: best cell; star: live (no reserve); dotted: the "
                 "profile", x=0.01, y=1 - 0.16 / height, ha="left", fontsize=12, fontweight="bold", color=INK)
    out = HERE / f"results/overview{'-' + args.scan if args.scan else ''}.png"
    fig.savefig(out, dpi=110)
    print("wrote", out)


if __name__ == "__main__":
    main()
