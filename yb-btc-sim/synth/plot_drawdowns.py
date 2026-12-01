"""Per-path pool stress on F4 paths against the real tapes: the redemption-value drawdown and the worst 7-day
price_scale gap, for the two-year window and the finalist (fitting) window, each path one dot.

usage: uv run python synth/plot_drawdowns.py      -> results/drawdowns.png and a printed table
"""

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plot_trajectories import CTRL, GEN, GRID, INK, INK2, MUTED, REAL, SURFACE  # noqa: E402

RES = Path(__file__).resolve().parents[1] / "results"
METRICS = [("yb_external_max_drawdown_hourly", "A. Redemption-value drawdown (LevAMM equity in BTC, hourly)"),
           ("max_7d_rel_price_diff", "B. Worst 7-day price_scale gap to the market")]


def load(f):
    return [json.loads(line) for line in (RES / f).read_text().splitlines()]


def main():
    w = load("windows/2y.jsonl")
    shift = [r for r in load("start_shift.jsonl") if r["crvusd"] == "real crvUSD" and r["shift_days"] == 0][0]
    rows = [  # label, F4 paths, real tape (crvUSD = 1), controls, real tape with the real crvUSD columns
        ("2024-11 .. 2026-11\ncontinuation, 40", [r for r in w if r["gen"] == "f4"],
         [r for r in w if r["gen"] == "real" and r["method"] == "identity"][0], [r for r in w if r["gen"] == "real" and r["method"] == "bootstrap"], None),
        ("2024-11 .. 2026-11\nslice, 40", [r for r in w if r["gen"] == "f4slice"], None, None, None),
        ("2025-03 .. 2026-11-08\ncontinuation, 20", load("f4.jsonl"), load("real-identity.jsonl")[0], load("real-bootstrap.jsonl"), shift),
        ("2025-03 .. 2026-11-08\nslice, 40", load("f4slice.jsonl"), None, None, None),
    ]
    rows[1] = rows[1][:2] + rows[0][2:]
    rows[3] = rows[3][:2] + rows[2][2:]
    plt.rcParams.update({"font.size": 9.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK, "axes.titlecolor": INK, "axes.titlesize": 10.5, "axes.titleweight": "bold",
                         "axes.titlelocation": "left", "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
                         "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.spines.left": False})
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.6), sharey=True)
    rng = np.random.default_rng(1)
    for ax, (key, title) in zip(axes, METRICS):
        print(title)
        for i, (label, paths, real, ctrl, realq) in enumerate(rows):
            y = len(rows) - 1 - i
            v = np.array([r["cbbtc"][key] for r in paths])
            ax.scatter(v, y + rng.uniform(-0.18, 0.18, len(v)), s=26, color=GEN, alpha=0.8, edgecolor=SURFACE, lw=0.8,
                       zorder=3, label="F4 paths" if i == 0 else None)
            ax.plot([np.median(v)] * 2, [y - 0.3, y + 0.3], color=INK, lw=1.6, zorder=4,
                    label="F4 median" if i == 0 else None)
            c = [r["cbbtc"][key] for r in ctrl]
            ax.scatter(c, [y + 0.36] * len(c), s=34, marker="v", color=CTRL, edgecolor=SURFACE, lw=0.8, zorder=5,
                       label="real hourly path, other hours' texture" if i == 0 else None)
            rv = real["cbbtc"][key]
            ax.scatter([rv], [y + 0.36], s=90, color=REAL, edgecolor=SURFACE, lw=1.5, zorder=6,
                       label="real tape (crvUSD = 1, as the F4 paths)" if i == 0 else None)
            line = f"  {label.replace(chr(10), ' '):42} median {np.median(v):.1%}, 10-90% {np.percentile(v, 10):.1%}-" \
                   f"{np.percentile(v, 90):.1%} | real {rv:.1%}, paths at or below it {np.mean(v <= rv):.0%}"
            if realq is not None:
                qv = realq[key]
                ax.scatter([qv], [y + 0.36], s=90, facecolor=SURFACE, edgecolor=REAL, lw=2, zorder=6,
                           label="real tape with real crvUSD (the fitting setup)" if i == 2 else None)
                line += f" | real with real crvUSD {qv:.1%}, paths at or below it {np.mean(v <= qv):.0%}"
            ax.text(0.01, y - 0.36, f"{np.mean(v <= rv):.0%} of paths at or below the real tape", transform=ax.get_yaxis_transform(),
                    ha="left", va="center", fontsize=8.5, color=INK2)
            print(line)
        ax.set_xscale("log")
        ax.set_xlim(0.005, 1.6)
        ax.set_xticks([0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0])
        ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.set_yticks(range(len(rows)))
        ax.set_yticklabels([r[0] for r in rows][::-1])
        ax.tick_params(axis="y", length=0)
        ax.grid(axis="y", visible=False)
        ax.set_ylim(-0.6, len(rows) - 0.4)
        ax.set_title(title)
    h, lab = [], []
    for ax in axes:
        for hh, ll in zip(*ax.get_legend_handles_labels()):
            if ll not in lab:
                h.append(hh)
                lab.append(ll)
    fig.legend(h, lab, loc="lower center", ncol=3, frameon=False, fontsize=9)
    fig.suptitle("cbBTC pool stress on F4 paths vs the real tapes (live parameters; log scale)", x=0.01, ha="left",
                 fontsize=12, fontweight="bold", color=INK)
    fig.tight_layout(rect=(0, 0.1, 1, 0.96))
    out = RES / "drawdowns.png"
    fig.savefig(out, dpi=130)
    print("wrote", out)


if __name__ == "__main__":
    main()
