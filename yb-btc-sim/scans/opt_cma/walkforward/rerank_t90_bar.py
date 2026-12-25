import json, sys
from pathlib import Path
import numpy as np
R = Path.home() / "generator_for_yb_simulations/yb-btc-sim"
sys.path[:0] = [str(R / "scans/opt_cma"), str(R / "scans/lib")]
import optimize as O
for lab, d in (("H1 2021", "walkforward-g3v189y21/yield-exp-y21g/gq-2021-01"), ("H2 2023", "walkforward-g3v189y23/yield-exp-y23g/gq-2023-07")):
    d = R / "scans/opt_cma/results" / d
    rows = [l for l in (d / "pick.txt").read_text().splitlines()[2:] if l.strip()]
    names = [("-> " if l.startswith("->") else "   ") + l[3:22].strip() for l in rows]
    n = len(json.loads((d / "gen.json").read_text())["candidates"])
    A, T, e = O.summarise(d / "eval", list(range(6001, 10001)), n, 1, 273.0, keys=("pool_harvest_share",))
    t9 = np.where(e["wiped"][:, :, 0] > 0, 1.0, np.minimum(np.where(np.isfinite(e["yb_trd_tail90_min"][:, :, 0]), np.maximum(e["yb_trd_tail90_min"][:, :, 0], 0), 0), 1.0))
    print(f"== {lab}: candidate, q83.3(T90), P(T90>=3%), P(T90>=5%), score at the 5% bar, score at the 3% bar")
    v5 = O.yield_values(e, T, O.parse_yield("gm60_adj:qcon:3:0.05:0.01:0:0:0:0")); v3 = O.yield_values(e, T, O.parse_yield("gm60_adj:qcon:3:0.03:0.01:0:0:0:0"))
    for c in range(n):
        print(f"   {names[c]:24s} {np.percentile(t9[:, c], 500 / 6):6.2%} {(t9[:, c] >= .03).mean():6.1%} {(t9[:, c] >= .05).mean():6.1%}  {v5[c]:+7.2%} {v3[c]:+7.2%}")
    print(f"   choice at 5%: {names[int(np.argmax(v5[:-2]))].strip()} | at 3% (finalists only): {names[int(np.argmax(v3[:-2]))].strip()}, incl. G and live: {names[int(np.argmax(v3))].strip()}")
