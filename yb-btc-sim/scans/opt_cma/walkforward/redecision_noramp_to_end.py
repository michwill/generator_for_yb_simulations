"""The March 2024 catch-up with A held (no ramp), kept from its switch to the half-year's end, vs the chain's actual
sequence over the same span (its segments s1.. and the final one), from the chain's state at the switch."""
import json, sys
from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
sys.path[:0] = [str(Path.cwd()), str(Path.cwd().parent), str(Path.cwd().parent.parent / "lib")]
import walkforward as W
lab, t_end = sys.argv[1], int(sys.argv[2])          # 2024-01-m1 1719792000
base, m = lab.rsplit("-m", 1); m = int(m)
COUT = W.RES / "walkforward-gs189"
t_s = int(json.loads((W.RES / f"wf-gs189-fit-{lab}" / "wf.json").read_text())["T0"])
state = COUT / f"wf-real-{base}-s{m - 1}" / "dumps" / f"0000-{t_s + 60}.json"
new, _ = W.candidate(f"wf-gs189-fit-{lab}")
old, _ = W.candidate(f"wf-gs189-fit-{base}" + (f"-m{m - 1}" if m > 1 else ""))
noramp = dict(new); noramp["pool.A"] = old["pool.A"]
a = Namespace(hosts="", procs=4, workers=8, local=True)
day = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d")  # noqa: E731
days = W.monitor(f"{lab}-norampext", t_s, t_end, noramp, state, a)
z = np.load(W.OUT / f"mon-{lab}-norampext" / "eval" / "0000.npz")
r = {k: float(np.ravel(z[k])[0]) for k in ("yb_apy", "yb_trd_max", "yb_trd_final", "yb_pressure_frac_avg")}
yrs = (t_end - t_s) / (365 * 86400)
le = lp = 0.0
segs = sorted(COUT.glob(f"wf-real-{base}-s*"), key=lambda p: int(p.name.split("-s")[-1]))[m:] + [COUT / f"wf-real-{base}"]
for s in segs:
    w = json.loads((s / "gen.json").read_text())["wf"]; d = int(w["H"]) * 3600 / (365 * 86400)
    zz = np.load(s / "eval" / "0000.npz")
    le += np.log1p(float(np.ravel(zz["yb_apy"])[0])) * d; lp += 0.2 * max(float(np.ravel(zz["yb_pressure_frac_avg"])[0]), 0) * d
zend = np.load(COUT / f"wf-real-{base}" / "eval" / "0000.npz")
print(f"{lab}: {day(t_s)} -> {day(t_end)} ({yrs * 365:.0f} days) from the chain's state")
print(f"  catch-up settings, A held at {old['pool.A']:.0f}, no further re-decisions: earning {np.expm1(np.log1p(r['yb_apy']) * yrs):+.2%} "
      f"(APY {r['yb_apy']:.1%}), peg {np.expm1(0.2 * r['yb_pressure_frac_avg'] * yrs):.2%}, peak TRD {r['yb_trd_max']:.1%}, end TRD {r['yb_trd_final']:.1%}")
print(f"  the chain (ramp to {new['pool.A']:.0f}, then re-decisions): earning {np.expm1(le):+.2%}, peg {np.expm1(lp):.2%}, end TRD "
      f"{float(np.ravel(zend['yb_trd_final'])[0]):.1%}")
print("  daily gap with A held (every 9 days):", "  ".join(f"{day(t)} {g:+.1%}" for t, g, _ in days[::9]))
