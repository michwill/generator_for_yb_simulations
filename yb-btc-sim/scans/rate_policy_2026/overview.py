"""Overview figure of a rate_lean scan (results/scan<suffix>.npz): rows the APR with TRD and pressure costs at
--rate (yb_apy_trd_adj), the fundamental APR (yb_apy_par), the average gap between price_scale and the price, and the
lowest reserve level; columns the real tape, the F4 median, the mean of the worst 10% of F4 paths, and a profile along
the speed cap at two values of the other axis, with the live policy (report_lean, no reserve) as reference lines.

usage: uv run python scans/rate_policy_2026/overview.py [--scan static|smooth] [--rate 0.2]   -> results/overview<-scan>.png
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
from gridscan import RATE_KEY  # noqa: E402

OTHER_AT = {"pool.reserve": 0.01, "pool.reserve/static": 0.01, "rate_lean.smooth_half_life_s": 3600}
LIVE_SCAN = HERE.parent / "don_rpf_2026/results/scan-wide.npz"  # the live policy's cell: 0.55% donation, RPF 0.45


def best(a, low=False):
    i = np.unravel_index(np.nanargmin(a) if low else np.nanargmax(a), a.shape)
    return i, a[i]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=float, default=0.20)
    ap.add_argument("--scan", default="")
    args = ap.parse_args()
    s = Scan(HERE / f"results/scan{'-' + args.scan if args.scan else ''}.npz")
    X, Y, f4, R = s.x, s.y, s.f4, s.real
    along_y = Y.key == RATE_KEY  # the profile runs along the speed cap
    A, B = (X, Y) if along_y else (Y, X)  # A: the other axis, B: the speed cap
    a_idx = [0, int(np.argmin(np.abs(A.values - OTHER_AT[A.key])))]
    live = Scan(LIVE_SCAN)
    lc = live.live
    rows = [(f"YB APR x GM(1 - TRD), net of incentives at {args.rate:.0%}", lambda q: q.values(TRD_ADJ, args.rate), False),
            ("YB APR at fundamental value (yb_apy_par)", lambda q: q.m["yb_apy_par"], False),
            ("average gap |price_scale / price - 1| (lower is better)", lambda q: q.m["avg_rel_price_diff"], True),
            ("lowest reserve level, share of LP value", lambda q: q.m["pool_reserve_min"], False)]
    cell = lambda i: f"{X.fmt(X.values[i[0]])} / {Y.fmt(Y.values[i[1]])}"  # noqa: E731
    sl = lambda v, j, k: v[:, j, k] if along_y else v[:, k, j]  # noqa: E731  (other axis j, speed cap k)

    print(f"{s.span}: {X.label} x {Y.label}")
    for name, fn, low in rows[:3]:
        v, lv = fn(s), fn(live)[live.f4][:, lc[0], lc[1]]
        lw = (np.sort(lv)[::-1] if low else np.sort(lv))[:10].mean()
        print(f"  {name[:40]}: live report_lean F4 median {np.median(lv):.2%}, worst 10% {lw:.2%}")
        for lab, a in (("real", v[R]), ("F4 median", summarize(v[f4], "percentile", 50)),
                       ("F4 mean", summarize(v[f4], "mean", 0)), ("F4 p10", summarize(v[f4], "percentile", 90 if low else 10)),
                       ("F4 worst 10% mean", summarize(v[f4], "worst", 10, low))):
            i, val = best(a, low)
            print(f"    best {lab:18s} {cell(i):>22s}: {val:7.2%}")
    lt, lp, lg, lg7 = (q[:, lc[0], lc[1]] for q in (live.values(TRD_ADJ, args.rate), live.m["yb_apy_par"],
                                                     live.m["avg_rel_price_diff"], live.m["max_7d_rel_price_diff"]))
    lf = live.f4
    live_line = (f"  {'live':>9}  {np.median(lt[lf]):6.2%} {np.sort(lt[lf])[:10].mean():7.2%} {lt[live.real]:6.2%} | "
                 f"{np.median(lp[lf]):6.2%} | {np.median(lg[lf]):5.2%} | {(lg7[lf] > 0.15).mean():4.0%} | "
                 f"{np.median(live.m['n_rebalances'][lf][:, lc[0], lc[1]]):6.0f}   (report_lean, no reserve)")
    for j in a_idx:
        print(f"\nalong the speed cap at {A.fmt(A.values[j])}: TRD+pressure F4 median / worst-10% / real | par median | "
              "median gap | F4 paths that depeg | rebalances")
        print(live_line)
        t, p, g, g7 = s.values(TRD_ADJ, args.rate), s.m["yb_apy_par"], s.m["avg_rel_price_diff"], s.m["max_7d_rel_price_diff"]
        for k in range(len(B.values)):
            x = sl(t[f4], j, k)
            print(f"  {B.fmt(B.values[k]):>9}  {np.median(x):6.2%} {np.sort(x)[:10].mean():7.2%} {sl(t, j, k)[R]:6.2%} | "
                  f"{np.median(sl(p[f4], j, k)):6.2%} | {np.median(sl(g[f4], j, k)):5.2%} | {(sl(g7[f4], j, k) > 0.15).mean():4.0%} | "
                  f"{np.median(sl(s.m['n_rebalances'][f4], j, k)):6.0f}")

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
    for k, (name, fn, low) in enumerate(rows):
        v, letter = fn(s), "ABCD"[k]
        maps = [(f"Real {s.name} tape", v[R]), ("F4, 100 paths: median", summarize(v[f4], "percentile", 50)),
                ("F4: mean of the worst 10%", summarize(v[f4], "worst", 10, low))]
        allv = np.concatenate([m[np.isfinite(m)].ravel() for _, m in maps])
        lo, hi = np.percentile(allv, [2, 98])
        norm = TwoSlopeNorm(0, lo, hi) if lo < 0 < hi and not low else Normalize(lo, max(hi, lo + 1e-9))
        for c, (title, m) in enumerate(maps):
            sub = gs[k, c].subgridspec(1, 2, width_ratios=[1, 0.05], wspace=0.06)
            ax, cb = fig.add_subplot(sub[0, 0]), fig.add_subplot(sub[0, 1])
            im = ax.imshow(m.T, origin="lower", extent=extent, aspect="auto", cmap="jet_r" if low else "jet", norm=norm,
                           interpolation="nearest")
            i, val = best(m, low)
            if k < 3:
                for mec, mew in ((SURFACE, 3.6), (INK, 1.6)):
                    ax.plot(X.at[i[0]], Y.at[i[1]], "o", ms=8, mfc="none", mec=mec, mew=mew)
            ax.set_title(f"{letter}{c + 1}. {title}" + (f"\nbest {cell(i)}: {val:.1%}" if k < 3 else ""))
            ax.set_xlabel(X.label)
            ax.set_ylabel(Y.label)
            X.format_ticks(ax.xaxis)
            Y.format_ticks(ax.yaxis)
            fig.colorbar(im, cax=cb, format=matplotlib.ticker.PercentFormatter(1.0, decimals=1 if k == 3 else 0))
        ax = fig.add_subplot(gs[k, 3])
        for j, col, lab in ((a_idx[0], GEN, A.fmt(A.values[a_idx[0]])), (a_idx[1], INK2, A.fmt(A.values[a_idx[1]]))):
            x = np.array([sl(v[f4], j, kk) for kk in range(len(B.values))]).T
            med = np.median(x, axis=0)
            worst = (np.sort(x, axis=0)[::-1] if low else np.sort(x, axis=0))[:10].mean(axis=0)
            ax.plot(B.at, med, color=col, lw=2.2, label=f"F4 median, {lab}")
            ax.plot(B.at, worst, color=col, lw=1.3, ls="--", label=f"F4 worst 10%, {lab}")
            ax.plot(B.at, [sl(v, j, kk)[R] for kk in range(len(B.values))], color=REAL if j == a_idx[0] else "#6a4ce2",
                    lw=1.6, label=f"real {s.name}, {lab}")
        if k < 3:
            lv = fn(live)[live.f4][:, lc[0], lc[1]]
            ax.axhline(np.median(lv), color=INK, lw=1.0, ls=":", label="live policy: F4 median")
            ax.axhline((np.sort(lv)[::-1] if low else np.sort(lv))[:10].mean(), color=INK, lw=1.0, ls="-.",
                       label="live policy: worst 10%")
        B.format_ticks(ax.xaxis)
        ax.set_xlabel(B.label)
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=1 if k == 3 else 0))
        ax.grid(True, color="#e4e3df", lw=0.6)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_title(f"{letter}4. Along the speed cap")
        ax.legend(frameon=True, facecolor=SURFACE, edgecolor="none", framealpha=0.85, fontsize=7, loc="best")
        heads.append((ax, f"{letter}. {name}"))
    for ax, text in heads:
        fig.text(0.01, ax.get_position().y1 + 0.55 / height, text, fontsize=11.5, fontweight="bold", color=INK)
    fig.suptitle(f"cbBTC, {s.span} ({s.days:.0f} days): rate_lean (target = the price, price_scale speed capped) - "
                 f"{X.label.split(',')[0]} x {Y.label.split(',')[0]}; live pool parameters otherwise. Circle: best cell",
                 x=0.01, y=1 - 0.16 / height, ha="left", fontsize=12, fontweight="bold", color=INK)
    out = HERE / f"results/overview{'-' + args.scan if args.scan else ''}.png"
    fig.savefig(out, dpi=110)
    print("wrote", out)


if __name__ == "__main__":
    main()
