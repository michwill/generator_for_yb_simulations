"""A re-decision's real segment replayed from the chain's state at its switch, three ways: as the chain ran it, with
A held at the previous pick's A (no ramp, the rest of the new settings), and with the previous settings kept. Run from
the chain's tree with WF_TAG set to a new tag (its own results folder), --local. Daily gaps and the segment's metrics."""
import json, sys
from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
sys.path[:0] = [str(Path.cwd()), str(Path.cwd().parent), str(Path.cwd().parent.parent / "lib")]
import walkforward as W
lab = sys.argv[1]
base, m = lab.rsplit("-m", 1); m = int(m)
COUT = W.RES / "walkforward-gs189"
t_s = int(json.loads((W.RES / f"wf-gs189-fit-{lab}" / "wf.json").read_text())["T0"])
nxt = W.RES / f"wf-gs189-fit-{base}-m{m + 1}" / "wf.json"
t_n = int(json.loads(nxt.read_text())["T0"]) if nxt.exists() else int(sys.argv[2])
state = COUT / f"wf-real-{base}-s{m - 1}" / "dumps" / f"0000-{t_s + 60}.json"
new, _ = W.candidate(f"wf-gs189-fit-{lab}")
old, _ = W.candidate(f"wf-gs189-fit-{base}" + (f"-m{m - 1}" if m > 1 else ""))
noramp = dict(new); noramp["pool.A"] = old["pool.A"]
a = Namespace(hosts="", procs=4, workers=8, local=True)
day = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d")  # noqa: E731
print(f"{lab}: {day(t_s)} -> {day(t_n)} from the chain's state; A old {old['pool.A']:.0f} -> new {new['pool.A']:.0f}")
res = {}
for name, c in (("as the chain ran it", new), ("no ramp (A kept)", noramp), ("previous settings kept", old)):
    days = W.monitor(f"{lab}-{name.split()[0]}{name.split()[1][:4]}", t_s, t_n, c, state, a)
    z = np.load(W.OUT / f"mon-{lab}-{name.split()[0]}{name.split()[1][:4]}" / "eval" / "0000.npz")
    res[name] = ({k: float(np.ravel(z[k])[0]) for k in ("yb_apy", "yb_trd_max", "yb_trd_final", "yb_pressure_frac_avg", "yb_releverage_trades")},
                 [(day(t), g) for t, g, _ in days])
print(f"{'':24s} {'APY':>8s} {'peak TRD':>8s} {'end TRD':>8s} {'pressure':>8s} {'relev.':>7s}")
for name, (r, _) in res.items():
    print(f"{name:24s} {r['yb_apy']:8.1%} {r['yb_trd_max']:8.1%} {r['yb_trd_final']:8.1%} {r['yb_pressure_frac_avg']:8.1%} {r['yb_releverage_trades']:7.0f}")
print("daily gap (scale / price - 1):", " | ".join(res.keys()))
gs = [v[1] for v in res.values()]
for k in range(0, len(gs[0]), 3):
    print(f"  {gs[0][k][0]}  " + "  ".join(f"{g[k][1]:+7.1%}" for g in gs))
