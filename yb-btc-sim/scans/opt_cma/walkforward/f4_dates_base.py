import sys, numpy as np
from datetime import datetime, timezone
sys.path[:0] = ["walkforward", ".", "../lib"]
import wf_paths as P
from f4_vcheck import measures
end = int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp()); lp = np.log(P.hourly_history(end, years=9)); n = len(lp)
K = list(range(720, n - 32 * 24, 72)); V = np.array([np.std(np.diff(lp[k - 720:k + 1:24])) * np.sqrt(365) for k in K]); M = [measures(lp[k:k + 32 * 24 + 1], 24) for k in K]
g = lambda k: np.array([m[k] for m in M]); mid = (V >= .38) & (V <= .54); K = np.array(K)
print(f"{len(K)} cuts every 3 days 2017-12 .. 2026-09; {mid.sum()} with prior 30-day vol 38-54%; windows overlap ~10x; episodes: hits more than 30 days apart")
for lab, h in (("30-day rise 39%+", g("up30") >= .39), ("30-day rise 45%+", g("up30") >= .45), ("3-day rise 23%+", g("rise3") >= .23), ("3-day rise 29%+", g("rise3") >= .29), ("30-day fall 18.6%+", g("down30") <= -.186),
               ("rebound 40%+ after 10% fall", g("vreb30") >= .40), ("3-day fall 40%+", g("fall3") <= -.40), ("30-day rise under 10%", g("up30") < .10)):
    def ep(x):
        c, last = 0, -10**9
        for k in K[x]:
            if k - last > 720: c += 1
            last = k
        return c
    print(f"  {lab:30s} similar vol {h[mid].mean():6.1%} ({ep(h & mid)} episodes) | all {h.mean():6.1%} ({ep(h)} episodes)")
