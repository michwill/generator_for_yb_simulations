"""Worst-week TRD against path percentile for picks that hold up on the real Pyth feed and picks that don't (user
question, 2026-12-15): two pairs from the same scans at similar fees, live for reference, on held-out F4 v14 and
Generator A, each at its exact fee. A dot marks each pick's real-tape worst week on the Pyth feed, at the percentile
of its own F4 or Generator A distribution where it falls. Writes pyth-robust-curves.png.

    python3 pyth_robust_curves.py          (from scans/opt_cma/results/)
"""
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

INK, INK2, GRID = "#191919", "#666666", "#e4e3df"
PICKS = [  # run, label, colour, line style, live (the last column of the run's files)
    ("mingeo-ms-y2026-v14-f25w-s3", "g39c6, 47 bp: robust on Pyth (5 of 5 fees)", "#257de0", "-", False),
    ("mingeo-y2026-v14-f4only-f20w", "g72c8, 64 bp: not (2 of 5)", "#f47230", "--", False),
    ("minmix-ms-y2026-v14-f20w-s0", "g38c11, 55 bp: robust on Pyth (4 of 5)", "#00b894", "-", False),
    ("minmix-ms-y2026-v14-f20w-s1", "g18c14, 57 bp: not (2 of 5)", "#ec4647", "--", False),
    ("minmix-ms-y2026-v14-f20w-s0", "live, 30 bp", INK, ":", True),
]


def column(run: str, sfx: str, live: bool):
    P = np.load(f"{run}/driver-static{sfx}-paths.npz")
    z = np.load(f"{run}/driver-static{sfx}.npz")
    f = P["fees"]
    c = P["trd7"].shape[1] - 1 if live else 0
    j = int(np.argmin(abs(f - (0.003 if live else z["own_fee"][0]))))
    return P["trd7"][:, c, j].astype(float)


def main() -> None:
    fig, axes = plt.subplots(1, 2, figsize=(14, 6.2), sharey=True)
    for ax, sfx, title in ((axes[0], "", "F4 v14, held-out paths 4001-5000"),
                           (axes[1], "-gena", "Generator A, held-out paths 2001-2500")):
        for run, lab, col, ls, live in PICKS:
            w = np.sort(column(run, sfx, live)) * 100
            x = (np.arange(len(w)) + 0.5) / len(w) * 100
            ax.plot(x, w, color=col, ls=ls, lw=2.0 if not live else 1.6, label=lab, zorder=3 if not live else 2)
            real = column(run, "-real-pyth", live)[0] * 100  # the pick's worst week on the real Pyth tape
            pct = np.mean(w <= real) * 100
            ax.scatter([pct], [real], s=60, color=col, edgecolors="white", linewidths=1.5, zorder=5)
        for q in (50, 90):
            ax.axvline(q, color=GRID, lw=1.2, zorder=1)
        ax.set_ylim(0, 80)
        ax.set_xlim(0, 100)
        ax.set_title(title, fontsize=11, color=INK, loc="left")
        ax.set_xlabel("percentile of paths (sorted by their worst-week TRD)", fontsize=9.5, color=INK2)
        ax.grid(color=GRID, lw=0.8)
        ax.tick_params(colors=INK2, labelsize=9)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(GRID)
    axes[0].set_ylabel("worst-week TRD, %  (clipped at 80%)", fontsize=9.5, color=INK2)
    h, lab = axes[0].get_legend_handles_labels()
    h.append(plt.Line2D([], [], marker="o", ls="", ms=8, mfc=INK2, mec="white", label=""))
    lab.append("dot: the pick's real worst week on the Pyth feed, at its percentile here")
    fig.legend(h, lab, loc="upper center", ncol=3, frameon=False, fontsize=9, bbox_to_anchor=(0.5, 1.04))
    fig.suptitle("Worst-week TRD by path percentile: picks robust on the real Pyth feed (solid) against picks that "
                 "are not (dashed), same scans, similar fees", y=1.10, fontsize=12, color=INK)
    fig.tight_layout()
    fig.savefig("pyth-robust-curves.png", dpi=120, bbox_inches="tight")
    print("pyth-robust-curves.png")


if __name__ == "__main__":
    main()
