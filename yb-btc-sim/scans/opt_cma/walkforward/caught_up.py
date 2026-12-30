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
    print(f"== {run} ({len(ids)} paths, window {O.days_of('wf'):.0f} days; G90 = months {(O.days_of('wf')-90)/30.4:.0f}-{O.days_of('wf')/30.4:.0f})")
    print(f"{'candidate':28s} {'G90>3%':>7s} | {'reached':>8s} {'by 30d':>6s} {'by 90d':>6s} {'median':>6s} | {'reached, G90>3%':>15s} {'never, G90>3%':>13s}")
    for nm in ("chain's pick", "pick, no donation", "pick, no donation, RPF 0.3", "hold"):
        c = order.index(nm)
        col = lambda k: ext[k][:, c, 0].astype(float)
        g9, d, k = col("yb_gap_tail90_min"), col("yb_stop_day"), col("yb_stop_kind")
        bad = ~(np.isfinite(g9) & (g9 >= 0)) | (g9 > 0.03)
        trig = k == 1
        dt = np.where(trig, d - 8, np.nan)  # the trigger day (the life ends 8 days after it)
        print(f"{nm:28s} {bad.mean()*100:6.1f}% | {trig.mean()*100:7.1f}% {np.mean(dt <= 30)*100:5.1f}% {np.mean(dt <= 90)*100:5.1f}% "
              f"{np.nanmedian(dt):5.0f}d | {np.mean(trig & bad)*100:14.1f}% {np.mean(~trig & bad)*100:12.1f}%")
