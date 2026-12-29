"""-gf23 vs -gs189: the position's value per unit in BTC at fundamental value (the pool at price_scale) and at the
market, at given dates, from each chain's state snapshots (segment-end dumps or daily monitor dumps)."""
import json, sys, glob
from pathlib import Path
from datetime import datetime, timezone
H = Path.home() / "generator_for_yb_simulations"
def val(f):
    d = json.loads(Path(f).read_text()); h, y = d["historical_state"], d["yb_state"]
    ps, p = float(h["price_scale"]) / 1e18, float(h["last_prices"]) / 1e18
    D, ts_ = float(h["D"]) / 1e18, float(h["total_supply"]) / 1e18
    b = [float(x) / 1e18 for x in h["balances"]]
    sh = float(y["collateral"]) / ts_
    return (D * sh - float(y["debt"])) / ps, ((b[0] + b[1] * p) * sh - float(y["debt"])) / p, ps / p
def find(root, ts):
    """The state on the chain's own path at ts: the daily snapshot of the monitor run of the segment in force (the
    highest-numbered monitor that has it: a later one starts at a later switch)."""
    import re
    best = None
    for f in glob.glob(f"{root}/mon-*-i*/dumps/0000-{ts}.json"):
        if "/old-" in f:
            continue
        k = int(re.search(r"-i(\d+)/dumps", f).group(1))
        if best is None or k > best[0]:
            best = (k, f)
    return best[1] if best else None
start = H / "yb-btc-sim/scans/opt_cma/results/walkforward-gs189/wf-real-2022-07/dumps/0000-1672531260.json"
f0 = val(start)[0]
roots = [("gs189", H / "yb-btc-sim/scans/opt_cma/results/walkforward-gs189"), ("gf23", H / "yb-dd/scans/opt_cma/results/walkforward-gf23"),
         ("ge23", H / "yb-dd2/scans/opt_cma/results/walkforward-ge23")]
import numpy as np
t0, t1 = int(sys.argv[1]), int(sys.argv[2])
spans = [("Jan 2 2023 - Jun 30 2024", t0, t1), ("H1 2023", t0, 1688083200), ("H2 2023", 1688169600, 1703980800), ("H1 2024", 1704067200, t1)]
data = {}
for n, r in roots:
    rows = []
    for ts in range(t0, t1 + 1, 86400):
        f = find(r, ts)
        if f:
            fa, ma, ga = val(f)
            rows.append((ts, 100 * (1 - ma / fa), abs(ga - 1) >= 0.05))
    data[n] = np.array(rows)
for lab, a, b in spans:
    print(f"{lab}:")
    for n, _ in roots:
        R = data[n]; R = R[(R[:, 0] >= a) & (R[:, 0] <= b)]
        tr = R[:, 1]
        print(f"   {n:6s} days {len(R):3d} | TRD max {tr.max():5.2f}%  mean {np.clip(tr, 0, None).mean():5.2f}%  "
              f"days >= 2% {np.mean(tr >= 2):5.1%}  days 5%+ off the price {np.mean(R[:, 2]):5.1%}")
