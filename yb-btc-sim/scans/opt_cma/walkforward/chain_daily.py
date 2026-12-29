"""A re-decision chain's whole run as daily rows along the settings in force: time, BTC price, price_scale, the YB
position's equity per unit at fundamental value (the pool at price_scale: D) and at the market (balances at the price),
both in BTC, the segment and its settings; plus a check of the daily fundamental growth against each half-year's yb_apy."""
import json, sys
from pathlib import Path
import numpy as np
tag = sys.argv[1]
# argv[3]: the results folder (default the main tree's); argv[4]: the first half-year to include (default all)
R = Path(sys.argv[3]) if len(sys.argv) > 3 else Path.home() / "generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results"
FIRST = sys.argv[4] if len(sys.argv) > 4 else ""
OUT = R / f"walkforward{tag}"
sys.path[:0] = [str(R.parent)]  # the tree the results come from (its space.py)
from space import run_candidate, use_bounds
labs = [f"{y}-{m}" for y in range(2020, 2027) for m in ("01", "07")]
def row(f):
    d = json.loads(f.read_text()); h, y = d["historical_state"], d["yb_state"]
    ps, p = float(h["price_scale"]) / 1e18, float(h["last_prices"]) / 1e18
    D, ts_ = float(h["D"]) / 1e18, float(h["total_supply"]) / 1e18
    b = [float(x) / 1e18 for x in h["balances"]]
    share = float(y["collateral"]) / ts_ if ts_ > 0 else 0.0
    debt = float(y["debt"])
    ef, em = D * share - debt, (b[0] + b[1] * p) * share - debt
    return ps, p, ef / ps, em / p
rows, segs_out, checks = [], [], []
for lab in labs:
    if FIRST and lab < FIRST:
        continue
    fin = OUT / f"wf-real-{lab}"
    if not (fin / "eval" / "0000.npz").exists():
        continue
    runs = [f"wf{tag}-fit-{lab}"] + sorted((q.name for q in R.glob(f"wf{tag}-fit-{lab}-m*")), key=lambda x: int(x.split("-m")[-1]))
    fw = json.loads((fin / "gen.json").read_text())["wf"]
    t_end = int(fw["T0"]) + int(fw["H"]) * 3600
    segs = []
    for i, run in enumerate(runs):
        cfg = json.loads((R / run / "config.json").read_text()); use_bounds(cfg.get("bounds", ""))
        p = run_candidate(cfg, json.loads((R / run / "chosen.json").read_text()))
        segs.append({"lab": lab, "name": lab if i == 0 else f"m{i}", "t0": int(cfg["wf"]["T0"]),
                     "detached": float(cfg["yield_obj"].split(":")[5]) == 0 if cfg["yield_obj"].split(":")[1].startswith("pcong") else False,
                     "A": p["pool.A"], "fee": p["policy_params.0"], "rpf": p["pool.reserved_profit_fraction"], "storm": p.get("pool.hot_rpf")})
    for i, s in enumerate(segs):
        s["t1"] = segs[i + 1]["t0"] if i + 1 < len(segs) else t_end
        for f in sorted((OUT / f"mon-{lab}-i{i}" / "dumps").glob("0000-*.json")):
            ts = int(f.stem.split("-")[1])
            if s["t0"] < ts <= s["t1"] or (i == len(segs) - 1 and ts <= s["t1"] and ts > s["t0"]):
                rows.append([ts, *row(f), len(segs_out) + i])
    segs_out += segs
    # check: the fundamental growth over the half-year from the start and end states vs the segments' yb_apy
    first = sorted((OUT / f"mon-{lab}-i0" / "dumps").glob("0000-*.json"))[0]
    endf = sorted((fin / "dumps").glob("0000-*.json"))[-1]
    a0, a1 = row(first)[2], row(endf)[2]
    le = 0.0
    for sd in sorted(OUT.glob(f"wf-real-{lab}-s*"), key=lambda q: int(q.name.split("-s")[-1])) + [fin]:
        w = json.loads((sd / "gen.json").read_text())["wf"]
        le += np.log1p(float(np.ravel(np.load(sd / "eval" / "0000.npz")["yb_apy"])[0])) * int(w["H"]) * 3600 / (365 * 86400)
    t_first = int(first.stem.split("-")[1])
    checks.append((lab, a1 / a0 - 1, np.expm1(le), (t_first - segs[0]["t0"]) / 86400))
rows.sort()
json.dump({"tag": tag, "rows": rows, "segments": segs_out}, open(sys.argv[2], "w"))
print(f"{len(rows)} daily rows, {len(segs_out)} segments")
print("half-year: fundamental growth from the daily states (first snapshot is day 1) vs the chain's yb_apy chained")
for lab, g, e, d0 in checks:
    print(f"  {lab}: states {g:+7.2%}   yb_apy {e:+7.2%}")
