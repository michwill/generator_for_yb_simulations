import sys, numpy as np
from datetime import datetime, timezone
sys.path[:0] = ["walkforward", ".", "../lib"]
import wf_paths as P
end = int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp())
p = np.log(P.hourly_history(end, years=9)); H = 24; n = len(p)
d = p[::H]; r = np.diff(d)                                  # daily log returns
def vol(a, b):                                              # annualised from daily returns on days [a, b)
    return np.std(r[a:b]) * np.sqrt(365)
cuts = list(range(180, len(r) - 180, 7))
v30 = np.array([vol(c - 30, c) for c in cuts]); v90 = np.array([vol(c - 90, c) for c in cuts])
n30 = np.array([vol(c, c + 30) for c in cuts]); n90 = np.array([vol(c, c + 90) for c in cuts])
cor = lambda a, b: np.corrcoef(np.log(a), np.log(b))[0, 1]
print(f"{len(cuts)} weekly cuts, {datetime.fromtimestamp(end - (n - 1) * 3600, timezone.utc):%Y-%m} .. 2026-11; realised vol of daily returns, annualised")
print(f"  median 30-day vol {np.median(v30):.0%}, 10-90% range {np.percentile(v30, 10):.0%} - {np.percentile(v30, 90):.0%}")
print("persistence (correlation of log vol):")
print(f"  prior 30 days -> next 30 days {cor(v30, n30):.2f}; -> next 90 days {cor(v30, n90):.2f}")
print(f"  prior 90 days -> next 30 days {cor(v90, n30):.2f}; -> next 90 days {cor(v90, n90):.2f}")
for lag in (30, 60, 90, 180, 365):
    a = np.array([vol(c - 30, c) for c in cuts if c + lag + 30 <= len(r)]); b = np.array([vol(c + lag - 30 + 30, c + lag + 30) for c in cuts if c + lag + 30 <= len(r)])
    print(f"  30-day vol vs the 30 days starting {lag:3d} days later: {cor(a, b):.2f}")
t1, t2 = np.percentile(v30, [33.3, 66.7])
tc = np.digitize(v30, [t1, t2]); tn = np.digitize(n30, [t1, t2])
print(f"terciles of prior 30-day vol: < {t1:.0%} / {t1:.0%} - {t2:.0%} / >= {t2:.0%}; P(next 30 days in the same tercile):",
      " / ".join(f"{np.mean(tn[tc == k] == k):.0%}" for k in range(3)), "(chance 33%)")
# events in the next 30 days (hourly path), by tercile of prior 30-day and prior 90-day vol
def events(c):
    k0 = c * H; w = p[k0:k0 + 30 * H + 1]; w3 = p[k0:k0 + 33 * H + 1]
    m3 = np.array([w3[i + 72] - w3[i] for i in range(0, 30 * H, 6)])
    dd = min(w[j] - w[:j + 1].max() for j in range(0, len(w), 6))
    return dict(any10=np.abs(m3).max() >= np.log(1.10), fall10=m3.min() <= np.log(0.90), any20=np.abs(m3).max() >= np.log(1.20),
                big25=np.abs(m3).max() >= np.log(1.25), dd15=dd <= np.log(0.85))
E = [events(c) for c in cuts]
for name, v in (("prior 30-day vol", v30), ("prior 90-day vol", v90)):
    a, b = np.percentile(v, [33.3, 66.7]); t = np.digitize(v, [a, b])
    print(f"events in the next 30 days by tercile of {name} (< {a:.0%} / {a:.0%} - {b:.0%} / >= {b:.0%}):")
    for key, lab in (("any10", "a 3-day move of 10%+ either way"), ("fall10", "a 3-day fall of 10%+"), ("dd15", "a 15%+ drawdown"),
                     ("any20", "a 3-day move of 20%+ either way"), ("big25", "a 3-day move of 25%+ either way")):
        x = np.array([e[key] for e in E])
        rates = [x[t == k].mean() for k in range(3)]
        ev = [len({c // 30 for c, e, tt in zip(cuts, x, t) if e and tt == k}) for k in range(3)]
        print(f"  {lab:34s} calm {rates[0]:5.1%}  mid {rates[1]:5.1%}  volatile {rates[2]:5.1%}  | volatile / calm x{rates[2] / max(rates[0], 1e-9):.1f}  (distinct months with one: {ev[0]} / {ev[1]} / {ev[2]})")
