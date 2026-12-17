"""How fast is a release without a ramp? (user question, 2026-12-17) g40c11 on the real Pyth tape to 2026-04-16 (run with
SCAN_WINDOW=2026 SCAN_END=0416 SCAN_ORACLE=pyth), traced every 5 block events: the April 14 release re-peg by re-peg.
Result: +4.5% of price_scale in 20 re-pegs over 12 minutes, one per block, each at most adjustment_step_max (0.29%)."""
import json, subprocess, sys, datetime as dt, numpy as np
from pathlib import Path
sys.path[:0] = ["scans/opt_cma", "scans/lib"]
import pps_trace as T
T.OUT = Path(__file__).resolve().parent / "release-steps"  # large: delete after
real_run = subprocess.run
def run(cmd, *a, **k):
    if cmd[:2] == ["rm", "-rf"] and "work-" in str(cmd[2]) and Path(cmd[2]).exists() and any(Path(cmd[2]).glob("trace-*")):
        return None
    if "shiftclick" in cmd:  # one row per 5 block events instead of one per 100
        cmd = [c if c != "100" else "5" for c in cmd]
    return real_run(cmd, *a, **k)
T.subprocess.run = run
f = T.simulate("minhold-mix-y2026-v14-f25w-live", "real", 0, "chosen")
w = next(T.OUT.glob("work-*"))
rows = json.loads(next((w / "trace-0").rglob("*.trace.json")).read_text())
t = np.array([r["t"] for r in rows]); ps = np.array([r["price_scale"] for r in rows]); po = np.array([r["price_oracle"] for r in rows])
nr = np.array([r["n_rebalances"] for r in rows]); pc = np.array([r["p_cex"] for r in rows])
print(len(rows), "trace rows; median spacing", np.median(np.diff(t)), "s")
dnr = np.diff(nr); dls = np.abs(np.diff(np.log(ps)))
one = (dnr == 1) & (dls > 0)
print(f"single re-pegs over the run: {one.sum()}; their size median {np.median(dls[one]):.3%}, p99 {np.percentile(dls[one], 99):.3%}, max {dls[one].max():.3%}")
t0 = int(dt.datetime(2026, 4, 14, 16, 30, tzinfo=dt.timezone.utc).timestamp()); t1 = t0 + 2 * 3600
m = (t >= t0) & (t < t1)
dps = np.diff(np.log(ps[m])); moved = np.flatnonzero(np.abs(dps) > 1e-9)
print(f"Apr 14 16:30-18:30: price_scale {ps[m][0]:,.0f} -> {ps[m][-1]:,.0f} ({ps[m][-1] / ps[m][0] - 1:+.2%}); price {pc[m][0]:,.0f} -> {pc[m][-1]:,.0f}")
print(f"   re-pegs (n_rebalances) {nr[m][-1] - nr[m][0]}; rows where the scale moved {len(moved)}; largest single move {np.abs(dps).max():.3%}")
if len(moved):
    tm = t[m][1:][moved]
    print(f"   first move {dt.datetime.fromtimestamp(tm[0], dt.timezone.utc):%H:%M:%S}, last {dt.datetime.fromtimestamp(tm[-1], dt.timezone.utc):%H:%M:%S} "
          f"({(tm[-1] - tm[0]) / 60:.1f} min); moves per minute while catching up {len(moved) / max((tm[-1] - tm[0]) / 60, 1e-9):.1f}")
    print("   the first 12 moves (per 5-block row):", " ".join(f"{x:+.2%}" for x in dps[moved][:12]))
    dn = np.diff(nr[m])[moved]
    print("   re-pegs in those rows:", " ".join(str(int(x)) for x in dn[:12]), f"; per re-peg {np.sum(np.abs(dps[moved])) / max(dn.sum(), 1):.3%} on average")
    gap = po[m] / ps[m] - 1
    print(f"   gap oracle/scale at the start {gap[0]:+.2%}, at the first move {gap[moved[0]]:+.2%}")
