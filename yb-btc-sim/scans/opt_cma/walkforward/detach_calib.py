import json, sys
from pathlib import Path
import numpy as np
sys.path[:0] = [".", "walkforward", "../lib"]
import optimize as O
# (rerank dir, run, the switch date, the real trigger day counted from the switch)
cases = [("rerank-stop", "m10", "2021-10-05", 9), ("rerank-a", "m14", "2022-01-19", 9), ("rerank-stop", "m16", "2022-03-07", 12),
         ("rerank-a", "m22", "2022-10-09", 100), ("rerank-a", "m24", "2023-03-16", 9), ("rerank-a", "m26", "2023-06-04", 22)]
print(f"{'decision':16s} | {'forecast: detach by day 30':>26s} {'by 90':>6s} {'within 182':>10s} {'median day':>10s} | {'real day':>8s} {'forecast P(by then)':>19s}")
for sub, n, sw, real in cases:
    out = Path("results") / sub / f"wf-gb189-fit-2020-01-{n}"
    g = json.loads((out / "gen.json").read_text()); O.WF.update(g["wf"])
    ids = sorted(int(p.stem) for p in (out / "eval").glob("[0-9]*.npz"))
    _, T, ext = O.summarise(out / "eval", ids, len(g["candidates"]), 1, O.days_of("wf"), keys=())
    d, k = ext["yb_stop_day"][:, 0, 0].astype(float), ext["yb_stop_kind"][:, 0, 0].astype(float)
    t = np.where(k == 1, d - 8, np.inf)  # the trigger day on each path (the life ends 8 days after it)
    med = np.median(t)
    print(f"{n} {sw:11s} | {np.mean(t <= 30)*100:25.0f}% {np.mean(t <= 90)*100:5.0f}% {np.mean(np.isfinite(t))*100:9.0f}% "
          f"{(f'{med:.0f}' if np.isfinite(med) else '> 182'):>10s} | {real:8d} {np.mean(t <= real)*100:18.0f}%")
