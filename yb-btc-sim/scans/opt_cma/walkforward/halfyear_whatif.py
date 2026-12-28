"""A whole half-year replayed from the chain's state at its start with fixed settings (no re-decisions): given picks
(fit dirs) and one variant (a pick with one key changed); daily gaps, how often the trigger rule would fire, and the
half-year's metrics, beside the chain's own result."""
import json, sys
from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
sys.path[:0] = [str(Path.cwd()), str(Path.cwd().parent), str(Path.cwd().parent.parent / "lib")]
import walkforward as W
lab, prev_lab, t_end = sys.argv[1], sys.argv[2], int(sys.argv[3])   # 2024-01 2023-07 1719792000
COUT = W.RES / "walkforward-gs189"
t0 = int(json.loads((COUT / f"wf-real-{lab}-s0" / "gen.json").read_text())["wf"]["T0"]) if (COUT / f"wf-real-{lab}-s0").exists() else None
D = dict(W.decisions("2020-01", "2026-07")); t0 = D[lab]
state = COUT / f"wf-real-{prev_lab}" / "dumps" / f"0000-{t0 + 60}.json"
jan, _ = W.candidate(f"wf-gs189-fit-{lab}")
h2, _ = W.candidate(sys.argv[4])                        # e.g. wf-gs189-fit-2024-07
low = dict(jan); low["pool.reserved_profit_fraction"] = h2["pool.reserved_profit_fraction"]
a = Namespace(hosts="", procs=4, workers=8, local=True)
day = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%m-%d")  # noqa: E731
cases = [(f"{sys.argv[4].split('fit-')[1]} pick held", "h2", h2), (f"{lab} pick, calm RPF {h2['pool.reserved_profit_fraction']:.2f}", "low", low),
         (f"{lab} pick held (no switch)", "jan", jan)]
rows, gaps = [], []
for name, tag, c in cases:
    days = W.monitor(f"{lab}-whatif-{tag}", t0, t_end, c, state, a)
    z = np.load(W.OUT / f"mon-{lab}-whatif-{tag}" / "eval" / "0000.npz")
    r = {k: float(np.ravel(z[k])[0]) for k in ("yb_apy", "yb_trd_max", "yb_trd_final", "yb_pressure_frac_avg")}
    run, first, off = 0, None, 0
    for t, g, _ in days:
        if (t - t0) // 86400 < 7:
            continue
        off += abs(g) >= 0.05
        run = run + 1 if abs(g) >= 0.05 else 0
        if run >= 3 and first is None:
            first = day(t)
    rows.append((name, c, r, first, off, len(days)))
    gaps.append([(day(t), g) for t, g, _ in days])
print(f"{lab}: {day(t0)} -> {day(t_end)} from the chain's state, settings held (no re-decisions)")
print(f"{'':34s} {'A':>6s} {'fee':>4s} {'RPF':>9s} | {'APY':>7s} {'peak TRD':>8s} {'end TRD':>7s} {'press':>6s} | first trigger, days 5%+ off")
for name, c, r, first, off, n in rows:
    print(f"{name:34s} {c['pool.A']:6.0f} {c['policy_params.0'] * 1e4:4.0f} {c['pool.reserved_profit_fraction']:.2f}/{c.get('pool.hot_rpf', np.nan):.2f} | "
          f"{r['yb_apy']:7.1%} {r['yb_trd_max']:8.1%} {r['yb_trd_final']:7.1%} {r['yb_pressure_frac_avg']:6.1%} | {first or 'none':>6s}, {off}/{n}")
print("daily gap every 10 days:", " | ".join(n for n, *_ in rows))
for k in range(0, len(gaps[0]), 10):
    print(f"  {gaps[0][k][0]}  " + "  ".join(f"{g[k][1]:+7.1%}" for g in gaps))
