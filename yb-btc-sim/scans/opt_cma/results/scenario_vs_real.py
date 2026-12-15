"""Does a pick's response to the stylised scenarios predict its real-feed robustness, and which of its settings drive
that response? (user request, 2026-12-16) Reads scen-all-y2026/paths.npz (stress_eval.py --source scen: all picks and
live on the 198 scenario paths) and each pick's real-tape fee sweep. Run from scans/opt_cma/results/.
"""
import json
import sys

import numpy as np
from scipy.stats import spearmanr

sys.path[:0] = ["..", "../../lib"]
import space  # noqa: E402

z = np.load("scen-all-y2026/paths.npz", allow_pickle=True)
labels = list(z["labels"]); ids = list(z["ids"])
meta = json.load(open("scenarios-y2026/meta.json"))
fam = np.array([meta[i]["family"] for i in ids]); prop = np.array([meta[i]["property"] for i in ids])
val = np.array([str(meta[i]["value"]) for i in ids])
gap, peak, end = z["max_7d_rel_price_diff"], z["trd_max"], z["yb_trd_final"]
avg = -np.expm1(z["yb_trd_log_avg"])
rows = {r["label"]: r for f in ("all-picks-y2026-v14.json", "minmix-partial.json") for r in json.load(open(f)) if not r["live"]}


def real(run, sfx):
    P = np.load(f"{run}/driver-static-{sfx}-paths.npz"); zz = np.load(f"{run}/driver-static-{sfx}.npz")
    f = P["fees"]; j = int(np.argmin(abs(f - zz["own_fee"][0]))); own = f[j]; b = (f >= own / 1.6) & (f <= own * 1.6)
    return P["trd_max"][0, 0, b].mean(), P["trd_max"][0, 0, j], np.mean(P["trd_max"][0, 0, b] < .2)


picks = [l for l in labels if l in rows]
S = {}
for l in picks:
    j = labels.index(l)
    c, p = fam == "crash", fam == "pump"
    calm_after = (fam == "pump") & (prop == "vol after") & (val == "0.15")
    S[l] = {"crash gap": gap[c, j].mean(), "crash peak": peak[c, j].mean(), "crash end": end[c, j].mean(),
            "pump gap": gap[p, j].mean(), "pump peak": peak[p, j].mean(), "pump end": end[p, j].mean(),
            "pump avg TRD": avg[p, j].mean(), "calm-after pump end": end[calm_after, j].mean(),
            "all gap": gap[:, j].mean()}
T = {l: {"Pyth band": real(rows[l]["run"], "real-pyth")[0], "Pyth own": real(rows[l]["run"], "real-pyth")[1],
         "Binance band": real(rows[l]["run"], "real")[0], "Binance own": real(rows[l]["run"], "real")[1]} for l in picks}
print(f"{len(picks)} picks (+ live) on {len(ids)} scenario paths\n")
print("does the scenario response predict the real-feed robustness? (rank correlation over the picks; p two-sided)")
print(f"  {'scenario statistic':22s} " + " ".join(f"{t:>18s}" for t in T[picks[0]]))
for s in S[picks[0]]:
    cells = []
    for t in T[picks[0]]:
        rho, p = spearmanr([S[l][s] for l in picks], [T[l][t] for l in picks])
        cells.append(f"{rho:+.2f} (p {p:.2f})")
    print(f"  {s:22s} " + " ".join(f"{c:>18s}" for c in cells))
# realistic fees only (the two 161 bp picks out)
real_fee = [l for l in picks if rows[l]["f4"]["fee"] < 0.012]
print(f"\nrealistic fees only ({len(real_fee)} picks):")
for s in ("crash gap", "crash peak", "pump gap", "calm-after pump end", "all gap"):
    out = []
    for t in ("Pyth band", "Binance band"):
        rho, p = spearmanr([S[l][s] for l in real_fee], [T[l][t] for l in real_fee]); out.append(f"{t} {rho:+.2f} (p {p:.2f})")
    print(f"  {s:22s} " + "   ".join(out))
# which settings drive the scenario response?
space.use_bounds("rpf=0.1:0.6")
P = {}
for l in picks:
    run = rows[l]["run"]; cfg = json.load(open(f"{run}/config.json")); ch = json.load(open(f"{run}/chosen.json"))
    u = ch if isinstance(ch, list) else ch["u"]
    v = {d: space.PARAMS[d].value(float(x)) for d, x in zip(cfg["dims"].split(","), u)}
    v["slow_hl"] = v["fast_hl"] * v["slow_ratio"]; v["storm_rpf"] = min(0.97, v["rpf"] + v["hot_gap"])
    P[l] = v
print("\nwhich settings go with a small price-scale gap on the scenarios? (rho of each setting with the gap; negative: "
      "a higher value, a smaller gap)")
for s in ("crash gap", "pump gap", "calm-after pump end"):
    res = sorted(((spearmanr([P[l][k] for l in picks], [S[l][s] for l in picks])[0], k) for k in P[picks[0]]), key=lambda x: -abs(x[0]))
    print(f"  {s:20s} " + ", ".join(f"{k} {r:+.2f}" for r, k in res[:6]))
lv = labels.index("live (30 bp)")
print(f"\nlive: crash gap {gap[fam == 'crash', lv].mean() * 100:.1f}, pump gap {gap[fam == 'pump', lv].mean() * 100:.1f}; picks: "
      f"crash gap {np.min([S[l]['crash gap'] for l in picks]) * 100:.1f}-{np.max([S[l]['crash gap'] for l in picks]) * 100:.1f}, "
      f"pump gap {np.min([S[l]['pump gap'] for l in picks]) * 100:.1f}-{np.max([S[l]['pump gap'] for l in picks]) * 100:.1f}")
