"""The worst-week TRD of every held-out F4 path against its percentile, for the best hold-and-release pick (g40c11,
minhold-mix-y2026-v14-f25w-live, at its own fee) and live (30 bp) (user request, 2026-12-16). From the run's
driver-static-paths.npz (held-out F4 v14, 4001-5000). Writes results/trd7-percentile-g40c11-vs-live.png.

    cd yb-btc-sim && SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 uv run python scans/opt_cma/results/trd7_percentile_plot.py
    ... SCAN_F4=v15 ... trd7_percentile_plot.py --run minhold-mix-y2026-v15-f25w-live --label "g48c4 (hold-and-release, 93 bp)" \
        --f4 v15 --out trd7-percentile-g48c4-vs-live-v15.png
"""
import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib")]
import compare_picks as C  # noqa: E402

RUN = "minhold-mix-y2026-v14-f25w-live"
INK, INK2, GRID, BAND = "#191919", "#666666", "#e4e3df", "#f3f2ef"
PICK, LIVE = "#257de0", "#f47230"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=RUN)
    ap.add_argument("--label", default="g40c11 (hold-and-release, 127 bp)")
    ap.add_argument("--f4", default="v14")
    ap.add_argument("--out", default="trd7-percentile-g40c11-vs-live.png")
    a = ap.parse_args()
    run, label = a.run, a.label
    P, _, j, c = C.col(run, "", False)
    pick = np.sort(P["trd7"][:, c, j].astype(float)) * 100
    P, _, j, c = C.col(run, "", True)
    live = np.sort(P["trd7"][:, c, j].astype(float)) * 100
    n = len(pick)
    x = (np.arange(n) + 0.5) / n * 100
    fig, ax = plt.subplots(figsize=(11, 6.2))
    ax.axvspan(65, 100, color=BAND, lw=0, zorder=0)
    ax.text(65.8, 97, "worst 35% of paths", fontsize=9, color=INK2, va="top")
    ax.text(90.6, 88, "worst\n10%", fontsize=9, color=INK2, va="top")
    for y, col, lw in ((live, LIVE, 2.0), (pick, PICK, 2.4)):
        ax.plot(x, np.minimum(y, 100), color=col, lw=lw, zorder=3, solid_capstyle="round")
    # direct labels at the right end, and a few values
    ax.text(76, 30, f"live (30 bp)\nworst-35% mean {np.mean(live[650:]):.1f}%; worst path {live[-1]:.0f}% (off the chart)",
            ha="right", va="bottom", fontsize=9.5, color=INK, zorder=5)
    ax.text(77, 7.5, f"{label}\nworst-35% mean {np.mean(pick[650:]):.1f}%", ha="right",
            va="top", fontsize=9.5, color=INK, zorder=5)
    for q in (50, 90, 99):
        i = int(q / 100 * n)
        top = min(max(live[i], pick[i]), 100)
        ax.plot([x[i], x[i]], [0, top], ls=(0, (4, 3)), color=INK2, lw=1.0, zorder=2)
        if q == 99:  # up along its line, clear of the 90th's label
            ax.text(x[i] - 0.5, 1.2, f"{q}th percentile", fontsize=9, color=INK2, rotation=90, ha="right",
                    va="bottom", zorder=5)
        else:
            ax.text(x[i] + (0.6 if q == 50 else -0.6), 1.2, f"{q}th percentile", fontsize=9, color=INK2,
                    ha="left" if q == 50 else "right", va="bottom", zorder=5)
        for y, col, dy in ((live, LIVE, 9), (pick, PICK, -15)):
            ax.plot([x[i]], [min(y[i], 100)], "o", ms=8, color=col, mec="white", mew=2, zorder=4)
            ax.annotate(f"{y[i]:.0f}%", (x[i], min(y[i], 100)), xytext=(-6, dy), textcoords="offset points", ha="right",
                        fontsize=9, color=INK)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.set_xlabel("percentile of paths, sorted from the mildest to the worst", fontsize=10, color=INK2)
    ax.set_ylabel("worst-week TRD over the year, %", fontsize=10, color=INK2)
    ax.set_title("Worst-week redemption discount by path percentile: hold-and-release cuts it by a third at the median "
                 f"and about half in the tail\nheld-out F4 {a.f4} paths 4001-5000 (2026), each setting at its own fee",
                 fontsize=11.5, color=INK, loc="left")
    ax.grid(color=GRID, lw=0.8, zorder=0)
    ax.tick_params(colors=INK2, labelsize=9)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    fig.tight_layout()
    out = HERE / a.out
    fig.savefig(out, dpi=140)
    print(out)


if __name__ == "__main__":
    main()
