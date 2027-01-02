"""[f4_realbase.py] Real base rates (2017-2026 hourly, 30-day windows from every day) of fast rises, falls and V moves, all
starts and those in a 30-day realised-vol regime like Feb 22 2023 (+-10 vol points) - against f4_vcheck.py."""
import sys, numpy as np
from datetime import datetime, timezone
sys.path[:0] = ["walkforward", ".", "../lib"]
import wf_paths as P
end = int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp())
p = np.log(P.hourly_history(end, years=9))
t0 = end - (len(p) - 1) * 3600
print("real hourly from", datetime.fromtimestamp(t0, timezone.utc).date(), "to", datetime.fromtimestamp(end, timezone.utc).date(), len(p), "hours")
# rolling 30-day realised vol (hourly log returns) before each start, to condition on the regime
r = np.diff(p)
starts = np.arange(30 * 24, len(p) - 31 * 24, 24)
rows = []
for s in starts:
    x = p[s:s + 30 * 24 + 1] - p[s]
    r3 = x[72:] - x[:-72]
    lo21 = np.minimum.accumulate(x[:21 * 24 + 1])
    v = np.max(np.where(lo21 <= np.log(1 - 0.186), x[:21 * 24 + 1] - lo21, -np.inf))
    vol = np.std(r[s - 30 * 24:s]) * np.sqrt(24 * 365)
    rows.append((np.expm1(r3.max()), np.expm1(x[:21 * 24 + 1].min()), np.expm1(v), vol))
R = np.array(rows)
k = int((int(datetime(2023, 2, 22, 10, tzinfo=timezone.utc).timestamp()) - t0) // 3600)
vol_now = np.std(r[k - 30 * 24:k]) * np.sqrt(24 * 365)
calm = np.abs(R[:, 3] - vol_now) <= 0.10  # windows starting in a similar 30-day realised-vol regime (+-10 vol points)
print(f"30-day realised vol before Feb 22 2023: {vol_now:.0%}; similar-regime starts: {calm.sum()} of {len(R)}")
for name, m in (("all starts", np.ones(len(R), bool)), ("similar regime", calm)):
    print(f"  {name:15s}: P(3-day rise >= 20% in 30 d) {100 * np.mean(R[m, 0] >= .20):5.1f}%; >= 29% {100 * np.mean(R[m, 0] >= .29):5.1f}%; "
          f"P(fall >= 18.6% in 21 d) {100 * np.mean(R[m, 1] <= -.186):5.1f}%; P(that fall then a 32%+ rebound in 21 d) {100 * np.mean(R[m, 2] >= .32):5.1f}%")
