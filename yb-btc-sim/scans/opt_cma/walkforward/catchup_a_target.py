"""The March 2024 catch-up (-gs189 2024-01-m1) replayed from the chain's state at its switch to the half-year's end with
its settings but A set to each value (the ramp from the previous A over 7 days), no further re-decisions."""
import json, sys
from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
sys.path[:0] = [str(Path.cwd()), str(Path.cwd().parent), str(Path.cwd().parent.parent / "lib")]
import walkforward as W
lab, t_end = "2024-01-m1", 1719792000
COUT = W.RES / "walkforward-gs189"
t_s = int(json.loads((W.RES / f"wf-gs189-fit-{lab}" / "wf.json").read_text())["T0"])
state = COUT / "wf-real-2024-01-s0" / "dumps" / f"0000-{t_s + 60}.json"
new, _ = W.candidate(f"wf-gs189-fit-{lab}")
a = Namespace(hosts="", procs=4, workers=8, local=True)
day = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d")  # noqa: E731
yrs = (t_end - t_s) / (365 * 86400)
print(f"Mar 9 - Jul 1 2024 ({yrs * 365:.0f} days), the catch-up's settings (fee {new['policy_params.0'] * 1e4:.0f} bp, RPF "
      f"{new['pool.reserved_profit_fraction']:.2f}/{new.get('pool.hot_rpf'):.2f}, donation {new.get('pool.donation_apy', 0) * 100:.1f}%), A from 100k")
print(f"{'A':>7s} | {'earning':>8s} {'peak TRD':>8s} {'end TRD':>7s} | first day back within 2% | gap on Mar 22 / Apr 3 / Apr 24 / May 12")
for A in (100000, 50000, 30000, 10004):
    c = dict(new); c["pool.A"] = float(A)
    days = W.monitor(f"{lab}-A{A}", t_s, t_end, c, state, a)
    z = np.load(W.OUT / f"mon-{lab}-A{A}" / "eval" / "0000.npz")
    r = {k: float(np.ravel(z[k])[0]) for k in ("yb_apy", "yb_trd_max", "yb_trd_final")}
    back = next((day(t) for t, g, _ in days if abs(g) <= 0.02 and (t - t_s) > 3 * 86400), "never")
    pick = {day(t): g for t, g, _ in days}
    print(f"{A:7.0f} | {np.expm1(np.log1p(r['yb_apy']) * yrs):+8.2%} {r['yb_trd_max']:8.1%} {r['yb_trd_final']:7.1%} | {back:>12s} | "
          + " / ".join(f"{pick.get(d, float('nan')):+.1%}" for d in ("03-22", "04-03", "04-24", "05-12")))
