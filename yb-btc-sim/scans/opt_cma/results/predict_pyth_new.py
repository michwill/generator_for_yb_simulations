"""New candidate metrics for real-tape (Pyth) robustness, from the saved per-path results at every sweep fee (user
question, 2026-12-15). The real-tape test is one path tried at several fees, so the analogues on simulated paths are
per-path fee stability: how often a path's peak TRD swings across the fee band around the pick's own fee. Also a
recovery ratio (the end-of-year discount over the peak). Target: the mean Pyth peak TRD over the sweep fees within
/1.6..x1.6 of the pick's own fee, and the share of those fees with a peak under 20%. Run from scans/opt_cma/results/.
"""
import json, numpy as np
from scipy.stats import spearmanr
rows = [r for r in json.load(open("all-picks-y2026-v14.json")) if not r["live"]]
try:
    have = {r["run"] for r in rows}  # the all-picks json has the mixed-metric picks since 2026-12-16
    rows += [r for r in json.load(open("minmix-partial.json")) if r["label"].startswith("mix") and r["run"] not in have]
except FileNotFoundError:
    pass
REL = 1.6
def band_of(P, run, sfx):
    z = np.load(f"{run}/driver-static{sfx}.npz"); f = P["fees"]; j = int(np.argmin(abs(f - z["own_fee"][0]))); own = f[j]
    return (f >= own / REL) & (f <= own * REL), j
tgt_mean, tgt_share, S = [], [], {}
def add(k, v): S.setdefault(k, []).append(v)
for r in rows:
    run = r["run"]
    P = np.load(f"{run}/driver-static-real-pyth-paths.npz"); band, j = band_of(P, run, "-real-pyth")
    mx = P["trd_max"][0, 0, band]; tgt_mean.append(mx.mean()); tgt_share.append(np.mean(mx < .2))
    for sfx, src in (("", "F4"), ("-gena", "GenA")):
        P = np.load(f"{run}/driver-static{sfx}-paths.npz"); band, j = band_of(P, run, sfx)
        M = P["trd_max"][:, 0, band].astype(float)          # paths x band fees: each path's peak at each fee
        F = P["trd_final"][:, 0, band].astype(float)
        rng_ = M.max(1) - M.min(1)
        add(f"{src} share of paths whose peak swings > 20 pp across the fees", np.mean(rng_ > .2))
        add(f"{src} share of paths that flip (< 20% at one fee, > 30% at another)", np.mean((M.min(1) < .2) & (M.max(1) > .3)))
        add(f"{src} mean per-path range of the peak across the fees", rng_.mean())
        add(f"{src} mean over paths of the WORST fee's peak", M.max(1).mean())
        add(f"{src} share of paths bad (> 30%) at ANY fee in the band", np.mean(M.max(1) > .3))
        add(f"{src} share of paths bad (> 30%) at EVERY fee in the band", np.mean(M.min(1) > .3))
        big = M[:, list(np.flatnonzero(band)).index(j)] > .2 if False else M.max(1) > .2
        add(f"{src} recovery: mean end / peak, over paths peaking > 20%", np.mean(F[big] / np.maximum(M[big], 1e-9)) if big.any() else np.nan)
        add(f"{src} share of paths ending > 10% at any fee", np.mean(F.max(1) > .1))
tm, ts = np.array(tgt_mean), np.array(tgt_share)
rng = np.random.default_rng(1); V = np.array(list(S.values()))
null = [max(abs(spearmanr(v, rng.permutation(tm))[0]) for v in V) for _ in range(500)]
print(f"{len(rows)} picks, {len(S)} new statistics; chance level for the best |rho|: {np.percentile(null, 95):.2f}")
print(f"{'statistic':70s} {'rho vs mean peak':>16s} {'rho vs robust share':>20s}")
for k, v in sorted(S.items(), key=lambda kv: -abs(spearmanr(kv[1], tm)[0])):
    print(f"{k:70s} {spearmanr(v, tm)[0]:+16.2f} {spearmanr(v, ts)[0]:+20.2f}")
