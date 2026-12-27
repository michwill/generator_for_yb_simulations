"""Calibrate the stay-attached term: a fit's pick finalists and live (its pick/gen.json) on some of its pick paths with
the detach-day evaluator (evaluate.py imported, the new fields requested in this process only; run on this host), then
per candidate the share of paths whose re-decision trigger fires within X days, alongside the G90 stranding share."""
import json, sys
from pathlib import Path
import numpy as np
NEW = str(Path.home() / "generator_for_yb_simulations/yb-btc-sim/build-detach/curve-fx-arb-harness/build/report-lean-detach/arb_evaluator_f64")
R = Path("results")
run, ids, procs = sys.argv[1], sys.argv[2], int(sys.argv[3])
V = Path("/tmp/yb-sim-phil-michwill/ddcal") / run
if not (V / "done").exists():
    sys.path[:0] = [".", "../lib"]
    import evaluate as E
    E.OPT_METRICS += ["yb_detach_day", "yb_detached_share"]
    g = json.loads((R / run / "pick" / "gen.json").read_text())
    g["wf"]["evaluator"] = NEW
    V.mkdir(parents=True, exist_ok=True)
    (V / "gen.json").write_text(json.dumps(g))
    sys.argv = ["evaluate.py", "--gen", str(V / "gen.json"), "--ids", ids, "--out", str(V / "eval"), "--procs", str(procs), "--workers", "8"]
    E.main()
    (V / "done").write_text("ok")
rows = [l for l in (R / run / "pick.txt").read_text().splitlines()[2:] if l.strip()]
names = [("-> " if l.startswith("->") else "   ") + l[3:].split(" (search")[0].split()[0] for l in rows]
cands = json.loads((V / "gen.json").read_text())["candidates"]
fs = sorted((V / "eval").glob("[0-9]*.npz"))
L = {k: np.array([np.ravel(np.load(f)[k]).astype(float) for f in fs]) for k in ("yb_detach_day", "yb_detached_share", "yb_gap_tail90_min", "status", "yb_trd_max", "yb_debt_ratio_max", "yb_apy")}
print(f"{run}: {len(fs)} pick paths; trigger = scale 5%+ off at 3 day boundaries in a row, from day 7 (yb_detach_day)")
print(f"{'':10s} {'A':>6s} {'fee':>4s} {'RPF':>4s} {'storm':>5s} | {'P(trig<=30d)':>12s} {'<=60d':>6s} {'<=90d':>6s} {'ever':>6s} | {'days off':>8s} | {'P(G90>5%)':>9s}")
for j, n in enumerate(names):
    ok = (L["status"][:, j] <= 0) & (np.nan_to_num(L["yb_apy"][:, j], nan=99) < 10) & (np.nan_to_num(L["yb_trd_max"][:, j], nan=9) < 1) & (np.nan_to_num(L["yb_debt_ratio_max"][:, j], nan=9) < 0.56)
    dd = np.where(ok, L["yb_detach_day"][:, j], 0.0)
    trig = lambda x: np.mean((dd >= 0) & (dd <= x))  # noqa: E731
    c = cands[j]
    g = np.where(ok, np.nan_to_num(L["yb_gap_tail90_min"][:, j], nan=1.0), 1.0)
    print(f"{n:10s} {c.get('pool.A', 50000):6.0f} {c['policy_params.0'] * 1e4:4.0f} {c.get('pool.reserved_profit_fraction', np.nan):4.2f} "
          f"{c.get('pool.hot_rpf', np.nan):5.2f} | {trig(30):12.1%} {trig(60):6.1%} {trig(90):6.1%} {np.mean(dd >= 0):6.1%} | "
          f"{np.mean(np.where(ok, L['yb_detached_share'][:, j], 1.0)):8.1%} | {np.mean(g > 0.05):9.1%}")
