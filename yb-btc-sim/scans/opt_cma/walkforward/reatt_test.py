"""Test the stay-attached objective (pg5s) on one re-attachment decision of the -gs189 chain, from a separate code
copy (yb-dd), on this host only: the decision re-run with the chain's own vote-state paths, then its pick on the real
tape from the chain's state at the switch to a later date (daily snapshots), beside the chain's own pick."""
import json, sys, os
from argparse import Namespace
from pathlib import Path
import numpy as np
lab, t_end_real, until = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])   # e.g. 2023-01-m5 1688169600 1704067200
sys.path[:0] = [str(Path.cwd()), str(Path.cwd().parent), str(Path.cwd().parent.parent / "lib")]
import walkforward as W
CH = Path.home() / "generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results"
COUT = CH / "walkforward-gs189"
src = json.loads((CH / f"wf-gs189-fit-{lab}" / "wf.json").read_text())
t_d, t_s = int(src["cut"]), int(src["T0"])
base, m = lab.rsplit("-m", 1)
prev = f"wf-gs189-fit-{base}" + (f"-m{int(m) - 1}" if int(m) > 1 else "")
W.OUT.mkdir(parents=True, exist_ok=True)
v = W.OUT / f"vote-{lab}"
if not v.exists():
    v.symlink_to(COUT / f"vote-{lab}")
a = Namespace(hosts="", procs=int(os.environ.get("TEST_PROCS", "32")), workers=int(os.environ.get("TEST_WORKERS", "4")),
              local=True, gens=int(os.environ.get("TEST_GENS", "60")), search_ids=os.environ.get("TEST_SEARCH", "1-600"),
              val_ids=os.environ.get("TEST_VAL", "6001-7000"))
env = {"SCAN_END": "1205", "SCAN_ORACLE": "binance"}
# the previous pick's A (the ramp's start), from the chain's own pick
import space
cfg = json.loads((CH / prev / "config.json").read_text()); space.use_bounds(cfg.get("bounds", ""))
a_prev = float(space.run_candidate(cfg, json.loads((CH / prev / "chosen.json").read_text()))["pool.A"])
OBJ = os.environ.get("TEST_OBJ", "pg5s")
print(f"{lab}: cut {t_d}, switch {t_s}, half-year end {t_end_real}; previous A {a_prev:.0f}; objective {OBJ} "
      f"{W.OBJ_SPECS[OBJ]}; window {'%d days from the switch' % (W.MID_FIT_S // 86400) if W.MID_FIT_S else 'to the half-year end + 90 days'}", flush=True)
run = W.fit(lab, t_s, a, env, None, a_prev, mid={"cut": t_d, "t_end": t_end_real, "obj": W.OBJ_SPECS[OBJ]})
cand, _ = W.candidate(run)
print("pick:", {k: round(float(cand[k]), 4) for k in ("pool.A", "policy_params.0", "pool.reserved_profit_fraction", "pool.hot_rpf", "pool.donation_apy") if k in cand}, flush=True)
seg = sorted(COUT.glob(f"wf-real-{base}-s*"), key=lambda p: int(p.name.split("-s")[-1]))[int(m) - 1]
state = seg / "dumps" / f"0000-{t_s + 60}.json"
days = W.monitor(f"{lab}-{OBJ}", t_s, until, cand, state, a)
print("real tape from the switch (this pick kept): day, BTC, scale/price - 1", flush=True)
for ts, g, f in days[::3]:
    h = json.loads(f.read_text())["historical_state"]
    print(f"  {W.datetime.fromtimestamp(ts, W.timezone.utc):%Y-%m-%d} BTC {float(h['last_prices']) / 1e18:8.0f} {g:+.1%}")
for name, d in ((f"{OBJ} pick", W.OUT / f"mon-{lab}-{OBJ}"), ("chain's pick", COUT / f"mon-{base}-i{int(m)}")):
    z = np.load(d / "eval" / "0000.npz")
    print(name, {k: round(float(np.ravel(z[k])[0]), 4) for k in ("yb_apy", "yb_trd_max", "yb_trd_final", "yb_pressure_frac_avg") if k in z.files}, flush=True)
