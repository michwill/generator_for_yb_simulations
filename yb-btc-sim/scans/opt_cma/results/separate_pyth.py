"""Does any statistic separate the picks that hold the real Pyth December from those that don't? (user question,
2026-12-16, after the storm-donation searches; predict_real.py / predict_pyth_new.py asked it of 34 picks.)

All picks of all-picks-y2026-v14.json (44 with the storm-donation ones), or the realistic-fee ones (below 120 bp).
Two targets:
  held   the Pyth peak TRD at the pick's exact own fee under 20% (compare_picks' exact-fee run): a yes/no, scored by AUC
  band   the share of the sweep fees within /1.6..x1.6 of the own fee where the Pyth peak stays under 20% (less knife
         edge), scored by Spearman rho
Candidates: the held-out F4 and Generator A statistics of predict_real.py and predict_pyth_new.py, at the own fee, and
the picks' settings (fxopt values, the storm donation rate equal to the calm one where it was not searched). Chance
level: the 95th percentile of the best |AUC - 0.5| (or |rho|) of all candidates over 1000 permutations of the target.

    python3 separate_pyth.py [realistic]          (from scans/opt_cma/results/)
"""
import json
import sys

import numpy as np
from scipy.stats import rankdata, spearmanr

sys.path[:0] = ["..", "../../lib"]
import space  # noqa: E402

REALISTIC = "realistic" in sys.argv[1:]
rows = [r for r in json.load(open("all-picks-y2026-v14.json")) if not r["live"]]
if REALISTIC:
    rows = [r for r in rows if r["f4"]["fee"] < 0.012]
dec = np.load("december-like/speed-v14-y2026-4001-5000-1000.npz")["speed"] >= 8
REL = 1.6


def load(run, sfx):
    P = np.load(f"{run}/driver-static{sfx}-paths.npz")
    z = np.load(f"{run}/driver-static{sfx}.npz")
    return P, int(np.argmin(abs(P["fees"] - z["own_fee"][0])))


S: dict[str, list] = {}


def add(k, v):
    S.setdefault(k, []).append(float(v))


held, band_share = [], []
for r in rows:
    run = r["run"]
    held.append(r["real-pyth"]["max"] < 0.2)
    P, j = load(run, "-real-pyth")
    f = P["fees"]
    band = (f >= f[j] / REL) & (f <= f[j] * REL)
    band_share.append(np.mean(P["trd_max"][0, 0, band] < 0.2))
    for sfx, src in (("", "F4"), ("-gena", "GenA")):
        P, j = load(run, sfx)
        w = np.sort(P["trd7"][:, 0, j].astype(float))
        n = len(w)
        mx = P["trd_max"][:, 0, j].astype(float)
        fin = P["trd_final"][:, 0, j].astype(float)
        for x in (2, 5, 10, 20, 35, 50, 100):
            add(f"{src} worst-{x}% mean (week)", w[n - int(n * x / 100):].mean())
        for y in (50, 90):
            add(f"{src} best-{y}% mean (week)", w[:int(n * y / 100)].mean())
        for x in (5, 20, 35):
            add(f"{src} worst-{x}% mean of the peak", np.sort(mx)[n - int(n * x / 100):].mean())
        add(f"{src} median peak", np.median(mx))
        for t in (0.2, 0.3, 0.5):
            add(f"{src} share peak > {t:.0%}", np.mean(mx > t))
        add(f"{src} share end > 10%", np.mean(fin > .1))
        add(f"{src} total-loss share", np.mean(mx >= 1))
        big = mx > .2
        add(f"{src} recovery: mean end/peak where peak > 20%", np.mean(fin[big] / mx[big]) if big.any() else 1.0)
        f = P["fees"]
        bnd = (f >= f[j] / REL) & (f <= f[j] * REL)
        M = P["trd_max"][:, 0, bnd].astype(float)
        add(f"{src} share of paths flipping (<20% at one band fee, >30% at another)", np.mean((M.min(1) < .2) & (M.max(1) > .3)))
        add(f"{src} mean per-path range of the peak over the band fees", (M.max(1) - M.min(1)).mean())
        add(f"{src} share bad (>30%) at any band fee", np.mean(M.max(1) > .3))
        if src == "F4":
            add("F4 Dec-like median peak", np.median(mx[dec]))
            add("F4 Dec-like share peak > 30%", np.mean(mx[dec] > .3))
            add("F4 Dec-like share peak > 20%", np.mean(mx[dec] > .2))
        d = r["f4" if src == "F4" else "gena"]
        add(f"{src} net yield", d["net"])
        add(f"{src} mean APY", d["apy"] if "apy" in d else np.nan)
    cfg = json.load(open(f"{run}/config.json"))
    u = json.load(open(f"{run}/chosen.json"))
    c = space.run_candidate(cfg, u)
    calm_don = c.get("pool.donation_apy", 0.0)
    c.setdefault("pool.hot_donation_apy", calm_don)
    c["storm - calm donation"] = c["pool.hot_donation_apy"] - calm_don
    c["base fee"] = r["f4"]["fee"]
    if "pool.hot_rpf" in c and "pool.reserved_profit_fraction" in c:
        c["storm - calm RPF"] = c["pool.hot_rpf"] - c["pool.reserved_profit_fraction"]
    for k, v in c.items():
        if isinstance(v, (int, float)) and k != space.FEE_KEY:
            add(f"setting {k}", v)

n = len(rows)
keys = [k for k, v in S.items() if len(v) == n and np.isfinite(v).all() and np.ptp(v) > 0]
V = np.array([S[k] for k in keys])
held = np.array(held)
band_share = np.array(band_share)


def auc(x, y):  # P(x of a held pick > x of a failed one), ties half
    rk = rankdata(x)
    npos, nneg = y.sum(), (~y).sum()
    return (rk[y].sum() - npos * (npos + 1) / 2) / (npos * nneg)


rng = np.random.default_rng(0)
A = np.array([auc(v, held) for v in V])
null_a = [max(abs(auc(v, p) - .5) for v in V) for p in (rng.permutation(held) for _ in range(1000))]
R = np.array([spearmanr(v, band_share)[0] for v in V])
null_r = [max(abs(spearmanr(v, p)[0]) for v in V) for p in (rng.permutation(band_share) for _ in range(1000))]

print(f"{n} picks{' (fees below 120 bp)' if REALISTIC else ''}: {held.sum()} hold the Pyth December at their own fee, "
      f"{(~held).sum()} don't; {len(keys)} candidate statistics")
print(f"\nheld (AUC; 0.5 = no separation, 1 or 0 = perfect): chance level for the best of {len(keys)}: "
      f"|AUC - 0.5| {np.percentile(null_a, 95):.2f}")
for i in np.argsort(-abs(A - .5))[:10]:
    print(f"  AUC {A[i]:.2f}  {keys[i]}")
print(f"\nband share (Spearman rho): chance level {np.percentile(null_r, 95):.2f}")
for i in np.argsort(-abs(R))[:10]:
    print(f"  rho {R[i]:+.2f}  {keys[i]}")
