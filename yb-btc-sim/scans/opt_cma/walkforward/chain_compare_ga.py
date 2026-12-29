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
R0 = H / "yb-btc-sim/scans/opt_cma/results"
roots = [("gs189", R0 / "walkforward-gs189"), ("ga189", R0 / "walkforward-ga189")]
f0 = val(find(roots[0][1], int(sys.argv[1])))[0]
print(f"{'date':10s} | " + " | ".join(f"{n:>6s} fund.  redeem   s/p" for n, _ in roots) + " | ga - gs (fund.)")
for ts in map(int, sys.argv[1:]):
    cells, fs = [], []
    for n, r in roots:
        f = find(r, ts)
        if not f:
            cells.append(f"{'':>6s} {'-':>6s} {'-':>7s} {'-':>5s}"); fs.append(None); continue
        fa, ma, ga = val(f); fs.append(fa)
        cells.append(f"{'':>6s} {fa / f0 - 1:+6.2%} {ma / f0 - 1:+7.2%} {ga:5.3f}")
    d = f"{(fs[1] / fs[0] - 1):+.2%}" if all(fs) else ""
    print(f"{datetime.fromtimestamp(ts, timezone.utc):%Y-%m-%d} | " + " | ".join(cells) + " | " + d)
