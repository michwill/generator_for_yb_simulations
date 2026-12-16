"""Which statistic on simulated paths best predicts a pick's real-tape robustness? (user question, 2026-12-15)

Exploratory, over the all-picks comparison (all-picks-y2026-v14.json) plus the mixed-metric picks finished so far: the
target is each pick's mean real-tape peak TRD over the sweep fees within /1.5..x1.5 of its own fee, Pyth and Binance;
51 statistics of the held-out F4 and Generator A paths are rank-correlated with it, against a permutation threshold.
Result (34 picks): nothing above chance (best |rho| 0.21, chance 0.49), and the real-tape robustness is not consistent
across the two feeds (rho about 0.1). Run from scans/opt_cma/results/:  python3 predict_real.py [nohigh]
"""
import json, glob, numpy as np
from scipy.stats import spearmanr
rows = [r for r in json.load(open("all-picks-y2026-v14.json")) if not r["live"]]
try:  # the mixed-metric scan's picks, once compared (all-picks json or a partial one)
    have = {r["run"] for r in rows}  # the all-picks json has the mixed-metric picks since 2026-12-16
    rows += [r for r in json.load(open("minmix-partial.json")) if r["label"].startswith("mix") and r["run"] not in have]
except FileNotFoundError:
    pass
dec = np.load("december-like/speed-v14-y2026-4001-5000-1000.npz")["speed"] >= 8  # the held-out paths
def load(run, sfx):
    P = np.load(f"{run}/driver-static{sfx}-paths.npz"); z = np.load(f"{run}/driver-static{sfx}.npz")
    return P, int(np.argmin(abs(P["fees"] - z["own_fee"][0])))
target, stats = [], {}
for r in rows:
    run = r["run"]
    # the real-tape robustness: mean peak TRD over the sweep fees 35-95 bp (and the own fee), both feeds
    peaks = []
    for sfx in ("-real-pyth", "-real"):
        P, j = load(run, sfx); f = P["fees"]; own = f[j]; band = (f >= own / 1.5) & (f <= own * 1.5)
        peaks += list(P["trd_max"][0, 0, band])
    target.append(np.mean(peaks))
    def add(k, v): stats.setdefault(k, []).append(v)
    for sfx, src in (("", "F4"), ("-gena", "GenA")):
        P, j = load(run, sfx)
        w = np.sort(P["trd7"][:, 0, j].astype(float)); n = len(w); mx = P["trd_max"][:, 0, j].astype(float)
        fin = P["trd_final"][:, 0, j].astype(float); f = P["fees"]; band = (f >= 0.0035) & (f <= 0.0095)
        for x in (2, 5, 10, 20, 35, 50, 100): add(f"{src} worst-{x}% mean (week)", w[n - int(n * x / 100):].mean())
        for y in (50, 90): add(f"{src} best-{y}% mean (week)", w[:int(n * y / 100)].mean())
        for q in (50, 90, 99): add(f"{src} p{q} (week)", np.percentile(w, q))
        ms = np.sort(mx)
        for x in (5, 20, 35): add(f"{src} worst-{x}% mean of the PEAK TRD", ms[n - int(n * x / 100):].mean())
        add(f"{src} median PEAK TRD", np.median(mx))
        for t in (0.2, 0.3, 0.5): add(f"{src} share PEAK > {t:.0%}", np.mean(mx > t))
        add(f"{src} share END > 10%", np.mean(fin > .1))
        add(f"{src} total loss share", np.mean(mx >= 1))
        # robustness of the simulated tail to the fee: the worst-35% mean averaged over the 35-95 bp sweep fees
        W = np.sort(P["trd7"][:, 0, band].astype(float), axis=0)
        add(f"{src} worst-35% mean averaged over 35-95 bp fees", W[n - int(.35 * n):].mean())
        add(f"{src} worst-35% mean, worst fee in 35-95 bp", W[n - int(.35 * n):].mean(axis=0).max())
        if src == "F4":
            add("F4 Dec-like median PEAK", np.median(mx[dec])); add("F4 Dec-like share PEAK > 30%", np.mean(mx[dec] > .3))
            add("F4 Dec-like worst-35% of PEAK", np.sort(mx[dec])[int(.65 * dec.sum()):].mean())
        add(f"{src} net yield (higher better)", -r["f4" if src == "F4" else "gena"]["net"])
target = np.array(target)
import sys
if len(sys.argv) > 1 and sys.argv[1] == "nohigh":
    keep = np.array([r["f4"]["fee"] < 0.012 for r in rows])
    rows = [r for r, k in zip(rows, keep) if k]; target = target[keep]; stats = {k: list(np.array(v)[keep]) for k, v in stats.items()}
res = sorted(((spearmanr(v, target)[0], k) for k, v in stats.items()), reverse=True)
# a permutation check: how large a correlation does chance give, for the best of this many statistics?
rng = np.random.default_rng(0); best_null = []
V = np.array(list(stats.values()))
for _ in range(400):
    t = rng.permutation(target); best_null.append(max(abs(spearmanr(v, t)[0]) for v in V))
print(f"{len(rows)} picks; target: mean real-tape peak TRD over the sweep fees within /1.5..x1.5 of its own fee, Pyth and Binance (lower = more robust); "
      f"range {target.min():.0%}-{target.max():.0%}")
print(f"chance level for the best of {len(stats)} statistics: |rho| 95th percentile {np.percentile(best_null, 95):.2f}\n")
for rho, k in res[:12]: print(f"  rho {rho:+.2f}  {k}")
print("  ...")
for rho, k in res[-5:]: print(f"  rho {rho:+.2f}  {k}")
# where g38c11 and g18c14 sit on the real target
lab = [r["label"] for r in rows]
o = np.argsort(target)
print("\nmost robust on the real tape:", ", ".join(f"{lab[i]} {target[i]:.0%}" for i in o[:6]))
print("least robust:", ", ".join(f"{lab[i]} {target[i]:.0%}" for i in o[-4:]))
