"""Summarise results/param_neighbourhood.jsonl (synth/param_neighbourhood.py): the fitting tape's stress for the live
cbBTC parameters and nearby ones, per start date and crvUSD treatment.

usage: uv run python synth/plot_param_neighbourhood.py      -> results/param_neighbourhood.png and printed tables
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
DD, GAP, YB = "yb_external_max_drawdown_hourly", "max_7d_rel_price_diff", "yb_apy_par"
SCEN = [(0, "real"), (1, "real"), (2, "real"), (3, "real"), (5, "real"), (7, "real"), (0, "par")]


def label(s):
    d, c = s
    return f"start +{d} d" + (", crvUSD = 1" if c == "par" else "")


def main():
    rows = [json.loads(line) for line in (RES / "param_neighbourhood.jsonl").read_text().splitlines()]
    assert all(r["status"] == 0 for r in rows), "failed candidates"
    by = {(r["start_days"], r["crvusd"], r["i"]): r for r in rows}
    n = max(r["i"] for r in rows) + 1
    kind = {r["i"]: (r["kind"], r["param"], r["mult"]) for r in rows}
    cloud = [i for i in range(n) if kind[i][0] == "cloud"]
    one = [i for i in range(n) if kind[i][0] == "one"]

    def arr(s, idx, key):
        return np.array([by[(s[0], s[1], i)][key] for i in idx])

    print("Per scenario: live, and the 64-point cloud (median, 10-90%, share at or below thresholds)")
    for s in SCEN:
        lv = by[(s[0], s[1], 0)]
        dd, gap, yb = arr(s, cloud, DD), arr(s, cloud, GAP), arr(s, cloud, YB)
        print(f"  {label(s):22} live dd {lv[DD]:5.1%} gap {lv[GAP]:5.1%} yb {lv[YB]:.2%} | cloud dd {np.median(dd):5.1%} "
              f"[{np.percentile(dd, 10):.1%}, {np.percentile(dd, 90):.1%}] <=3% {np.mean(dd <= 0.03):4.0%} | gap "
              f"{np.median(gap):5.1%} [{np.percentile(gap, 10):.1%}, {np.percentile(gap, 90):.1%}] <=8% "
              f"{np.mean(gap <= 0.08):4.0%} | yb {np.median(yb):.2%} [{np.percentile(yb, 10):.2%}, {np.percentile(yb, 90):.2%}]")
    real = [s for s in SCEN if s[1] == "real"]
    dd_all = np.array([[by[(s[0], s[1], i)][DD] for s in real] for i in range(n)])
    low_all = np.all(dd_all <= 0.03, axis=1)
    print(f"candidates with dd <= 3% at all six real-crvUSD starts: {low_all[cloud].mean():.0%} of the cloud, "
          f"{low_all[one].mean():.0%} of one-at-a-time; live: {bool(low_all[0])}")
    par_low = arr((0, "par"), range(n), DD) <= 0.03
    print(f"candidates with dd <= 3% with crvUSD = 1: {par_low[cloud].mean():.0%} of the cloud, {par_low[one].mean():.0%} "
          f"of one-at-a-time; live: {bool(par_low[0])}")

    print("\nOne at a time, start +0 d with real crvUSD: redemption drawdown / gap / yb_apy_par")
    params = []
    for i in one:
        if kind[i][1] not in params:
            params.append(kind[i][1])
    table = {}
    for p in params:
        cells = []
        for i in one:
            if kind[i][1] == p:
                r = by[(0, "real", i)]
                cells.append((kind[i][2], r[DD], r[GAP], r[YB]))
        table[p] = cells
        print(f"  {p:22} " + "  ".join(f"{m:+.2f}" if p == "capture" else f"x{m:.2f}" for m, *_ in cells))
        print(f"  {'':22} " + "  ".join(f"{d:5.1%}" for _, d, _, _ in cells) + "   dd")
        print(f"  {'':22} " + "  ".join(f"{g:5.1%}" for _, _, g, _ in cells) + "   gap")

    plt.rcParams.update({"font.size": 9.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK, "axes.titlecolor": INK, "axes.titlesize": 10.5, "axes.titleweight": "bold",
                         "axes.titlelocation": "left", "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
                         "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.spines.left": False})
    fig, (a, b) = plt.subplots(1, 2, figsize=(13.5, 7.0), gridspec_kw={"width_ratios": [1, 1]})
    live0 = by[(0, "real", 0)][DD]
    markers = {0: ("<", "x0.8 / -0.10"), 1: ("<", "x0.9 / -0.05"), 2: (">", "x1.1 / +0.05"), 3: (">", "x1.25 / +0.10")}
    for j, p in enumerate(params):
        y = len(params) - 1 - j
        for k, (m, d, g, yb) in enumerate(table[p]):
            mk, lab = markers[k]
            a.scatter([d], [y], marker=mk, s=60 if k in (0, 3) else 34, color=GEN if k in (0, 3) else "#f9b48f",
                      edgecolor=SURFACE, lw=0.8, zorder=3, label=lab if j == 0 else None)
    a.axvline(live0, color=REAL, lw=2, zorder=2, label=f"live parameters ({live0:.1%})")
    a.set_yticks(range(len(params)))
    a.set_yticklabels(params[::-1])
    a.set_title("A. One parameter at a time (start 2025-03-24, real crvUSD)")
    b.set_title("B. All parameters within ±15% at once (64 points)")
    for j, s in enumerate(SCEN):
        y = len(SCEN) - 1 - j
        v = arr(s, cloud, DD)
        rng = np.random.default_rng(j)
        b.scatter(v, y + rng.uniform(-0.18, 0.18, len(v)), s=24, color=CTRL if s[1] == "par" else GEN, alpha=0.85,
                  edgecolor=SURFACE, lw=0.7, zorder=3)
        b.plot([np.median(v)] * 2, [y - 0.3, y + 0.3], color=INK, lw=1.6, zorder=4, label="median" if j == 0 else None)
        b.scatter([by[(s[0], s[1], 0)][DD]], [y + 0.34], s=80, color=REAL, edgecolor=SURFACE, lw=1.5, zorder=5,
                  label="live parameters" if j == 0 else None)
    b.set_yticks(range(len(SCEN)))
    b.set_yticklabels([label(s) for s in SCEN][::-1])
    for ax in (a, b):
        ax.set_xscale("log")
        ax.set_xlim(0.008, 0.4)
        ax.set_xticks([0.01, 0.02, 0.05, 0.1, 0.2])
        ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.tick_params(axis="y", length=0)
        ax.grid(axis="y", visible=False)
        ax.set_xlabel("redemption-value drawdown, 2025-03 .. 2026-11-08")
        ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3, fontsize=8.5)
    fig.suptitle("cbBTC on the fitting tape: live parameters vs nearby ones", x=0.01, ha="left", fontsize=12,
                 fontweight="bold", color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    out = RES / "param_neighbourhood.png"
    fig.savefig(out, dpi=130)
    print("wrote", out)


if __name__ == "__main__":
    main()
