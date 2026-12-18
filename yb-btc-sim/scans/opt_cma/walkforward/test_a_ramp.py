"""A ramps (patches/*-a-ramp.patch) on 60 real days of 2026: restart at day 30 from the checkpoint at A 50000 and ramp
to 25000 and to 100000 over 7 days, against the restart with A unchanged. Uses test_carry.py's set-up. Run: cd yb-btc-sim
&& SYNTH_SCRATCH=/dev/shm uv run python scans/opt_cma/walkforward/test_a_ramp.py"""
import json, os, sys
from pathlib import Path
sys.argv = ["x"]
os.environ.setdefault("CARRY_TEST_DIR", "/tmp/carrytest")
exec(open(Path(__file__).resolve().parent / "test_carry.py").read().split("end = big.end_time()")[0])
end = big.end_time()
a = run("A", big, lib.L, dumps=(T0 + 30 * D, end + 10))
st = json.loads((OUT / f"A/dump-{T0 + 30 * D}.json").read_text())
print("checkpoint A:", st.get("A"))
w2 = Window("t30b", T0 + 30 * D, 30 * 24)
b = run("B", w2, lib.L[30 * D:], state=OUT / f"A/dump-{T0 + 30 * D}.json", dumps=(end + 10,))
print("B  restart, A unchanged      :", b)
# the ramp: template A 25000 with ramp_from_A 50000 over 7 days
import evaluate as E2
orig = run.__code__
def run_ramp(name, win, S, state, A_new, ramp_s):
    import shutil, subprocess, numpy as np
    from windows import write_inputs
    work = OUT / name; shutil.rmtree(work, ignore_errors=True)
    tape, feed, tpl = write_inputs(win, S, work)
    t = json.loads(tpl.read_text()); pool = t["pools"][0]["pool"]
    s = json.loads(Path(state).read_text())
    pool["historical_state"] = s["historical_state"]; pool["yb_state"] = s["yb_state"]
    pool["start_timestamp"] = str(max(win.T0 - 5, s["historical_state"]["source_timestamp"]))
    pool["A"] = str(A_new); pool["ramp_from_A"] = s["A"]; pool["A_ramp_s"] = ramp_s
    pool["state_dump_ts"] = [win.T0 + 3 * D, end + 10]; pool["state_dump_path"] = str(work / "dump")
    tpl.write_text(json.dumps(t))
    cfg = work / "opt.toml"; cfg.write_text(E.config(win, tape, feed, tpl, name, 2))
    p = subprocess.run(FXOPT_CMD + ["run", str(cfg), "--output", str(work / "run")], capture_output=True, text=True)
    if p.returncode: print(p.stdout[-1500:], p.stderr[-2500:]); raise SystemExit(name + " failed")
    m = E.load_run(work / "run")
    out = {k: float(np.asarray(m[k]).ravel()[0]) for k in ("yb_apy", "yb_trd_max", "yb_trd_final", "yb_pressure_frac_avg", "n_rebalances")}
    mid = json.loads((work / f"dump-{win.T0 + 3 * D}.json").read_text()); fin = json.loads((work / f"dump-{end + 10}.json").read_text())
    return out, mid["A"], fin["A"], fin["historical_state"]["virtual_price"] / 1e18
for A_new in (25000, 100000):
    r, a_mid, a_end, vp = run_ramp(f"R{A_new}", w2, lib.L[30 * D:], OUT / f"A/dump-{T0 + 30 * D}.json", A_new, 7 * 86400)
    print(f"R  restart, A 50000 -> {A_new} over 7 d: {r}  A at day 3 {a_mid:.0f}, at the end {a_end:.0f}, end vp {vp:.6f}")
eb = json.loads((OUT / f"B/dump-{end + 10}.json").read_text())
print("B end vp", eb["historical_state"]["virtual_price"] / 1e18, "A", eb["A"])
