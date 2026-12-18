"""The state carry (patches/harness-yb-state-carry.patch) on 60 real days of 2026 from 1 March, the g43c0 setting
with the donation at exactly 0: (A) uninterrupted with checkpoints at the start, day 30 and the end; (C) restored
from the start checkpoint into the same window: must equal A exactly; (B) restored at day 30: ends within ~0.3% of
A (the research driver's memory restarts). Run: cd yb-btc-sim && SYNTH_SCRATCH=/dev/shm uv run python
scans/opt_cma/walkforward/test_carry.py (local, the 2026 kline cache)."""
import json, os, shutil, subprocess, sys
from pathlib import Path
import numpy as np
os.environ.setdefault("SCAN_WINDOW", "y2026"); os.environ.setdefault("SCAN_F4", "v15")
R = Path("/mnt/data/sessions/generator_for_yb_simulations/yb-btc-sim")
sys.path[:0] = [str(R / "scans/opt_cma"), str(R / "scans/lib"), str(R / "synth")]
import evaluate as E
import pps_trace as PT
from windows import Window, Library, write_inputs
from runner import EVALUATOR, FXOPT_CMD, evaluator_wrapper
OUT = Path(os.environ.get("CARRY_TEST_DIR", "/tmp/carrytest"))
cand, _ = PT.candidates("minhold-soft-mix-y2026-v15-f25s-live", "chosen")[1]
cand = {**cand, "pool.hold_enable": 1.0}
print("donation keys:", {k: v for k, v in cand.items() if "donation" in k})
cand = {k: (0.0 if k in ("pool.donation_apy",) else v) for k, v in cand.items()}
E.GEN.update({"source": "f4", "candidates": [cand], "fees": []}); E.POLICY = None; E.WRAPPER = evaluator_wrapper(EVALUATOR)
T0, D = 1772323200, 86400
big = Window("t60", T0, 60 * 24); lib = Library.load(big)

def run(name, win, S, state=None, dumps=()):
    work = OUT / name; shutil.rmtree(work, ignore_errors=True)
    tape, feed, tpl = write_inputs(win, S, work)
    t = json.loads(tpl.read_text()); pool = t["pools"][0]["pool"]
    if state:
        st = json.loads(Path(state).read_text())
        pool["historical_state"] = st["historical_state"]; pool["yb_state"] = st["yb_state"]
        pool["start_timestamp"] = str(max(win.T0 - 5, st["historical_state"]["source_timestamp"]))
        pool["initial_donation_days"] = 0  # the checkpoint holds the seed donation already
    if dumps:
        pool["state_dump_ts"] = list(dumps); pool["state_dump_path"] = str(work / "dump")
    tpl.write_text(json.dumps(t))
    cfg = work / "opt.toml"; cfg.write_text(E.config(win, tape, feed, tpl, name, 2))
    p = subprocess.run(FXOPT_CMD + ["run", str(cfg), "--output", str(work / "run")], capture_output=True, text=True)
    if p.returncode: print(p.stdout[-2000:], p.stderr[-3000:]); raise SystemExit(name + " failed")
    m = E.load_run(work / "run")
    return {k: float(np.asarray(m[k]).ravel()[0]) for k in ("yb_apy", "yb_trd_max", "yb_trd_final", "yb_pressure_frac_avg", "n_rebalances")}

end = big.end_time()
a = run("A", big, lib.L, dumps=(T0, T0 + 30 * D, end + 10))
print("A (60 d, uninterrupted):", a)
first = sorted(OUT.glob("A/dump-*.json"))
print("dumps:", [f.name for f in first])
# 1. exactness: restore the state at the first event into the same window
c = run("C", big, lib.L, state=OUT / f"A/dump-{T0}.json", dumps=(T0, T0 + 3600, end + 10))
a1 = run("A1", big, lib.L, dumps=(T0, T0 + 3600))
for t in (T0, T0 + 3600):
    x, y = json.loads((OUT / f"A1/dump-{t}.json").read_text()), json.loads((OUT / f"C/dump-{t}.json").read_text())
    dh = {k: (x["historical_state"][k], y["historical_state"][k]) for k in x["historical_state"] if x["historical_state"][k] != y["historical_state"][k]}
    dy = {k: (x["yb_state"][k], y["yb_state"][k]) for k in x["yb_state"] if x["yb_state"][k] != y["yb_state"][k]}
    print("at", t - T0, "s: fresh vs restored differ in", dh, dy)
print("C (restored at the start):", c)
ea, ec = json.loads((OUT / f"A/dump-{end + 10}.json").read_text()), json.loads((OUT / f"C/dump-{end + 10}.json").read_text())
diff = {k: (ea["historical_state"][k], ec["historical_state"][k]) for k in ("virtual_price", "xcp_profit", "price_scale", "D") if ea["historical_state"][k] != ec["historical_state"][k]}
print("end-state differences A vs C:", diff or "none", {k: (ea["yb_state"][k], ec["yb_state"][k]) for k in ("collateral", "debt", "stable_balance") if ea["yb_state"][k] != ec["yb_state"][k]} or "none")
# 2. continuity: restart on day 30
w2 = Window("t30b", T0 + 30 * D, 30 * 24)
b = run("B", w2, lib.L[30 * D:], state=OUT / f"A/dump-{T0 + 30 * D}.json", dumps=(end + 10,))
print("B (days 31-60 from the day-30 state):", b)
eb = json.loads((OUT / f"B/dump-{end + 10}.json").read_text())
for k in ("virtual_price", "xcp_profit", "price_scale", "total_supply"):
    print(f"  {k}: A {ea['historical_state'][k]:.6e}  B {eb['historical_state'][k]:.6e}  rel {eb['historical_state'][k] / ea['historical_state'][k] - 1:+.2e}")
for k in ("collateral", "debt", "stable_balance", "minted", "redeemed"):
    print(f"  yb {k}: A {ea['yb_state'][k]:.6e}  B {eb['yb_state'][k]:.6e}  rel {eb['yb_state'][k] / max(ea['yb_state'][k], 1e-300) - 1:+.2e}")
