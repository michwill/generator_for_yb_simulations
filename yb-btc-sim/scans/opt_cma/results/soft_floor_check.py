"""Hard score floor against a smooth one (user idea, 2026-12-18), on the pooled re-pick's validation data
(pooled-repick/val: 30 finalists + neighbours, 4000 F4 v15 paths). The paths are resampled (bootstrap) and the pick
made again each time: how often does each rule pick the same finalist, and how far are its picks from the best?
Hard: the lowest mixed metric among score >= 2.5% and worst 25% within live's. Smooth: the lowest
mixed x (1 + a softplus((2.5% - score) / w)) (the cap kept). Writes pooled-repick/soft-floor.txt.

    cd yb-btc-sim && SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v15 .venv/bin/python scans/opt_cma/results/soft_floor_check.py
"""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib")]
from optimize import days_of, summarise  # noqa: E402
from space import gm60_adj, mask_stat  # noqa: E402

D = HERE / "pooled-repick"
names = json.load(open(D / "names.json"))
n = len(names)
fin = [i for i, nm in enumerate(names[:-1]) if not nm.startswith("  neighbour")]
got = sorted(int(p.stem) for p in (D / "val" / "eval").glob("[0-9]*.npz"))
A, T, ext = summarise(D / "val" / "eval", got, n, 1, days_of("f4"))
G = gm60_adj(ext["yb_apy_gm60"][:, :, 0], ext["yb_pressure_frac_avg"][:, :, 0])
T = T[:, :, 0] if T.ndim == 3 else T
F = 0.025
sp = lambda x: np.logaddexp(0, x)  # noqa: E731


def measure(rows):
    t = T[rows][:, fin + [n - 1]]
    s = np.nanmedian(G[rows][:, fin + [n - 1]], axis=0)
    mix = mask_stat(t[:, :, None], 65, "geocvar")[:, 0]
    w25 = mask_stat(t[:, :, None], 75, "cvar")[:, 0]
    return s[:-1], mix[:-1], w25[:-1] <= w25[-1]


def hard(s, mix, cap):
    ok = [k for k in range(len(fin)) if s[k] >= F and cap[k]]
    return min(ok, key=lambda k: mix[k]) if ok else int(np.argmax(s))


def smooth(a, w):
    return lambda s, mix, cap: min((k for k in range(len(fin)) if cap[k]), key=lambda k: mix[k] * (1 + a * sp((F - s[k]) / w)))


rng = np.random.default_rng(5)
N = len(got)
s0, mix0, cap0 = measure(np.arange(N))
rules = {"hard 2.5%": hard} | {f"smooth a={a:g} w={w:.2%}": smooth(a, w) for a in (0.05, 0.1) for w in (0.001, 0.0025, 0.005)}
boots = {k: [] for k in rules}
se_s = []
for b in range(200):
    rows = rng.integers(0, N, N)
    s, mix, cap = measure(rows)
    se_s.append(s)
    for k, r in rules.items():
        boots[k].append(r(s, mix, cap))
se_s = np.std(se_s, axis=0)
L = [f"validation F4 v15 ({N} paths), {len(fin)} finalists; the score's bootstrap SE on these paths: median "
     f"{np.median(se_s):.2%} (x2 on 1000 paths); 200 resamples of the paths, the pick made again each time", "",
     f"{'rule':28s} {'pick on all paths':40s} {'same pick':>9s} {'distinct':>8s}  most frequent picks"]
for k, r in rules.items():
    p0 = r(s0, mix0, cap0)
    c = Counter(boots[k])
    L.append(f"{k:28s} {names[fin[p0]][:40]:40s} {c[p0] / 200:9.0%} {len(c):8d}  "
             + ", ".join(f"{names[fin[i]].split(': ')[-1]} {m / 200:.0%}" for i, m in c.most_common(4)))
L += ["", "the finalists on all paths: score, mixed metric, the smooth objective (a=0.05, w=0.25%)"]
for k in sorted(range(len(fin)), key=lambda k: mix0[k] * (1 + 0.05 * sp((F - s0[k]) / 0.0025)))[:12]:
    L.append(f"  {names[fin[k]][:48]:48s} {s0[k]:6.2%} {mix0[k]:6.2%} {mix0[k] * (1 + 0.05 * sp((F - s0[k]) / 0.0025)):7.3%}"
             f"{'' if cap0[k] else '  (over the cap)'}")
(D / "soft-floor.txt").write_text("\n".join(L) + "\n")
print("\n".join(L))
