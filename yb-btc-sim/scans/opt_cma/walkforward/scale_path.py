# usage (on the cluster, from scans/opt_cma): scale_path.py <WF_TAG> <half-year> > x.json; then plot_scale_path.py x.json x.png
"""A re-decision chain's half-year as daily (time, BTC price, price_scale) along the settings actually in force (each
segment from its own monitor run), with each decision's switch, cut, objective type and settings; JSON to stdout."""
import json, sys
from pathlib import Path
R = Path.home() / "generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results"
tag, lab = sys.argv[1], sys.argv[2]
OUT = R / f"walkforward{tag}"
sys.path[:0] = [str(R.parent)]
from space import run_candidate, use_bounds
runs = [f"wf{tag}-fit-{lab}"] + sorted((p.name for p in R.glob(f"wf{tag}-fit-{lab}-m*")), key=lambda x: int(x.split("-m")[-1]))
segs = []
for i, run in enumerate(runs):
    cfg = json.loads((R / run / "config.json").read_text()); use_bounds(cfg.get("bounds", ""))
    p = run_candidate(cfg, json.loads((R / run / "chosen.json").read_text()))
    wf = cfg["wf"]
    det = float(cfg["yield_obj"].split(":")[5]) == 0
    segs.append({"name": lab if i == 0 else f"m{i}", "t0": int(wf["T0"]), "cut": int(wf.get("cut", wf["T0"])), "detached": det,
                 "A": p["pool.A"], "fee": p["policy_params.0"], "rpf": p["pool.reserved_profit_fraction"],
                 "storm": p.get("pool.hot_rpf"), "donation": p.get("pool.donation_apy")})
fin = json.loads((OUT / f"wf-real-{lab}" / "gen.json").read_text())["wf"]
t_end = int(fin["T0"]) + int(fin["H"]) * 3600
for i, s in enumerate(segs):
    s["t1"] = segs[i + 1]["t0"] if i + 1 < len(segs) else t_end
days = []
for i, s in enumerate(segs):
    d = OUT / f"mon-{lab}-i{i}" / "dumps"
    for f in sorted(d.glob("0000-*.json")):
        ts = int(f.stem.split("-")[1])
        if s["t0"] <= ts < s["t1"] or (i == 0 and ts < s["t1"]):
            h = json.loads(f.read_text())["historical_state"]
            days.append([ts, float(h["last_prices"]) / 1e18, float(h["price_scale"]) / 1e18, i])
for f in sorted((OUT / f"wf-real-{lab}" / "dumps").glob("0000-*.json")):  # the half-year's end state
    ts = int(f.stem.split("-")[1])
    if ts >= t_end:
        h = json.loads(f.read_text())["historical_state"]
        days.append([ts, float(h["last_prices"]) / 1e18, float(h["price_scale"]) / 1e18, len(segs) - 1])
print(json.dumps({"tag": tag, "lab": lab, "segments": segs, "days": days}))
