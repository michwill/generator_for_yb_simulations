import os, sys
from pathlib import Path
os.environ.update(WF_RECHECK="5:30", WF_REATTACH="0.02", WF_INTERVENE="0.05:3:99:8", WF_DELAY_FROM="2023-01-01:1",
                  WF_FORCE_DAYS="91", WF_MID_FIT_DAYS="91", WF_FIT_DAYS="91", WF_TAPE_END="1719792000",
                  WF_OBJECTIVE="pg5b", WF_OBJECTIVE_MID="pg3d-l05", WF_TAG="-mocktest")
sys.path[:0] = [sys.argv[1]]
import walkforward as W
print("RECHECK", W.RECHECK, "MID_OBJ", W.MID_OBJ)
D = 86400
T0 = 1688169600  # 2023-07-01
# scenario per segment: a function gap(day) for the segment in force; the chain: start detached (side -1)
plan = {0: lambda d: -0.10, 1: lambda d: -0.08, 2: lambda d: -0.06 if d < 20 else -0.01, 3: lambda d: 0.0}
state = {"seg": 0}
def monitor(tag, t0, t_end, cand, st, a):
    k = state["seg"]; f = plan.get(k, lambda d: 0.0)
    return [(t0 + d * D, f(d), Path(f"/x/{tag}-{d}")) for d in range(1, 400) if t0 + d * D < t_end]
def live_trigger(days, t0, t_end, side, lab):
    # catch-up: back within 2% three days in a row; regular: 5%+ off three days in a row; from day 7, 15 days before the end
    run = 0
    for ts, g, f in days:
        if ts - t0 < 7 * D or ts > t_end - 15 * D: continue
        run = run + 1 if ((abs(g) <= 0.02) if side else (abs(g) >= 0.05)) else 0
        if run >= 3: return (ts, f, "attach", 0) if side else (ts, f, "detach", 1 if g > 0 else -1)
    return None
calls = []
def fit(lab, t, a, env, prev, A, mid=None, **kw):
    calls.append((lab, (t - T0) // D, mid["obj"] == W.MID_OBJ, mid["side"])); state["seg"] += 1; return lab
W.monitor, W.live_trigger, W.fit = monitor, live_trigger, fit
W.delay_run = lambda *x, **k: None
W.real_half = lambda *x, **k: (Path("/x/s"), None)
W.candidate = lambda run: ({"pool.A": 99000.0}, {})
W.log = lambda m: print("LOG", m)
W.event_chain("2023-07", T0, {"pool.A": 99000.0}, Path("/x/s0"), -1, None, {})
print(calls)
