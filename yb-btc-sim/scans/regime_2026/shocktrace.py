"""Where following the price costs money on the real feeds, split by shocks (|4 h move| > 3 sigma of the trailing 30
days): the shock itself (from 4 h before it to M h after), the N hours after that, and the rest. Per part: the share of
hours, the live pool's fundamental growth, what the close follower (rate_lean 1.28%/h, 1% reserve) costs against live,
and the follower's reserve change. Reads the traced runs of scans/rate_policy_2026/growth.py.

usage: uv run python scans/regime_2026/shocktrace.py > scans/regime_2026/results/shocktrace.txt
"""
import numpy as np
for f in ("growth-2026", "growth-live"):
    z = np.load(f"scans/rate_policy_2026/results/{f}.npz")
    lp = np.log(z["live0_price"]); r = np.diff(lp); cs2 = np.concatenate([[0], np.cumsum(r * r)]); n = len(lp)
    v = np.full(n, np.nan); v[720:] = (cs2[720:] - cs2[:-720]) / 720; v[:720] = cs2[720] / 720
    shock = np.zeros(n, bool)
    for t in range(4, n):
        if abs(lp[t] - lp[t - 4]) > 3 * np.sqrt(4 * v[t - 4]): shock[t] = True
    d_live = np.diff(np.log(z["live0_fund"])); d_fol = np.diff(np.log(z["rate5_fund"])); dres = np.diff(z["rate5_reserve"])
    for M, N in ((0, 72), (4, 72), (4, 24), (12, 72)):
        after = np.zeros(n, bool)
        for t in np.where(shock)[0]:
            after[t + M:t + M + N] = True
        during = np.zeros(n, bool)
        for t in np.where(shock)[0]:
            during[max(0, t - 4):t + M] = True
        during &= ~after
        rest = ~after & ~during
        cells = []
        for lab, mm in (("the shock", during), (f"{M}-{M + N} h after", after), ("rest", rest)):
            mm = mm[:-1]
            cells.append(f"{lab} {mm.mean():4.0%} of hours: live {d_live[mm].sum() * 100:+.2f}, following costs {(d_fol - d_live)[mm].sum() * 100:+.2f} pp, reserve {dres[mm].sum() * 100:+.2f}")
        print(f"{f:12s} " + " | ".join(cells))
