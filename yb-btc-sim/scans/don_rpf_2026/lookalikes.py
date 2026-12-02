"""F4 paths whose map looks like the real tape's on the wide grid (results/scan-wide.npz), net APR at --rate.

The real map has three bands along RPF: a ridge, a valley above it (where the pool loses track of the price and the
pressure jumps to its ceiling) and a hot top (the pressure stays at its ceiling while the yield keeps rising). Each
path is scored by its deepest dip along RPF at each donation, min(max to the left, max to the right) - value on the map
smoothed over 3 RPF steps, and the median of that over donation. Shown: the real map and the --n paths with a dip at
least half as deep as the real one whose valley line (the dip's RPF at each donation) lies closest to the real line.
Also printed: how deep the same dip is in the percentile and worst-x% maps over all paths.

usage: uv run python scans/don_rpf_2026/lookalikes.py [--rate 0.2] [--n 11]   -> results/lookalikes.png
"""

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib import patheffects as pe  # noqa: E402
from matplotlib.colors import Normalize, TwoSlopeNorm  # noqa: E402
from scipy.ndimage import uniform_filter1d  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import ADJ, GEN, INK, INK2, MUTED, REAL, SURFACE, Scan, summarize  # noqa: E402


def dips(m: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Deepest dip along RPF (last axis) and its index, per donation, on the map smoothed over 3 RPF steps."""
    y = uniform_filter1d(m, 3, axis=-1, mode="nearest")
    left = np.maximum.accumulate(y, axis=-1)
    right = np.maximum.accumulate(y[..., ::-1], axis=-1)[..., ::-1]
    d = np.minimum(left, right) - y
    return d.max(axis=-1), d.argmax(axis=-1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rate", type=float, default=0.20)
    ap.add_argument("--n", type=int, default=11, help="F4 paths shown")
    args = ap.parse_args()
    s = Scan(HERE / "results/scan-wide.npz")
    lp = np.load(HERE / "results/paths.npz")["logp"].astype(float)
    assert np.array_equal(np.load(HERE / "results/paths.npz")["ids"], s.ids)
    ret = np.expm1(lp[:, -1] - lp[:, 0])
    adj = s.values(ADJ, args.rate)
    fr = s.m["yb_pressure_frac_avg"]
    R, L, f4 = s.real, s.live, s.f4
    dep, arg = dips(adj)                              # [path, donation]
    score = np.median(dep, axis=1)
    vr = s.rpf[arg]                                   # valley RPF per path and donation
    dist = np.abs(vr - vr[R]).mean(axis=1)
    k = 4                                             # pressure jump over 0.1 RPF, median over donation
    jump = np.median((fr[:, :, k:] - fr[:, :, :-k]).max(axis=2), axis=1)
    cand = f4[score[f4] >= score[R] / 2]
    pick = list(cand[np.argsort(dist[cand])][:args.n])

    print(f"net APR at {args.rate:.0%}: the dip (median over donation of the deepest dip along RPF)")
    print(f"  real {score[R]:.2%}; F4 median {np.median(score[f4]):.2%}, p90 {np.percentile(score[f4], 90):.2%}; "
          f"F4 paths at least as deep as real: {(score[f4] >= score[R]).sum()}, at least half: {len(cand)}, of which "
          f"{(dist[cand] <= 0.10).sum()} with the valley line within 0.10 RPF of the real one on average")
    print(f"  rank correlation over F4 of the dip with the pressure jump over 0.1 RPF: "
          f"{spearmanr(score[f4], jump[f4])[0]:+.2f}, with the BTC return: {spearmanr(score[f4], ret[f4])[0]:+.2f}")
    print("  the same dip in maps over all F4 paths: " + ", ".join(
        f"p{p} {np.median(dips(summarize(adj[f4], 'percentile', p))[0]):.2%}" for p in (1, 2, 5, 10, 20, 50)) + "; " +
        ", ".join(f"worst {p}% mean {np.median(dips(summarize(adj[f4], 'worst', p))[0]):.2%}" for p in (5, 10, 20)))
    print(f"  valley RPF at the live donation of the {len(cand)} paths: "
          f"{', '.join(f'{v:.3f}' for v in sorted(s.rpf[arg[cand, L[0]]]))} (real {s.rpf[arg[R, L[0]]]:.3f})")
    print(f"\n  {'id':>3} {'dip':>6} {'line':>6} {'BTC':>6}   net at the live donation: RPF 0.45 / valley / 1.00")
    for i in [R] + pick:
        m = adj[i, L[0]]
        print(f"  {s.ids[i]:3d} {score[i]:6.2%} {dist[i]:6.3f} {ret[i]:+6.1%}   {m[10]:6.2%} / {m[arg[i, L[0]]]:6.2%} / "
              f"{m[-1]:6.2%}")

    plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 9, "axes.titleweight": "bold",
                         "axes.titlelocation": "left", "figure.facecolor": SURFACE, "axes.facecolor": SURFACE})
    nrow = (len(pick) + 1 + 3) // 4
    fig = plt.figure(figsize=(17, 4.6 * nrow + 4))
    gs = fig.add_gridspec(nrow + 1, 4, height_ratios=[1] * nrow + [0.9], hspace=0.5, wspace=0.32, left=0.04,
                          right=0.985, top=1 - 1.1 / (4.6 * nrow + 4), bottom=0.035)
    d, r = s.don * 100, s.rpf
    dd, dr = d[1] - d[0], r[1] - r[0]
    extent = [d[0] - dd / 2, d[-1] + dd / 2, r[0] - dr / 2, r[-1] + dr / 2]
    halo = [pe.withStroke(linewidth=3.2, foreground=SURFACE)]
    line = lambda y: uniform_filter1d(y, 5, mode="nearest")  # noqa: E731 - the valley line, smoothed for the eye
    for k, i in enumerate([R] + pick):
        sub = gs[k // 4, k % 4].subgridspec(1, 2, width_ratios=[1, 0.05], wspace=0.05)
        ax, cb = fig.add_subplot(sub[0, 0]), fig.add_subplot(sub[0, 1])
        m = adj[i]
        lo, hi = np.nanpercentile(m, [2, 98])
        norm = TwoSlopeNorm(0, lo, hi) if lo < 0 < hi else Normalize(lo, hi)
        im = ax.imshow(m.T, origin="lower", extent=extent, aspect="auto", cmap="jet", norm=norm,
                       interpolation="nearest")
        if i != R:
            ax.plot(d, line(vr[R]), color=INK2, lw=1.3, ls="--", path_effects=halo, label="real valley")
        ax.plot(d, line(vr[i]), color=INK, lw=1.4, path_effects=halo, label="this path's valley")
        ax.plot(d[L[0]], r[L[1]], "*", ms=11, mfc=SURFACE, mec=INK, mew=1.1)
        name = "REAL 2026" if i == R else f"F4 id {s.ids[i]}"
        ax.set_title(f"{name}: BTC {ret[i]:+.0%}, dip {score[i]:.1%}\nat 0.55%: 0.45 {m[L[0], 10]:.1%} | valley "
                     f"{m[L[0], arg[i, L[0]]]:.1%} | 1.0 {m[L[0], -1]:.1%}", color=REAL if i == R else INK)
        if k % 4 == 0:
            ax.set_ylabel("RPF")
        ax.set_xlabel("donation APY, %")
        fig.colorbar(im, cax=cb, format=matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        if k == 1:
            ax.legend(frameon=True, fontsize=7.5, loc="lower right", framealpha=0.85)
    ax = fig.add_subplot(gs[nrow, :2])
    for j, i in enumerate(pick):
        ax.plot(s.rpf, adj[i, L[0]], color=GEN, lw=0.9, alpha=0.7, label=f"the {len(pick)} F4 paths above" if j == 0 else None)
    ax.plot(s.rpf, np.median(adj[f4][:, L[0]], axis=0), color=INK2, lw=1.6, ls="--", label="F4 median (all 100)")
    ax.plot(s.rpf, adj[R, L[0]], color=REAL, lw=2.4, label="real 2026")
    ax.axhline(0, color=INK2, lw=0.8)
    ax.set_xlabel("RPF (donation 0.55%)")
    ax.set_ylabel(f"net APR at {args.rate:.0%}")
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
    ax.grid(True, color="#e4e3df", lw=0.6)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    ax.set_title("Along RPF at the live donation")
    ax = fig.add_subplot(gs[nrow, 2:])
    t = np.arange(lp.shape[1]) / 24
    P = np.exp(lp - lp[:, :1] + lp[R, 0]) / 1000
    lo_, hi_ = np.percentile(P[f4], [10, 90], axis=0)
    ax.fill_between(t, lo_, hi_, color=GEN, alpha=0.12, lw=0, label="F4, 10-90% of the 100 paths")
    for j, i in enumerate(pick):
        ax.plot(t, P[i], color=GEN, lw=0.9, alpha=0.75, label=f"the {len(pick)} F4 paths above" if j == 0 else None)
        ax.annotate(str(s.ids[i]), (t[-1], P[i, -1]), xytext=(3, 0), textcoords="offset points", fontsize=7,
                    color=INK2, va="center")
    ax.plot(t, P[R], color=REAL, lw=2.2, label="real 2026")
    ax.set_xlim(0, t[-1] + 10)
    ax.set_xlabel("days since 2026-01-01")
    ax.set_ylabel("BTC, $k")
    ax.grid(True, color="#e4e3df", lw=0.6)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="upper left", fontsize=8.5)
    ax.set_title("Their price paths")
    fig.suptitle(f"Net YB APR at {args.rate:.0%} incentives on the pressure, RPF to 1: the real map and the {len(pick)} "
                 "F4 paths with a dip at least half as deep as the real one whose valley lies closest to it\nEach map "
                 "has its own colour scale. Solid line: the path's valley (deepest dip along RPF at each donation, "
                 "smoothed); dashed: the real valley; star: live cell", x=0.01, ha="left", fontsize=11.5,
                 fontweight="bold", color=INK)
    out = HERE / "results/lookalikes.png"
    fig.savefig(out, dpi=105)
    print("wrote", out)


if __name__ == "__main__":
    main()
