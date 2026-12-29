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
roots = [("gs189", R0 / "walkforward-gs189"), ("ga189", R0 / "walkforward-ga189"), ("gb189", R0 / "walkforward-gb189")]
print("headroom = virtual_price / lp_xcp_profit - 1: profit the pool can spend on re-pegs before touching the LP floor")
print(f"{'date':6s} | " + " | ".join(f"{n:>6s} headroom  vp     floor  s/p" for n, _ in roots))
for ts in map(int, sys.argv[1:]):
    cells = []
    for n, r in roots:
        f = find(r, ts)
        if not f:
            cells.append(f"{n:>6s} {'-':>8s}"); continue
        h = json.loads(Path(f).read_text())["historical_state"]
        vp, lp = float(h["virtual_price"]) / 1e18, float(h["lp_xcp_profit"]) / 1e18
        cells.append(f"{'':>6s} {vp / lp - 1:+8.3%} {vp:.4f} {lp:.4f} {float(h['price_scale']) / float(h['last_prices']):.3f}")
    print(f"{datetime.fromtimestamp(ts, timezone.utc):%m-%d} | " + " | ".join(cells))
