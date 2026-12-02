"""The YB APR net of the price-pressure cost over the donation x RPF grid, without a mask.

Price pressure is max(debt - crvUSD in the pool, 0); the protocol pays incentives at `rate` per year on it. The harness
measures it hourly as a share of the YB value (yb_pressure_frac_avg, patched evaluator), so the net APR is
    yb_apy_par_adj = expm1(log1p(yb_apy_par) - rate * yb_pressure_frac_avg)

usage: uv run python scans/don_rpf_2026/pressure.py [--rate 0.2]   -> results/pressure.png, and a table of best cells
       uv run python scans/don_rpf_2026/pressure.py --scan results/scan-wide.npz   -> results/pressure-wide.png
"""

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import TwoSlopeNorm  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import ADJ, GEN, INK, INK2, MUTED, REAL, SURFACE, Scan, summarize  # noqa: E402


def best(scan: Scan, a: np.ndarray):
    i = np.unravel_index(np.nanargmax(a), a.shape)
    return scan.don[i[0]], scan.rpf[i[1]], a[i], i


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=float, default=0.20)
    ap.add_argument("--scan", default=str(HERE / "results/scan.npz"))
    args = ap.parse_args()
    scan_path = Path(args.scan) if Path(args.scan).is_absolute() or Path(args.scan).exists() else HERE / args.scan
    s = Scan(scan_path)
    suffix = scan_path.stem.removeprefix("scan")  # "" or "-wide"
    assert s.pressure, "scan.npz has no yb_pressure_* metrics: rerun the scan with the patched evaluator"
    raw, frac = s.m["yb_apy_par"], s.m["yb_pressure_frac_avg"]
    L = s.live

    print("best cells of the pressure-adjusted APR over the 100 F4 paths (no mask); live cell for comparison")
    print("  pN: the value N% of the paths fall below; worstN: the mean of the worst N% of the paths")
    print(f"  {'rate':>5} {'statistic':>9}   {'best cell':>16}  {'value':>7}   {'live cell':>9}   real at best")
    for rate in (0.0, 0.10, 0.20, 0.30, 0.50, 0.75, 1.00):
        adj = s.values(ADJ, rate)
        for stat, pct in (("mean", 0), ("percentile", 50), ("percentile", 25), ("percentile", 10), ("worst", 25),
                          ("worst", 10)):
            a = summarize(adj[s.f4], stat, pct)
            dn, rp, v, i = best(s, a)
            name = {"mean": "mean", "worst": f"worst{pct}"}.get(stat, f"p{pct}")
            print(f"  {rate:5.0%} {name:>9}   {dn:6.2%} / {rp:.2f}  {v:7.2%}   {a[L]:9.2%}   {adj[s.real][i]:7.2%}")
    rate = args.rate
    adj = s.values(ADJ, rate)
    cost = raw - adj
    print(f"\nlive cell at {rate:.0%}: raw F4 median {np.median(raw[s.f4][:, L[0], L[1]]):.2%}, net "
          f"{np.median(adj[s.f4][:, L[0], L[1]]):.2%} (cost median {np.median(cost[s.f4][:, L[0], L[1]]):.2%}, "
          f"p90 {np.percentile(cost[s.f4][:, L[0], L[1]], 90):.2%}); real raw {raw[s.real][L]:.2%}, "
          f"net {adj[s.real][L]:.2%}; pressure averages {np.median(frac[s.f4][:, L[0], L[1]]):.1%} of the YB value "
          f"(real {frac[s.real][L]:.1%})")

    plt.rcParams.update({"font.size": 9.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 10.5, "axes.titleweight": "bold",
                         "axes.titlelocation": "left", "figure.facecolor": SURFACE, "axes.facecolor": SURFACE})
    fig = plt.figure(figsize=(19, 5.4))
    gs = fig.add_gridspec(1, 4, width_ratios=[1, 1, 1, 1.15], wspace=0.42, left=0.04, right=0.985, top=0.82,
                          bottom=0.12)
    maps = [("A. Real 2026 tape", adj[s.real]),
            ("B. F4, 100 paths: median", summarize(adj[s.f4], "percentile", 50)),
            ("C. F4: p10 (10% of paths below)", summarize(adj[s.f4], "percentile", 10))]
    allv = np.concatenate([m[np.isfinite(m)].ravel() for _, m in maps])
    lo, hi = np.percentile(allv, [2, 98])
    norm = TwoSlopeNorm(0, lo, hi) if lo < 0 < hi else matplotlib.colors.Normalize(lo, hi)
    d, r = s.don * 100, s.rpf
    dd, dr = d[1] - d[0], r[1] - r[0]
    extent = [d[0] - dd / 2, d[-1] + dd / 2, r[0] - dr / 2, r[-1] + dr / 2]
    for k, (title, m) in enumerate(maps):
        sub = gs[0, k].subgridspec(1, 2, width_ratios=[1, 0.05], wspace=0.06)
        ax, cb = fig.add_subplot(sub[0, 0]), fig.add_subplot(sub[0, 1])
        im = ax.imshow(m.T, origin="lower", extent=extent, aspect="auto", cmap="jet", norm=norm,
                       interpolation="nearest")
        dn, rp, v, i = best(s, m)
        for mec, mew in ((SURFACE, 3.6), (INK, 1.6)):
            ax.plot(d[i[0]], r[i[1]], "o", ms=8, mfc="none", mec=mec, mew=mew)
        ax.plot(d[L[0]], r[L[1]], "*", ms=12, mfc=SURFACE, mec=INK, mew=1.2)
        ax.set_title(f"{title}\nbest {dn:.2%} / {rp:.2f}: {v:.2%}; live {m[L]:.2%}")
        ax.set_xlabel("donation APY, %")
        ax.set_ylabel("RPF")
        fig.colorbar(im, cax=cb, format=matplotlib.ticker.PercentFormatter(1.0, decimals=1))
    ax = fig.add_subplot(gs[0, 3])
    a_f4, r_f4 = adj[s.f4][:, L[0], :], raw[s.f4][:, L[0], :]
    lo_, med, hi_ = np.percentile(a_f4, [10, 50, 90], axis=0)
    ax.fill_between(s.rpf, lo_, hi_, color=GEN, alpha=0.18, lw=0, label="F4 net: 10-90% of paths")
    ax.plot(s.rpf, np.median(r_f4, axis=0), color=GEN, lw=1.6, ls="--", label="F4 median, before the cost")
    ax.plot(s.rpf, med, color=GEN, lw=2.2, label="F4 median, net")
    ax.plot(s.rpf, raw[s.real][L[0], :], color=REAL, lw=1.6, ls="--", label="real 2026, before the cost")
    ax.plot(s.rpf, adj[s.real][L[0], :], color=REAL, lw=2.2, label="real 2026, net")
    ax.axhline(0, color=INK2, lw=0.8)
    ax.axvline(s.rpf[L[1]], color=INK, lw=0.8, ls=":")
    ax.set_xlabel("RPF (donation APY at the live 0.55%)")
    ax.set_ylabel("YB APR")
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.grid(True, color="#e4e3df", lw=0.6)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title("D. Along RPF at the live donation")
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    fig.suptitle(f"cbBTC, 2026-01-01 .. 2026-11-30: YB APR (yb_apy_par) net of incentives at {rate:.0%}/yr on the "
                 f"price pressure max(debt - crvUSD in pool, 0); no mask; donation {s.don[0]:.2%}..{s.don[-1]:.2%}, "
                 f"RPF {s.rpf[0]:.2f}..{s.rpf[-1]:.2f}", x=0.01, ha="left", fontsize=12,
                 fontweight="bold", color=INK)
    out = HERE / f"results/pressure{suffix}.png"
    fig.savefig(out, dpi=130)
    print("wrote", out)


if __name__ == "__main__":
    main()
