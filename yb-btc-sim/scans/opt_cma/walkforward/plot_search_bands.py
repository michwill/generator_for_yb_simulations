"""Per generation of an H1 2020 search: that generation's best setting (by the search's value) - its forecast APY
(mean and median over the 2,000 search paths, history.jsonl), and the median and middle two thirds (16.7-83.3th
percentiles) of the TRD-adjusted APY and of gm60 less the peg expense (gen-NNNN.npz; a wiped path -100%)."""
import json, sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
D, out = Path(sys.argv[1]), sys.argv[2]
RUNS = [("mt", "M + T90 penalty (new chain)", "#257de0"), ("m", "M (overnight chain)", "#f47230")]
INK, INK2, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
S = {}
for key, lab, col in RUNS:
    H = [json.loads(l) for l in open(D / key / "history.jsonl")]
    gens = sorted({h["gen"] for h in H})
    rows = []
    for g in gens:
        f = D / key / f"gen-{g:04d}.npz"
        if not f.exists():
            continue
        cand = [h for h in H if h["gen"] == g and h.get("feasible")] or [h for h in H if h["gen"] == g]
        b = max(cand, key=lambda h: h["value"]); z = np.load(f)
        ta = z["trd_adj"][:, b["c"], 0].astype(float); gm = z["obj"][:, b["c"], 0].astype(float)
        ta = np.where(np.isfinite(ta), ta, -1.0); gm = np.where(np.isfinite(gm), gm, -1.0)
        q = lambda x: np.percentile(x, [16.7, 50, 83.3])
        rows.append((g, b["apy_at_fee"], b["apy_med_at_fee"], *q(ta), ta.mean(), *q(gm), gm.mean(), b["mean_trd"], b["value"]))
    S[key] = np.array(rows)
    print(f"== {lab}: generation | APY mean / median | TRD-adj APY median [17-83] | gm60_adj median [17-83] (mean) | mean TRD")
    for r in S[key][:: max(1, len(rows) // 8)].tolist() + [S[key][-1].tolist()]:
        print(f"  gen {int(r[0]):3d}: APY {r[1]:6.1%} / {r[2]:6.1%} | adj {r[4]:6.1%} [{r[3]:6.1%}, {r[5]:6.1%}] | gm60 {r[8]:6.1%} [{r[7]:6.1%}, {r[9]:6.1%}] ({r[10]:6.1%}) | TRD {r[11]:5.1%}")
plt.rcParams.update({"font.size": 10, "axes.edgecolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False})
fig, axs = plt.subplots(3, 1, figsize=(11, 11), sharex=True)
for key, lab, col in RUNS:
    a = S[key]; g = a[:, 0]
    axs[0].plot(g, 100 * a[:, 1], color=col, lw=2, label=f"{lab}: mean"); axs[0].plot(g, 100 * a[:, 2], color=col, lw=1.2, ls="--", label=f"{lab}: median")
    axs[1].fill_between(g, 100 * a[:, 3], 100 * a[:, 5], color=col, alpha=0.18, lw=0); axs[1].plot(g, 100 * a[:, 4], color=col, lw=2, label=f"{lab}: median, band 17-83%")
    axs[2].fill_between(g, 100 * a[:, 7], 100 * a[:, 9], color=col, alpha=0.18, lw=0); axs[2].plot(g, 100 * a[:, 8], color=col, lw=2, label=f"{lab}: median, band 17-83%")
titles = ["Forecast APY at fundamental value (mean and median over 2,000 paths)",
          "Forecast APY adjusted for the mean TRD and the peg expense (what a holder exiting at a random time earns)",
          "Forecast gm60 less the peg expense"]
for ax, t in zip(axs, titles):
    ax.set_title(t, loc="left", color=INK, fontsize=11); ax.grid(True, color=GRID, lw=0.6); ax.set_axisbelow(True)
    ax.axhline(0, color=INK2, lw=0.6); ax.set_ylabel("% a year"); ax.legend(frameon=False, fontsize=8.5, loc="upper left")
axs[2].set_xlabel("generation (each generation's best setting by the search's own value)")
fig.text(0.01, 0.003, "H1 2020 searches on F4 v18.9 continuation paths (273-day windows); bands: 16.7th-83.3rd percentile over the 2,000 search paths.", fontsize=8, color=INK2)
fig.tight_layout(rect=(0, 0.015, 1, 1)); fig.savefig(out, dpi=130, facecolor="white"); print(out)
