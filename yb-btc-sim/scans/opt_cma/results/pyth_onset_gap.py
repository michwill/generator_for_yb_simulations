"""Where was price_scale when the real 2026 slide began? (user question, 2026-12-16)

The detachment on the real Pyth tape started in early November near 77k, not at the worst 72 h (Dec 2-5), so this reads
the picks' full traces (pps-trace/pps-<run>-chosen-y2026-real-pyth.npz, pps_trace.py) instead: for each of the 44
picks and live, price_scale / price - 1 on dates from mid-September to mid-November, against the pick's peak TRD.
Negative: the scale below the price (the pool had not followed the August-September rally, 63k to 87k).

    python3 pyth_onset_gap.py          (from scans/opt_cma/results/)
"""
import datetime as dt
import json
import os

import numpy as np
from scipy.stats import spearmanr

rows = [r for r in json.load(open("all-picks-y2026-v14.json")) if not r["live"]]
D = lambda m, d: int(dt.datetime(2026, m, d, tzinfo=dt.timezone.utc).timestamp())  # noqa: E731
dates = [(9, 15), (10, 1), (10, 15), (10, 28), (11, 6), (11, 12)]


def gaps(t, p, s):
    return [s[np.searchsorted(t, D(*d))] / p[np.searchsorted(t, D(*d))] - 1 for d in dates]


out = []
for r in rows:
    f = f"pps-trace/pps-{r['run']}-chosen-y2026-real-pyth.npz"
    if not os.path.exists(f):
        continue
    z = np.load(f)
    out.append((r["label"], (1 - z["c0_redeem"] / z["c0_pps"]).max(), gaps(z["c0_t"], z["c0_price"], z["c0_scale"])))
live = ((1 - z["c1_redeem"] / z["c1_pps"]).max(), gaps(z["c1_t"], z["c1_price"], z["c1_scale"]))
print(f"{len(out)} picks; price_scale / price - 1 on each date (negative: the scale below the price)")
print(f"{'pick':24s} {'peak':>6s} | " + " ".join(f" {m:02d}-{d:02d}" for m, d in dates))
for lab, pk, g in sorted(out, key=lambda x: x[1]):
    print(f"{lab:24s} {pk:6.1%} | " + " ".join(f"{x:+6.1%}" for x in g))
print(f"{'live':24s} {live[0]:6.1%} | " + " ".join(f"{x:+6.1%}" for x in live[1]))
pk = np.array([o[1] for o in out])
G = np.array([o[2] for o in out])
held = pk < .2
print(f"\nheld (peak < 20%): {held.sum()}, froze: {(~held).sum()}")
for k, d in enumerate(dates):
    print(f"  {d[0]:02d}-{d[1]:02d}: median gap held {np.median(G[held, k]):+.1%}, froze {np.median(G[~held, k]):+.1%}; "
          f"rank correlation with the peak {spearmanr(G[:, k], pk)[0]:+.2f}")
