"""The donation x RPF scan out to RPF 1 and donation 0 (SCAN_GRID=wide, results/scan-wide.npz), in up to three
measures: the fundamental APR net of the price-pressure cost (yb_apy_par_adj at --rate); the YB equity marked at the
market price, as a return over holding BTC (yb_market_apy, from yb_external_growth_eth); and, when the scan has it,
the fundamental APR with the final value discounted by the time-geometric mean of 1 - TRD and net of the same
pressure cost (yb_apy_trd_adj).

usage: uv run python scans/don_rpf_2026/wide.py [--rate 0.2]   -> results/wide.png and a table along RPF
       uv run python scans/don_rpf_2026/wide.py --scan wide-2025-26   -> results/wide-2025-26.png (from 2025-01-01)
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


def best(s: Scan, a: np.ndarray):
    i = np.unravel_index(np.nanargmax(a), a.shape)
    return s.don[i[0]], s.rpf[i[1]], a[i], i


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=float, default=0.20)
    ap.add_argument("--scan", default="wide", help="results/scan-<SCAN>.npz: wide (2026) or wide-2025-26")
    args = ap.parse_args()
    s = Scan(HERE / f"results/scan-{args.scan}.npz")
    assert s.market and s.pressure, "scan-wide.npz lacks yb_external_growth_eth or yb_pressure_*"
    b = Scan(HERE / "results/scan.npz")  # the base grid, for its outline
    rows = [(f"net of incentives at {args.rate:.0%}/yr on the pressure", s.values(ADJ, args.rate)),
            ("marked at the market price, over holding BTC", s.values(MKT, args.rate))]
    if s.trd:
        rows.append((f"x GM(1 - TRD) and net of incentives at {args.rate:.0%}", s.values(TRD_ADJ, args.rate)))
    L, f4, R = s.live, s.f4, s.real
    d0 = 0  # donation 0

    print(f"along RPF at donation 0: F4 median [p10] / mean of the worst 10% / real")
    cols_h = [f"net at {args.rate:.0%}", "market-marked", "x GM(1-TRD), net"][:len(rows)]
    print(f"  {'RPF':>5}  " + "   ".join(f"{h:>32}" for h in cols_h) + "   rebalances")
    for j in range(0, len(s.rpf), 2):
        cols = []
        for _, v in rows:
            x = v[f4][:, d0, j]
            cols.append(f"{np.median(x):6.2%} [{np.percentile(x, 10):6.2%}] {np.sort(x)[:10].mean():6.2%} {v[R, d0, j]:6.2%}")
        print(f"  {s.rpf[j]:5.3f}  " + "   ".join(f"{c:>32}" for c in cols) +
              f"   {np.median(s.m['n_rebalances'][f4][:, d0, j]):6.0f}")
    print("\nbest cells")
    for name, v in rows:
        for lab, a in (("real", v[R]), ("F4 median", summarize(v[f4], "percentile", 50)),
                       ("F4 mean", summarize(v[f4], "mean", 0)), ("F4 worst 10% mean", summarize(v[f4], "worst", 10))):
            dn, rp, val, _ = best(s, a)
            print(f"  {name[:26]:26s} {lab:18s} {dn:6.2%} / {rp:.3f}: {val:7.2%}  (live {a[L]:7.2%})")

    plt.rcParams.update({"font.size": 9.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 10, "axes.titleweight": "bold",
                         "axes.titlelocation": "left", "figure.facecolor": SURFACE, "axes.facecolor": SURFACE})
    height = 1.5 + 4.5 * len(rows)
    fig = plt.figure(figsize=(19, height))
    gs = fig.add_gridspec(len(rows), 4, width_ratios=[1, 1, 1, 1.15], wspace=0.42, hspace=0.62, left=0.04,
                          right=0.985, top=1 - 1.57 / height, bottom=0.63 / height)
    d, r = s.don * 100, s.rpf
    dd, dr = d[1] - d[0], r[1] - r[0]
    extent = [d[0] - dd / 2, d[-1] + dd / 2, r[0] - dr / 2, r[-1] + dr / 2]
    bd, br = b.don * 100, b.rpf
    heads = []
    for k, (name, v) in enumerate(rows):
        maps = [(f"Real {s.name} tape", v[R]), ("F4, 100 paths: median", summarize(v[f4], "percentile", 50)),
                ("F4: mean of the worst 10%", summarize(v[f4], "worst", 10))]
        allv = np.concatenate([m[np.isfinite(m)].ravel() for _, m in maps])
        lo, hi = np.percentile(allv, [2, 98])
        norm = TwoSlopeNorm(0, lo, hi) if lo < 0 < hi else Normalize(lo, hi)
        for c, (title, m) in enumerate(maps):
            sub = gs[k, c].subgridspec(1, 2, width_ratios=[1, 0.05], wspace=0.06)
            ax, cb = fig.add_subplot(sub[0, 0]), fig.add_subplot(sub[0, 1])
            im = ax.imshow(m.T, origin="lower", extent=extent, aspect="auto", cmap="jet", norm=norm,
                           interpolation="nearest")
            ax.add_patch(matplotlib.patches.Rectangle((bd[0] - 0.025, br[0] - 0.005), bd[-1] - bd[0] + 0.05,
                                                      br[-1] - br[0] + 0.01, fill=False, ec=INK, lw=1.1, ls="--"))
            dn, rp, val, i = best(s, m)
            for mec, mew in ((SURFACE, 3.6), (INK, 1.6)):
                ax.plot(d[i[0]], r[i[1]], "o", ms=8, mfc="none", mec=mec, mew=mew)
            ax.plot(d[L[0]], r[L[1]], "*", ms=12, mfc=SURFACE, mec=INK, mew=1.2)
            ax.set_title(f"{'ABC'[k]}{c + 1}. {title}\nbest {dn:.2%} / {rp:.3f}: {val:.1%}; live {m[L]:.1%}")
            ax.set_xlabel("donation APY, %")
            ax.set_ylabel("RPF")
            fig.colorbar(im, cax=cb, format=matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ax = fig.add_subplot(gs[k, 3])
        x = v[f4][:, d0, :]
        lo_, med, hi_ = np.percentile(x, [10, 50, 90], axis=0)
        ax.fill_between(s.rpf, lo_, hi_, color=GEN, alpha=0.18, lw=0, label="F4: 10-90% of paths")
        ax.plot(s.rpf, med, color=GEN, lw=2.2, label="F4 median")
        ax.plot(s.rpf, np.sort(x, axis=0)[:10].mean(axis=0), color=GEN, lw=1.4, ls="--", label="F4: mean of the worst 10%")
        ax.plot(s.rpf, v[R, d0, :], color=REAL, lw=2.2, label=f"real {s.name}")
        ax.axhline(0, color=INK2, lw=0.8)
        ax.axvline(0.60, color=INK, lw=0.8, ls=":")
        ax.text(0.602, 0.97, "old grid edge", transform=ax.get_xaxis_transform(), fontsize=8, color=INK2, va="top")
        ax.set_xlabel("RPF (donation 0)")
        ax.set_ylabel("YB APR")
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ax.grid(True, color="#e4e3df", lw=0.6)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_title(f"{'ABC'[k]}4. Along RPF with no donation")
        ax.legend(frameon=False, fontsize=8.5, loc="upper left")
        heads.append((ax, f"{'ABC'[k]}. YB APR {name}"))
    for ax, text in heads:  # each row's measure, above its panel titles
        fig.text(0.01, ax.get_position().y1 + 0.55 / height, text, fontsize=11.5, fontweight="bold", color=INK)
    fig.suptitle(f"cbBTC, {s.span} ({s.days:.0f} days), donation 0 .. 2.00% x RPF 0.20 .. 1.00, live parameters "
                 "otherwise. Dashed box: the first grid's range; circle: best cell; star: live cell", x=0.01, y=1 - 0.16 / height, ha="left",
                 fontsize=12, fontweight="bold", color=INK)
    out = HERE / f"results/{args.scan}.png"
    fig.savefig(out, dpi=120)
    print("wrote", out)


if __name__ == "__main__":
    main()
