"""Which band-mean metric of the kind the searches minimise best ranks the picks by real Pyth robustness? (user
question, 2026-12-15). For every percentile band [a, b] (10% steps) of three per-path quantities -- the worst-week TRD
(trd7, what the objectives use), the year's peak TRD (trd_max) and the end-of-year TRD (trd_final) -- on held-out F4
and Generator A at each pick's own fee: the rank correlation, over the picks, with the Pyth robustness (the mean Pyth peak
over the sweep fees within /1.6..x1.6 of the own fee; a good metric to MINIMISE correlates positively with it), against
a permutation threshold for the best of all bands. Run from scans/opt_cma/results/.
"""
import json, numpy as np
rows = [r for r in json.load(open("all-picks-y2026-v14.json")) if not r["live"]]
try:
    rows += [r for r in json.load(open("minmix-partial.json")) if r["label"].startswith("mix")]
except FileNotFoundError:
    pass
EDGES = list(range(0, 101, 10))
BANDS = [(a, b) for a in EDGES for b in EDGES if b - a >= 10]
def rank(x): return np.argsort(np.argsort(x, axis=-1), axis=-1).astype(float)
target, M = [], {}
for r in rows:
    run = r["run"]
    P = np.load(f"{run}/driver-static-real-pyth-paths.npz"); z = np.load(f"{run}/driver-static-real-pyth.npz")
    f = P["fees"]; j = int(np.argmin(abs(f - z["own_fee"][0]))); own = f[j]; band = (f >= own / 1.6) & (f <= own * 1.6)
    target.append(P["trd_max"][0, 0, band].mean())
    for sfx, src in (("", "F4"), ("-gena", "GenA")):
        P = np.load(f"{run}/driver-static{sfx}-paths.npz"); z = np.load(f"{run}/driver-static{sfx}.npz")
        j = int(np.argmin(abs(P["fees"] - z["own_fee"][0])))
        for key, name in (("trd7", "worst week"), ("trd_max", "peak"), ("trd_final", "end")):
            x = np.sort(P[key][:, 0, j].astype(float)); n = len(x)
            for a, b in BANDS:
                M.setdefault((src, name, a, b), []).append(x[int(n * a / 100):max(int(n * b / 100), int(n * a / 100) + 1)].mean())
keys = list(M); X = rank(np.array([M[k] for k in keys])); t = rank(np.array(target))
def corr(X, t):
    Xc = X - X.mean(1, keepdims=True); tc = t - t.mean(-1, keepdims=True)
    return (Xc @ tc.T) / np.sqrt((Xc ** 2).sum(1, keepdims=True) * (tc ** 2).sum(-1))
rho = corr(X, t[None, :])[:, 0]
rng = np.random.default_rng(0)
null = np.abs(corr(X, np.array([rng.permutation(t) for _ in range(1000)]))).max(0)
thr = np.percentile(null, 95)
print(f"{len(rows)} picks, {len(keys)} band metrics; chance level for the best |rho| of all: {thr:.2f}")
print("best metrics to MINIMISE (positive rho: lower metric, more robust on Pyth):")
for i in np.argsort(-rho)[:10]:
    s, nm, a, b = keys[i]; print(f"  rho {rho[i]:+.2f}  {s:4s} {nm:10s} mean of the {a:3d}-{b:3d}% band")
print("most negative (minimising these would favour the LESS robust picks):")
for i in np.argsort(rho)[:5]:
    s, nm, a, b = keys[i]; print(f"  rho {rho[i]:+.2f}  {s:4s} {nm:10s} mean of the {a:3d}-{b:3d}% band")
# the structure: the F4 worst-week bands as a table (rows a, columns b)
for src, nm in (("F4", "worst week"), ("F4", "end"), ("GenA", "worst week")):
    print(f"\n{src} {nm}: rho by band (row: from a%, column: to b%)")
    print("      " + " ".join(f"{b:5d}" for b in EDGES[1:]))
    for a in EDGES[:-1]:
        cells = []
        for b in EDGES[1:]:
            cells.append(f"{rho[keys.index((src, nm, a, b))]:+5.2f}" if b - a >= 10 else "     ")
        print(f"  {a:3d} " + " ".join(cells))
