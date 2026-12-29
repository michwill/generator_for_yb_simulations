"""chain_daily.py's JSON for an event-driven chain still running: daily rows along the settings in force (each day from
the highest-numbered monitor run that has it), from the first decision to the last day available."""
import json, sys, re, glob
from pathlib import Path
tag, out, lab = sys.argv[1], sys.argv[2], sys.argv[3]
R = Path(sys.argv[4]) if len(sys.argv) > 4 else Path.home() / "generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results"
OUT = R / f"walkforward{tag}"
sys.path[:0] = [str(R.parent)]
from space import run_candidate, use_bounds
def row(f):
    d = json.loads(Path(f).read_text()); h, y = d["historical_state"], d["yb_state"]
    ps, p = float(h["price_scale"]) / 1e18, float(h["last_prices"]) / 1e18
    D, ts_ = float(h["D"]) / 1e18, float(h["total_supply"]) / 1e18
    b = [float(x) / 1e18 for x in h["balances"]]
    sh = float(y["collateral"]) / ts_
    return ps, p, (D * sh - float(y["debt"])) / ps, ((b[0] + b[1] * p) * sh - float(y["debt"])) / p
mons = {}
for f in glob.glob(str(OUT / f"mon-{lab}-i*" / "dumps" / "0000-*.json")):
    k = int(re.search(r"-i(\d+)/dumps", f).group(1)); t = int(Path(f).stem.split("-")[1])
    if t not in mons or k > mons[t][0]:
        mons[t] = (k, f)
runs = [f"wf{tag}-fit-{lab}"] + sorted((q.name for q in R.glob(f"wf{tag}-fit-{lab}-m*") if (q / "chosen.json").exists()),
                                       key=lambda x: int(x.split("-m")[-1]))
segs = []
for i, run in enumerate(runs):
    cfg = json.loads((R / run / "config.json").read_text()); use_bounds(cfg.get("bounds", ""))
    p = run_candidate(cfg, json.loads((R / run / "chosen.json").read_text()))
    ob = cfg["yield_obj"].split(":")
    segs.append({"lab": lab, "name": lab if i == 0 else f"m{i}", "t0": int(cfg["wf"]["T0"]), "detached": ob[1] == "pcongd" or float(ob[5]) == 0,
                 "A": p["pool.A"], "fee": p["policy_params.0"], "rpf": p["pool.reserved_profit_fraction"], "storm": p.get("pool.hot_rpf")})
# the last day covered by the segment in force: the monitor of the latest segment that has a real run behind it
last = max(t for t, (k, f) in mons.items() if k <= len(segs) - 1)
t_cut = int(sys.argv[5]) if len(sys.argv) > 5 else last
for i, s in enumerate(segs):
    s["t1"] = segs[i + 1]["t0"] if i + 1 < len(segs) else t_cut
rows = []
for t in sorted(mons):
    if t > t_cut:
        break
    k, f = mons[t]
    if k > len(segs) - 1:
        continue
    rows.append([t, *row(f), k])
json.dump({"tag": tag, "rows": rows, "segments": segs}, open(out, "w"))
print(f"{len(rows)} days, {len(segs)} segments, to {rows[-1][0]}")
