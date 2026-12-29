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
f0, m0, g0 = val(start)
print(f"{'date':12s} | {'gs189 fund.':>11s} {'redeem':>7s} {'s/p':>6s} | {'gf23 fund.':>10s} {'redeem':>7s} {'s/p':>6s} | gf23 - gs189 (fund.)")
for ts in map(int, sys.argv[1:]):
    a = find(H / "yb-btc-sim/scans/opt_cma/results/walkforward-gs189", ts)
    b = find(H / "yb-dd/scans/opt_cma/results/walkforward-gf23", ts)
    if not a or not b:
        print(datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d"), "missing", a, b); continue
    fa, ma, ga = val(a); fb, mb, gb = val(b)
    print(f"{datetime.fromtimestamp(ts, timezone.utc):%Y-%m-%d}   | {fa / f0 - 1:+11.2%} {ma / f0 - 1:+7.2%} {ga:6.3f} | {fb / f0 - 1:+10.2%} {mb / f0 - 1:+7.2%} {gb:6.3f} | {fb / fa - 1:+.2%}")
