import json, sys
from pathlib import Path
import numpy as np
sys.path[:0] = [".", "walkforward", "../lib"]
import optimize as O
run = sys.argv[1]; names = sys.argv[2:]
out = Path("results/rerank-stop") / run
g = json.loads((out / "gen.json").read_text()); O.WF.update(g["wf"])
ids = sorted(int(p.stem) for p in (out / "eval").glob("[0-9]*.npz"))
_, T, ext = O.summarise(out / "eval", ids, len(g["candidates"]), 1, O.days_of("wf"), keys=("pool_harvest_share",))
txt = (out / "rerank.txt").read_text().splitlines()[2:]
lab = {}
# candidate order in gen.json: pick, 10 search, no-don, rpf .3, rpf .5, hold
order = ["chain's pick"] + [f"s{i}" for i in range(10)] + ["pick, no donation", "pick, no donation, RPF 0.3", "pick, no donation, RPF 0.5", "hold"]
for nm in names:
    c = order.index(nm)
    e = {k: v[:, c:c + 1] for k, v in ext.items()}
    col = lambda k: e[k][:, :, 0].astype(float)
    pr = np.where(np.isfinite(col("yb_pressure_frac_avg")) & (col("yb_pressure_frac_avg") >= 0), col("yb_pressure_frac_avg"), 0)
    d, gr = col("yb_stop_day"), col("yb_stop_growth")
    r = gr - 1 - 0.2 * pr * d / 365
    pooled = 365 * np.nansum(r) / np.nansum(d)
    b = np.expm1(np.log1p(np.maximum(r, -0.999999)) * 365 / np.maximum(d, 60))
    lo_new = np.nanpercentile(b, 100 / 6)
    a = col("yb_apy"); net = np.expm1(np.log1p(np.maximum(a, -0.999999)) - 0.2 * pr)
    lo_old = np.nanpercentile(net, 100 / 6)
    gm = col("yb_apy_gm60"); bo = np.where(gm >= 0, np.expm1(np.log1p(np.where(gm >= 0, gm, 0)) - 0.2 * pr), -1.0)
    g9 = col("yb_gap_tail90_min"); P = np.nanmean(1 / (1 + np.exp(-np.clip((np.minimum(np.where(g9 >= 0, g9, 1), 1) - 0.03) / 0.005, -60, 60))))
    pk = np.where(np.isfinite(col("yb_trd_max")), col("yb_trd_max"), 1.0)
    Pp = np.nanmean(1 / (1 + np.exp(-np.clip((pk - 0.40) / 0.01, -60, 60))))
    print(f"{nm:28s} yield old {np.nanmean(bo)*100:6.2f} new {pooled*100:6.2f} | floor old -{3*max(0,0.01-lo_old)*100:5.2f} (q16.7 {lo_old*100:6.2f}) "
          f"new -{3*max(0,0.01-lo_new)*100:5.2f} (q16.7 {lo_new*100:6.2f}) | not caught up -{2*P*100:5.2f} | peak -{2*max(0,Pp-0.1)*100:5.2f}")
