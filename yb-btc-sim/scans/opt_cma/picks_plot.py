"""Every pick on one chart: the worst-35% mean of the worst-week TRD against the net yield (mean APY less the peg
expense), on held-out F4 v14 and Generator A side by side, from compare_picks.py --json (each pick at its exact fee).

    uv run python scans/opt_cma/picks_plot.py results/all-picks-y2026-v14.json results/all-picks-y2026-v14.png

Colour: the scan (objective); shape: the fee (square at 120 bp and up, the cheap-LevAMM high-fee region); star: live.
Lower and further right is better. The numbers behind it: the companion table (compare_picks.py --out).
"""
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SCANS = [("geo", "sqrt(best 50% x best 90%)", "#257de0"), ("b90", "best 90%", "#f47230"),
         ("w35", "worst 35%", "#00b894"), ("b85", "best 85%", "#f2a600"), ("mix", "sqrt(worst 35% x best 90%)", "#6a4ce2"),
         ("don", "the same + storm donation", "#008a17")]
INK, INK2, GRID = "#191919", "#666666", "#e4e3df"
# the picks named on the chart (their compare_picks label -> the text, and its offset in points per panel)
NAMED = {"w35 2.5% s2 g36c15": ("g36c15 (worst 35%, 161 bp)", {"f4": (-125, 28), "gena": (8, 5)}),
         "b90 2% live g75c14": ("g75c14 (best 90%, 161 bp)", {"f4": (8, -4), "gena": (-150, 6)}),
         "b90 2.5% s2 g31c14": ("g31c14 (best 90%, 52 bp)", {"f4": (15, -45), "gena": (-142, -4)}),
         "w35 2% s3 g23c5": ("g23c5 (worst 35%, 61 bp)", {"f4": (-20, 70), "gena": (8, 2)}),
         "w35 2.5% s1 g47c2": ("g47c2 (worst 35%, 48 bp)", {"f4": (-22, 34), "gena": (5, -16)}),
         "b90 2% s1 g44c9": ("g44c9 (best 90%, 51 bp)", {"f4": (25, -30), "gena": (8, -4)}),
         "b85 2.5% s3 g41c12": ("g41c12 (best 85%, 58 bp)", {"f4": (-118, -16), "gena": (-45, 32)})}
LIVE_OFFSET = {"f4": (8, 4), "gena": (8, -13)}


def main() -> None:
    rows = json.load(open(sys.argv[1]))
    fig, axes = plt.subplots(1, 2, figsize=(14, 6.4), sharex=False, sharey=False)
    for ax, src, title in ((axes[0], "f4", "F4 v14, held-out paths 4001-5000"),
                           (axes[1], "gena", "Generator A, held-out paths 2001-2500")):
        for r in rows:
            d = r[src]
            x, y = 100 * d["net"], 100 * d["worst"]
            if r["live"]:
                ax.scatter([x], [y], marker="*", s=260, c=INK, zorder=5, edgecolors="white", linewidths=1.5)
                ax.annotate("live (30 bp)", (x, y), xytext=LIVE_OFFSET[src], textcoords="offset points", fontsize=9,
                            color=INK)
                continue
            key = r["label"].split()[0]
            col = dict((k, c) for k, _, c in SCANS).get(key, INK2)
            high = r["f4"]["fee"] >= 0.012
            ax.scatter([x], [y], marker="s" if high else "o", s=70 if high else 55, c=col, zorder=4,
                       edgecolors="white", linewidths=2)
            if r["label"] in NAMED:
                text, off = NAMED[r["label"]]
                far = abs(off[src][0]) + abs(off[src][1]) > 30  # a leader line when the label sits away from it
                ax.annotate(text, (x, y), xytext=off[src], textcoords="offset points", fontsize=8.5, color=INK,
                            arrowprops=dict(arrowstyle="-", color=INK2, lw=0.6, shrinkA=0, shrinkB=4) if far else None)
        ax.set_title(title, fontsize=11, color=INK, loc="left")
        ax.set_xlabel("net yield: mean APY less the peg expense, % a year  (better ->)", fontsize=9.5, color=INK2)
        ax.set_ylabel("worst-35% mean of the worst-week TRD, %  (lower is better)", fontsize=9.5, color=INK2)
        ax.grid(color=GRID, lw=0.8)
        ax.tick_params(colors=INK2, labelsize=9)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(GRID)
    handles = [plt.Line2D([], [], marker="o", ls="", ms=8, mfc=c, mec="white", label=lab) for _, lab, c in SCANS]
    handles += [plt.Line2D([], [], marker="s", ls="", ms=8, mfc=INK2, mec="white", label="fee 120 bp and up"),
                plt.Line2D([], [], marker="o", ls="", ms=8, mfc=INK2, mec="white", label="fee below 120 bp"),
                plt.Line2D([], [], marker="*", ls="", ms=13, mfc=INK, mec="white", label="live")]
    fig.legend(handles=handles, loc="upper center", ncol=8, frameon=False, fontsize=9, bbox_to_anchor=(0.5, 1.0),
               title="the scan's objective (colour) and the fee (shape)", title_fontsize=9)
    fig.suptitle("Every global-scan pick at its exact fee: tail risk against net yield (each scan at the 2% and 2.5% "
                 "score floors)", y=1.06, fontsize=12, color=INK)
    fig.tight_layout()
    fig.savefig(sys.argv[2], dpi=120, bbox_inches="tight")
    print(sys.argv[2])


if __name__ == "__main__":
    main()
