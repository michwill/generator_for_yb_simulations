"""The fine grid (results/scan-fine.npz, scan-fine-2025-26.npz; donation 0-0.60% x base fee 30-52.7 bp, 500 F4 paths):
tables of the APR discounted by TRD and net of the pressure cost at 20% (yb_apy_trd_adj) over both windows, and each
cell against the live one on the same paths.

  maps       F4 median and the mean of the worst 10% per cell, per window
  paired     per path, the cell minus the live cell (0.55% / 30 bp); the median of those differences and the change in
             the worst-10% mean, with bootstrap 90% intervals over the paths (the same resampled paths for every cell)
  frontier   per base fee, the donation with the best median averaged over the two windows

Writes results/fine.png: per window, the paired change in the median and in the worst-10% mean, with the line where
the median equals live's drawn on both.

usage: uv run python scans/fee_don_2026/fine.py [--boot 400]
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
from explorer import INK, INK2, MUTED, TRD_ADJ, Scan  # noqa: E402

WINDOWS = {"2026": "scan-fine.npz", "2025-26": "scan-fine-2025-26.npz"}


def worst10(a):  # the mean of the worst 10% over axis 0, any trailing shape
    s = np.sort(a, axis=0)
    k = max(1, int(round(len(a) * 0.10)))
    return s[:k].mean(axis=0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=400)
    args = ap.parse_args()
    rng = np.random.default_rng(7)
    data = {}
    for w, name in WINDOWS.items():
        s = Scan(HERE / "results" / name)
        data[w] = s
    s0 = data["2026"]
    X, Y, L = s0.x, s0.y, s0.live
    dons, fees = X.values, Y.values
    fmt_cell = lambda i, j: f"{X.fmt(dons[i])} / {Y.fmt(fees[j])}"  # noqa: E731

    for w, s in data.items():
        v = s.values(TRD_ADJ, 0.2)[s.f4]  # [paths, donation, fee]
        n = len(v)
        med, wst = np.median(v, axis=0), worst10(v)
        gap = np.median(s.m["avg_rel_price_diff"][s.f4], axis=0)
        print(f"\n{s.span}: {n} F4 paths. F4 median of yb_apy_trd_adj at 20% (rows: donation; columns: base fee, bp)")
        print("  " + " " * 7 + "".join(f"{f * 1e4:7.1f}" for f in fees))
        for i, d in enumerate(dons):
            print(f"  {d:6.2%} " + "".join(f"{med[i, j]:7.2%}" for j in range(len(fees))))
        print("  mean of the worst 10%")
        for i, d in enumerate(dons):
            print(f"  {d:6.2%} " + "".join(f"{wst[i, j]:7.2%}" for j in range(len(fees))))
        print("  F4 median average gap")
        for i, d in enumerate(dons):
            print(f"  {d:6.2%} " + "".join(f"{gap[i, j]:7.2%}" for j in range(len(fees))))
        i, j = np.unravel_index(np.argmax(med), med.shape)
        k, l_ = np.unravel_index(np.argmax(wst), wst.shape)
        print(f"  best median {fmt_cell(i, j)}: {med[i, j]:.2%}; best worst-10% {fmt_cell(k, l_)}: {wst[k, l_]:.2%}; "
              f"live {med[L]:.2%} / {wst[L]:.2%}; real at live {s.values(TRD_ADJ, 0.2)[s.real][L]:.2%}")

        # paired against the live cell, bootstrap over paths
        d = v - v[:, L[0], L[1]][:, None, None]
        dmed = np.median(d, axis=0)
        dwst = wst - wst[L]
        idx = rng.integers(0, n, size=(args.boot, n))
        bmed = np.array([np.median(d[b], axis=0) for b in idx])
        bw = np.array([worst10(v[b]) - worst10(v[b][:, L[0], L[1]]) for b in idx])
        lo_m, hi_m = np.percentile(bmed, [5, 95], axis=0)
        lo_w, hi_w = np.percentile(bw, [5, 95], axis=0)
        data[w] = (s, v, med, wst, dmed, lo_m, hi_m, dwst, lo_w, hi_w)
        print("  paired against live: median of per-path differences (pp) [90% interval]")
        for i, dd in enumerate(dons):
            print(f"  {dd:6.2%} " + "".join(f"{dmed[i, j] * 100:+7.2f}" for j in range(len(fees))))
        print("  change in the worst-10% mean (pp)")
        for i, dd in enumerate(dons):
            print(f"  {dd:6.2%} " + "".join(f"{dwst[i, j] * 100:+7.2f}" for j in range(len(fees))))

    # both windows together: per base fee, the donation with the best mean of the two windows' medians
    print("\nPer base fee, the donation with the best median averaged over both windows:")
    print(f"  {'base fee':>8} {'donation':>8} | {'2026: median':>12} {'worst10':>8} {'vs live (pp) [90%]':>22} "
          f"{'worst10 vs live':>16} | {'2025-26: median':>15} {'worst10':>8} {'vs live (pp) [90%]':>22} {'worst10 vs live':>16}")
    a, b = data["2026"], data["2025-26"]
    for j, f in enumerate(fees):
        i = int(np.argmax(a[2][:, j] + b[2][:, j]))
        cols = []
        for (s, v, med, wst, dmed, lo_m, hi_m, dwst, lo_w, hi_w) in (a, b):
            cols.append(f"{med[i, j]:12.2%} {wst[i, j]:8.2%} {dmed[i, j] * 100:+6.2f} [{lo_m[i, j] * 100:+5.2f},{hi_m[i, j] * 100:+5.2f}] "
                        f"{dwst[i, j] * 100:+6.2f} [{lo_w[i, j] * 100:+5.2f},{hi_w[i, j] * 100:+5.2f}]")
        print(f"  {f * 1e4:6.1f}bp {dons[i]:8.2%} | " + " | ".join(cols))
    print("\nSelected cells, both windows:")
    for dd, f in ((0.0055, 0.003), (0.0055, 0.0042426), (0.0035, 0.0042426), (0.0035, 0.0038891), (0.0025, 0.0040572),
                  (0.0015, 0.0042426), (0.0035, 0.0046280), (0.0045, 0.0044340)):
        i = int(np.argmin(np.abs(dons - dd)))
        j = int(np.argmin(np.abs(fees - f)))
        cols = []
        for (s, v, med, wst, dmed, lo_m, hi_m, dwst, lo_w, hi_w) in (a, b):
            cols.append(f"median {med[i, j]:6.2%} ({dmed[i, j] * 100:+.2f} [{lo_m[i, j] * 100:+.2f},{hi_m[i, j] * 100:+.2f}]) "
                        f"worst10 {wst[i, j]:6.2%} ({dwst[i, j] * 100:+.2f} [{lo_w[i, j] * 100:+.2f},{hi_w[i, j] * 100:+.2f}]) "
                        f"real {s.values(TRD_ADJ, 0.2)[s.real][i, j]:6.2%}")
        print(f"  {fmt_cell(i, j):>16}: " + " | ".join(cols))
    figure({w: data[w] for w in WINDOWS}, X, Y, L)



def figure(data, X, Y, L):
    """Paired change against live per cell: the median (left) and the worst-10% mean (right), per window (rows)."""
    plt.rcParams.update({"font.size": 9.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 10, "axes.titlelocation": "left"})
    fig, axes = plt.subplots(2, 2, figsize=(13, 10.5))
    dx, dy = X.at[1] - X.at[0], Y.at[1] - Y.at[0]
    extent = [X.at[0] - dx / 2, X.at[-1] + dx / 2, Y.at[0] - dy / 2, Y.at[-1] + dy / 2]
    for r, (w, (s, v, med, wst, dmed, lo_m, hi_m, dwst, lo_w, hi_w)) in enumerate(data.items()):
        for c, (a, title, lim) in enumerate(((dmed, "median change against live", 1.8),
                                             (dwst, "change in the worst-10% mean", 5.0))):
            ax = axes[r, c]
            im = ax.imshow(a.T * 100, origin="lower", extent=extent, aspect="auto", cmap="RdBu", vmin=-lim, vmax=lim,
                           interpolation="nearest")
            ax.contour(X.at, Y.at, dmed.T, levels=[0], colors=INK, linewidths=1.6)
            if c == 1:  # where the tail change is clear of the bootstrap noise
                sig = (lo_w > 0) | (hi_w < 0)
                ii, jj = np.where(sig)
                ax.plot(X.at[ii], Y.at[jj], ".", color=INK, ms=3)
            ax.plot(X.at[L[0]], Y.at[L[1]], "*", ms=13, mfc="white", mec=INK, mew=1.2)
            ax.set_title(f"{w}, {len(v)} F4 paths: {title}, pp")
            ax.set_xlabel(X.label)
            ax.set_ylabel(Y.label)
            X.format_ticks(ax.xaxis)
            ax.set_yticks(Y.at[::2], [f"{f * 1e4:.1f}" for f in Y.values[::2]])
            cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
            cb.ax.tick_params(labelsize=8.5)
    fig.suptitle("cbBTC base fee x donation: each cell against live (star) on the same paths, yb_apy_trd_adj at 20%\n"
                 "Black line: the median equals live's. Dots: the tail change is outside its 90% bootstrap interval",
                 x=0.01, ha="left", fontsize=10.5, color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(HERE / "results/fine.png", dpi=120)
    print("wrote", HERE / "results/fine.png")


if __name__ == "__main__":
    main()
