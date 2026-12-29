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
roots = [("gs189", R0 / "walkforward-gs189"), ("gb189", R0 / "walkforward-gb189")]
dates = list(map(int, sys.argv[1:]))
V = {}
for n, r in roots:
    V[n] = [val(find(r, t)) if find(r, t) else None for t in dates]
fmt = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d")
print(f"{'period':25s} | " + " | ".join(f"{n:>6s}: fundamental (ann.)  redemption (ann.)" for n, _ in roots))
for i in range(1, len(dates)):
    yrs = (dates[i] - dates[i - 1]) / (365 * 86400)
    cells = []
    for n, _ in roots:
        a, b = V[n][i - 1], V[n][i]
        if not a or not b:
            cells.append(f"{n:>6s}: {'-':>30s}"); continue
        gf, gm = b[0] / a[0] - 1, b[1] / a[1] - 1
        cells.append(f"{'':>6s}  {gf:+7.2%} ({(1 + gf) ** (1 / yrs) - 1:+6.1%})  {gm:+7.2%} ({(1 + gm) ** (1 / yrs) - 1:+6.1%})")
    print(f"{fmt(dates[i - 1])} - {fmt(dates[i])} | " + " | ".join(cells))
for n, _ in roots:
    a, b = V[n][0], V[n][-1]
    yrs = (dates[-1] - dates[0]) / (365 * 86400)
    print(f"total {n}: fundamental {b[0] / a[0] - 1:+.2%} ({(b[0] / a[0]) ** (1 / yrs) - 1:+.1%}/yr), redemption {b[1] / a[1] - 1:+.2%}")
