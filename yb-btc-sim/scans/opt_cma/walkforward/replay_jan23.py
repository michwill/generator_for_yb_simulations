"""Why did -gt23's Jan 1 2023 pick lag the January rally that -gs189's followed? (user, 2026-12-30). From the same
state (-gt23's first monitor run: -gs189's end-2022 state), January 2023 on the real tape with -gt23's pick, one
setting at a time replaced by -gs189's, and -gs189's pick itself; the daily gap and the fundamental value per unit.

  python walkforward/replay_jan23.py <gt23 walkforward dir> <gs189 results dir>   (run from scans/opt_cma)"""
import json
import subprocess
import sys
from pathlib import Path

V = Path("/tmp/yb-sim-phil-michwill/janrep")
if sys.argv[1] == "run":  # run <gen.json> <label>
    sys.path[:0] = [".", "../lib"]
    import evaluate as E
    lab = sys.argv[3]
    sys.argv = ["evaluate.py", "--gen", sys.argv[2], "--ids", "0", "--out", str(V / lab / "eval"), "--procs", "1", "--workers", "8"]
    E.main()
    sys.exit(0)
sys.path[:0] = [".", "walkforward"]
from space import run_candidate, use_bounds  # noqa: E402
W, GS = Path(sys.argv[1]), Path(sys.argv[2])
g0 = json.loads((W / "mon-2023-01-i0" / "gen.json").read_text())
gt = g0["candidates"][0]
cfg = json.loads((GS / "wf-gs189-fit-2023-01" / "config.json").read_text())
use_bounds(cfg.get("bounds", ""))
gs = {**gt, **run_candidate(cfg, json.loads((GS / "wf-gs189-fit-2023-01" / "chosen.json").read_text()))}
t_end = 1675209600  # Feb 1 2023
days = list(range(int(g0["wf"]["T0"]) + 86400, t_end, 86400))
variants = {"gt23 pick": gt, "A 99,360 (no ramp down)": {**gt, "pool.A": gs["pool.A"]},
            "trend gate 0.0012": {**gt, "policy_params.6": gs["policy_params.6"]},
            "RPF 0.31 / 0.91": {**gt, "pool.reserved_profit_fraction": gs["pool.reserved_profit_fraction"], "pool.hot_rpf": gs["pool.hot_rpf"]},
            "gs189 pick": gs}
if len(sys.argv) > 3 and sys.argv[3] == "combo":  # A and RPF together, then with the storm threshold / trend gate
    ar = {"pool.A": gs["pool.A"], "pool.reserved_profit_fraction": gs["pool.reserved_profit_fraction"], "pool.hot_rpf": gs["pool.hot_rpf"]}
    variants = {"A + RPF": {**gt, **ar}, "A + RPF + storm threshold": {**gt, **ar, "pool.regime_hot": gs["pool.regime_hot"]},
                "A + RPF + trend gate": {**gt, **ar, "policy_params.6": gs["policy_params.6"]},
                "A 60k + RPF + threshold": {**gt, "pool.reserved_profit_fraction": gs["pool.reserved_profit_fraction"],
                                            "pool.hot_rpf": gs["pool.hot_rpf"], "pool.regime_hot": gs["pool.regime_hot"]},
                "gs189 pick at A 60k": {**gs, "pool.A": gt["pool.A"]}}
if len(sys.argv) > 3 and sys.argv[3] == "more":  # the next suspects (the first round left all three single swaps lagging)
    variants = {"donation 3.23%": {**gt, "pool.donation_apy": gs["pool.donation_apy"]},
                "capture 0.20": {**gt, "policy_params.1": gs["policy_params.1"]},
                "slow EMA 1378 s": {**gt, "policy_params.5": gs["policy_params.5"]},
                "donation + capture": {**gt, "pool.donation_apy": gs["pool.donation_apy"], "policy_params.1": gs["policy_params.1"]},
                "gs189 pick, donation 0.92%": {**gs, "pool.donation_apy": gt["pool.donation_apy"]},
                "gs189 pick, capture 0.58": {**gs, "policy_params.1": gt["policy_params.1"]}}
rows = {}
for i, (name, c) in enumerate(variants.items()):
    lab = f"v{i}"
    g = json.loads(json.dumps(g0))
    g["candidates"] = [c]
    g["wf"].update(H=(t_end - int(g["wf"]["T0"])) // 3600, dump_ts=days, dump_dir=str(V / lab / "dumps"))
    (V / lab).mkdir(parents=True, exist_ok=True)
    (V / lab / "gen.json").write_text(json.dumps(g))
    r = subprocess.run([sys.executable, __file__, "run", str(V / lab / "gen.json"), lab], capture_output=True, text=True)
    if r.returncode:
        print(name, "FAILED", r.stderr[-800:])
        continue
    out = []
    for t in days:
        d = json.loads((V / lab / "dumps" / f"0000-{t}.json").read_text())
        h, y = d["historical_state"], d["yb_state"]
        ps, p = float(h["price_scale"]) / 1e18, float(h["last_prices"]) / 1e18
        sh = float(y["collateral"]) / float(h["total_supply"])
        out.append((ps / p - 1, (float(h["D"]) / 1e18 * sh - float(y["debt"]) / 1e18) / ps))
    rows[name] = out
pick_days = [11, 13, 15, 17, 19, 21, 24, 28]
print(f"{'variant':26s} " + " ".join(f"Jan {d + 2:2d}" for d in pick_days) + "  | fundamental Jan 2 - Jan 29")
for name, out in rows.items():
    print(f"{name:26s} " + " ".join(f"{100 * out[d][0]:+6.1f}" for d in pick_days) + f"  | {100 * (out[27][1] / out[0][1] - 1):+.2f}%")
