import sys, numpy as np
from datetime import datetime, timezone
sys.path[:0] = ["walkforward", ".", "../lib"]
import wf_paths as P
end = int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp())
p = np.log(P.hourly_history(end, years=9)); t0 = end - (len(p) - 1) * 3600
ts = lambda k: datetime.fromtimestamp(t0 + k * 3600, timezone.utc)
H = 24
# V episodes: from a local high, a fall of >= FALL within 21 days, then a rise of >= REB from the low within 21 days
def episodes(fall, reb):
    out, last_low = [], -10 ** 9
    n = len(p)
    for k in range(30 * H, n - 43 * H, 6):
        w = p[k:k + 21 * H + 1]
        j = int(np.argmin(w)); lo = w[j]
        if lo - p[k] > np.log(1 - fall):
            continue
        kl = k + j
        if kl - last_low < 30 * H:
            continue
        after = p[kl:kl + 21 * H + 1]
        if after.max() - lo >= np.log(1 + reb):
            hi1y = p[max(0, kl - 365 * H):kl].max(); lo1y = p[max(0, kl - 365 * H):kl].min(); ath = p[:kl].max()
            out.append((ts(kl), np.expm1(lo - p[k]), np.expm1(after.max() - lo), np.expm1(p[kl] - ath), np.expm1(p[kl] - lo1y)))
            last_low = kl
    return out
for fall, reb in ((0.15, 0.30), (0.10, 0.20)):
    E = episodes(fall, reb)
    yrs = (len(p) / H) / 365
    print(f"V episodes (a fall of {fall:.0%}+ within 21 days from a start, then {reb:.0%}+ up from the low within 21 days), {ts(0):%Y-%m} .. {ts(len(p)-1):%Y-%m}: {len(E)} in {yrs:.1f} years")
    for d, f, r, a, l in E:
        print(f"  low {d:%Y-%m-%d}: fall {f:+.0%}, rebound {r:+.0%} | the low {a:+.0%} vs the all-time high so far, {l:+.0%} vs the prior year's low")
