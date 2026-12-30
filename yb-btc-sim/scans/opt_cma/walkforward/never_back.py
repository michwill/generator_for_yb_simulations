import json, sys
from pathlib import Path
import numpy as np
sys.path[:0] = [".", "walkforward", "../lib"]
import optimize as O
order = ["chain's pick"] + [f"s{i}" for i in range(10)] + ["pick, no donation", "pick, no donation, RPF 0.3", "pick, no donation, RPF 0.5", "hold"]
for run in sys.argv[1:]:
    out = Path("results/rerank-stop") / run
    g = json.loads((out / "gen.json").read_text()); O.WF.update(g["wf"])
    ids = sorted(int(p.stem) for p in (out / "eval").glob("[0-9]*.npz"))
    _, T, ext = O.summarise(out / "eval", ids, len(g["candidates"]), 1, O.days_of("wf"), keys=())
    print(f"== {run}")
    print(f"{'candidate':12s} {'group':16s} {'paths':>6s} | {'days 5%+ off':>12s} {'all days off':>12s} | {'closest m6-9':>12s} {'price above':>11s} | {'reached on day':>14s}")
    for nm, lab in (("chain's pick", "chase"), ("hold", "hold")):
        c = order.index(nm)
        col = lambda k: ext[k][:, c, 0].astype(float)
        g9, d, k, sh = col("yb_gap_tail90_min"), col("yb_stop_day"), col("yb_stop_kind"), col("yb_detached_share")
        gt, lt = col("yb_gap_tail90_avg"), col("yb_lag_tail90_avg")
        ok = np.isfinite(g9) & (g9 >= 0)
        reached = k == 1
        for grp, m in (("never reached", ~reached & ok), ("reached", reached & ok)):
            if m.sum() == 0:
                continue
            up = np.mean(lt[m] > 0.5 * gt[m])  # the price above the scale over months 6-9 (a rally the scale trails)
            print(f"{lab:12s} {grp:16s} {m.mean()*100:5.1f}% | {np.median(sh[m])*100:11.0f}% {np.mean(sh[m] >= 0.99)*100:11.0f}% | "
                  f"{np.median(g9[m])*100:11.1f}% {up*100:10.0f}% | " + (f"{np.median(d[m] - 8):13.0f}" if grp == "reached" else ""))
        nb = ~reached & ok
        q = np.percentile(sh[nb], [10, 25, 50]) * 100
        print(f"{'':12s} never reached: days 5%+ off, 10th/25th/50th pct {q[0]:.0f}/{q[1]:.0f}/{q[2]:.0f}%; closest in months 6-9 "
              f"under 5% on {np.mean(g9[nb] < 0.05)*100:.0f}%, under 10% on {np.mean(g9[nb] < 0.10)*100:.0f}%")
