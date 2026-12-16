"""Scorecard per objective: how each global scan's picks hold up where they were not trained (user request, 2026-12-15).
From all-picks-y2026-v14.json (all-picks-y2026-v14.sh) and each pick's real-tape fee sweep. Per scan (its picks at both
floors, single-starts included): held-out F4 (worst-35% mean, net yield, total loss, December-like paths' median peak),
Generator A (worst-35% mean, the share of picks better than live on it, loss, net), the real feeds (the share of picks
under 20% peak TRD at their own fee on Pyth and on both feeds, the median share of the fees within /1.6..x1.6 where both
feeds stay under 20%; own fee: the exact-fee runs of compare_picks), and the spread of the picks' designs (the median distance between them in the [0, 1]
coordinates of the 13 settings, and the range of RPF and fee). Run from scans/opt_cma/results/.
"""
import itertools
import json

import numpy as np

rows = json.load(open("all-picks-y2026-v14.json"))
live = [r for r in rows if r["live"]][0]
import sys as _s
picks = [r for r in rows if not r["live"] and (len(_s.argv) < 2 or r["f4"]["fee"] < 0.012)]
NAMES = {"geo": "sqrt(best50 x best90)", "b90": "best 90%", "w35": "worst 35%", "b85": "best 85%", "mix": "sqrt(worst35 x best90)", "don": "mix + storm donation"}


def real(r):
    out = {}
    for sfx in ("real-pyth", "real"):
        P = np.load(f"{r['run']}/driver-static-{sfx}-paths.npz"); z = np.load(f"{r['run']}/driver-static-{sfx}.npz")
        f = P["fees"]; j = int(np.argmin(abs(f - z["own_fee"][0]))); out[sfx] = (f, P["trd_max"][0, 0, :], j)
    f, py, j = out["real-pyth"]; _, bi, _ = out["real"]
    band = (f >= f[j] / 1.6) & (f <= f[j] * 1.6)
    p_own, b_own = r["real-pyth"]["max"], r["real"]["max"]  # at the exact own fee (compare_picks), not the nearest sweep fee
    return p_own < .2, (p_own < .2) and (b_own < .2), np.mean(((py < .2) & (bi < .2))[band])


def coords(r):
    return np.array(json.load(open(f"{r['run']}/chosen.json")), float)


print(f"live: F4 worst-35% {live['f4']['worst'] * 100:.1f}, net {live['f4']['net'] * 100:.2f}, loss {live['f4']['loss'] * 100:.1f}%, "
      f"Dec-like median peak {live['f4']['dec_med'] * 100:.1f}; Gen A worst-35% {live['gena']['worst'] * 100:.1f}, loss "
      f"{live['gena']['loss'] * 100:.1f}%, net {live['gena']['net'] * 100:.2f}; real Pyth 47% / Binance 18% at 30 bp\n")
hdr = (f"{'objective':24s} {'n':>2s} | {'F4 w35 med/best':>15s} {'net':>5s} {'loss':>5s} {'Dec peak':>8s} | "
       f"{'GenA w35':>8s} {'<live':>5s} {'loss':>5s} {'net':>5s} | {'Pyth ok':>7s} {'both ok':>7s} {'band both':>9s} | "
       f"{'spread':>6s} {'RPF':>9s} {'fee bp':>8s} {'>=120bp':>7s}")
print(hdr); print("-" * len(hdr))
for key, name in NAMES.items():
    g = [r for r in picks if r["label"].split()[0] == key]
    if not g:
        continue
    F = lambda k: np.array([r["f4"][k] for r in g])  # noqa: E731
    A = lambda k: np.array([r["gena"][k] for r in g])  # noqa: E731
    rl = np.array([real(r) for r in g], dtype=float)
    U = [coords(r) for r in g]
    dist = np.median([np.linalg.norm(a - b) for a, b in itertools.combinations(U, 2)]) if len(U) > 1 else np.nan
    from_space = [r["f4"]["fee"] for r in g]
    rpf = [json.load(open(f"{r['run']}/chosen.json"))[0] for r in g]
    import sys
    sys.path[:0] = ["..", "../../lib"]
    import space
    space.use_bounds("rpf=0.1:0.6")
    rpfv = [space.PARAMS["rpf"].value(u) for u in rpf]
    print(f"{name:24s} {len(g):2d} | {np.median(F('worst')) * 100:6.1f} / {F('worst').min() * 100:5.1f} {np.median(F('net')) * 100:5.2f} "
          f"{np.median(F('loss')) * 100:4.1f}% {np.median(F('dec_med')) * 100:7.1f}% | {np.median(A('worst')) * 100:8.1f} "
          f"{np.mean(A('worst') < live['gena']['worst']):5.0%} {np.median(A('loss')) * 100:4.1f}% {np.median(A('net')) * 100:5.2f} | "
          f"{np.mean(rl[:, 0]):7.0%} {np.mean(rl[:, 1]):7.0%} {np.median(rl[:, 2]):9.0%} | {dist:6.2f} "
          f"{min(rpfv):.2f}-{max(rpfv):.2f} {min(from_space) * 1e4:3.0f}-{max(from_space) * 1e4:3.0f} {sum(f >= .012 for f in from_space):7d}")
