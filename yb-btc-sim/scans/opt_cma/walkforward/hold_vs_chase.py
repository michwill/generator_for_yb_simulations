import json, sys
from pathlib import Path
from datetime import datetime, timezone
OUT = Path.home() / "generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results/walkforward-gb189"
def row(f):
    d = json.loads(Path(f).read_text()); h, y = d["historical_state"], d["yb_state"]
    ps, p = float(h["price_scale"]) / 1e18, float(h["last_prices"]) / 1e18
    sh = float(y["collateral"]) / float(h["total_supply"])
    b = [float(x) / 1e18 for x in h["balances"]]
    ef = (float(h["D"]) / 1e18 * sh - float(y["debt"]) / 1e18) / ps
    em = ((b[0] + b[1] * p) * sh - float(y["debt"]) / 1e18) / p
    return ef, em, ps / p - 1
day = lambda s: int(datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp())
for name, hold_i, chase_i, t0, t1 in (("m9 catch-up, Aug 5 - Oct 5 2021", 8, 9, "2021-08-05", "2021-10-05"),
                                      ("m11 catch-up, Oct 23 - Dec 15 2021", 10, 11, "2021-10-23", "2021-12-15")):
    print(name)
    for lab, i in (("hold (the settings before)", hold_i), ("the chain's catch-up (chase)", chase_i)):
        d = OUT / f"mon-2020-01-i{i}" / "dumps"
        a, b = row(d / f"0000-{day(t0)}.json"), row(d / f"0000-{day(t1)}.json")
        mid = [row(f)[2] for f in sorted(d.glob("0000-*.json")) if day(t0) <= int(f.stem.split("-")[1]) <= day(t1)]
        print(f"  {lab:30s} fundamental {100*(b[0]/a[0]-1):+6.2f}%  redemption {100*(b[1]/a[1]-1):+6.2f}%  gap at the start {100*a[2]:+5.1f}% "
              f"end {100*b[2]:+5.1f}%  worst {100*min(mid):+5.1f}%")
