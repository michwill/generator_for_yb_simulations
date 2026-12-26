import numpy as np
from pathlib import Path
R = Path.home() / "generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results"
rows = [l for l in (R / "wf-gd189-fit-2020-01/pick.txt").read_text().splitlines()[2:] if l.strip()]
j = next(i for i, l in enumerate(rows) if l.startswith("->"))
K = ("yb_apy", "yb_apy_gm60", "yb_trd_max_7d", "yb_trd_max", "yb_trd_final", "yb_trd_tail90_min", "yb_gap_tail90_min", "yb_pressure_frac_avg", "yb_debt_ratio_max")
P = {k: [] for k in K}
for f in sorted((R / "wf-gd189-fit-2020-01/pick/eval").glob("[0-9]*.npz")):
    z = np.load(f)
    for k in K: P[k].append(float(np.ravel(z[k])[j]) if k in z.files else np.nan)
rz = np.load(R / "walkforward-gd189/wf-real-2020-01/eval/0000.npz")
print(f"{'':22s} {'median':>7s} {'[16.7th':>8s} {'83.3th]':>8s} {'90th':>7s} {'95th':>7s} {'99th':>7s} | {'real':>7s} pct")
for k in K:
    a = np.array(P[k]); a = a[np.isfinite(a)]; r = float(np.ravel(rz[k])[0]); q = lambda p: np.percentile(a, p)
    print(f"{k.replace('yb_', ''):22s} {q(50):7.2%} {q(100 / 6):8.2%} {q(500 / 6):8.2%} {q(90):7.2%} {q(95):7.2%} {q(99):7.2%} | {r:7.2%} {(a < r).mean() * 100:3.0f}")
t = np.array(P["yb_trd_max"]); t = t[np.isfinite(t)]
print("peak TRD: share of paths >= 30% / 50% / 80% / 100%:", " / ".join(f"{(t >= x).mean():.1%}" for x in (0.3, 0.5, 0.8, 1.0)))
