"""Where the pool earns and where following the price costs it, on the real feeds: the traced runs of
scans/rate_policy_2026/growth.py (results/growth-2026.npz, growth-live.npz), hour by hour, split into thirds by the past
day's variance against the past month's (calm / normal / hot), and the hot hours by the past day's shape (trending:
net move^2 above the realized variance). Live report_lean against rate_lean 1.28%/h with no reserve and with a
0.4% / 1% reserve (a close follower).

usage: uv run python scans/regime_2026/traces.py
"""
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for f in ("growth-2026", "growth-live"):
    z = np.load(HERE.parent / f"rate_policy_2026/results/{f}.npz")
    p = z["live0_price"]; lp = np.log(p); r = np.diff(lp)
    cs = np.concatenate([[0], np.cumsum(r * r)])
    n = len(p); t = np.arange(n)
    v24 = np.full(n, np.nan); v720 = np.full(n, np.nan)
    v24[24:] = (cs[24:] - cs[:-24]) / 24
    W = 720
    v720[W:] = (cs[W:] - cs[:-W]) / W
    v720[:W] = cs[W] / W  # first month: that month's mean (look-ahead, warm-up only)
    ratio = v24 / v720
    ok = np.isfinite(ratio)
    q = np.nanquantile(ratio, [1 / 3, 2 / 3])
    reg = np.where(ratio < q[0], 0, np.where(ratio < q[1], 1, 2))
    print(f"\n{f}: {n} h; regime by the past day's variance / the past month's: calm < {q[0]:.2f} <= normal < {q[1]:.2f} <= hot")
    print("  per regime: share of hours; fundamental growth (log, sum over the regime's hours, %); |gap| average; reserve change (sum, % of LP)")
    for k in ("live0", "rate1", "rate3", "rate5"):
        fund = np.log(z[f"{k}_fund"]); d = np.diff(fund)
        gap = np.abs(z[f"{k}_scale"] / z[f"{k}_price"] - 1)
        res = z[f"{k}_reserve"]; dres = np.diff(res)
        cells = []
        for g in range(3):
            m = (reg[:-1] == g) & ok[:-1]
            cells.append(f"{['calm', 'normal', 'hot'][g]} {m.mean():4.0%}: fund {d[m].sum() * 100:+6.2f}, gap {gap[:-1][m].mean():5.1%}, reserve {dres[m].sum() * 100:+.2f}")
        print(f"  {str(z[f'{k}_label']):34s} " + " | ".join(cells))
    # the cost of following: tight follower (rate5, 1% reserve) minus live, per regime
    d_live = np.diff(np.log(z["live0_fund"])); d_fol = np.diff(np.log(z["rate5_fund"]))
    print("  following (rate_lean 1.28%/h, 1% reserve) minus live, fundamental growth by regime, pp: " +
          ", ".join(f"{['calm', 'normal', 'hot'][g]} {(d_fol - d_live)[(reg[:-1] == g) & ok[:-1]].sum() * 100:+.2f}" for g in range(3)))

print("\nHot hours split by the past day's shape: trending (net move^2 > realized variance, VR > 1) or choppy")
for f in ("growth-2026", "growth-live"):
    z = np.load(HERE.parent / f"rate_policy_2026/results/{f}.npz")
    lp = np.log(z["live0_price"]); r = np.diff(lp); cs = np.concatenate([[0], np.cumsum(r * r)]); n = len(lp)
    v24 = np.full(n, np.nan); v24[24:] = (cs[24:] - cs[:-24]) / 24
    v720 = np.full(n, np.nan); v720[720:] = (cs[720:] - cs[:-720]) / 720; v720[:720] = cs[720] / 720
    vr = np.full(n, np.nan); vr[24:] = (lp[24:] - lp[:-24]) ** 2 / (cs[24:] - cs[:-24])
    hot = v24 / v720 >= np.nanquantile(v24 / v720, 2 / 3)
    d_live = np.diff(np.log(z["live0_fund"])); d_fol = np.diff(np.log(z["rate5_fund"])); dres = np.diff(z["rate5_reserve"])
    for lab, m in (("hot, trending", hot & (vr > 1)), ("hot, choppy", hot & (vr <= 1))):
        m = m[:-1]
        print(f"  {f:12s} {lab:14s} {m.mean():4.0%} of hours: live fund {d_live[m].sum() * 100:+.2f}, follower fund {d_fol[m].sum() * 100:+.2f}, "
              f"following costs {(d_fol - d_live)[m].sum() * 100:+.2f} pp, reserve spent {dres[m].sum() * 100:+.2f}")
