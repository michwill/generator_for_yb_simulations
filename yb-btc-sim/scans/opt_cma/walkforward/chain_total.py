"""A re-decision chain's whole run: per half-year the earning, peg expense and net over the half-year (segments time-
weighted), the re-decisions, the end scale/price and TRD, and live's settings on their own chain; totals."""
import json, sys
from pathlib import Path
import numpy as np
tag = sys.argv[1]
OUT = Path("results") / f"walkforward{tag}"
labs = [f"{y}-{m}" for y in range(2020, 2027) for m in ("01", "07")]
print(f"{'half':8s} {'re-dec':>6s} | {'earning':>8s} {'peg':>6s} {'net':>8s} | {'end scale/price':>15s} {'end TRD':>7s} | {'live APY':>8s} {'live end TRD':>12s}")
TE = TP = TD = 0.0; LE = 0.0
for lab in labs:
    fin = OUT / f"wf-real-{lab}"
    if not (fin / "eval" / "0000.npz").exists():
        continue
    segs = sorted(OUT.glob(f"wf-real-{lab}-s*"), key=lambda p: int(p.name.split("-s")[-1])) + [fin]
    le = lp = ld = 0.0
    for s in segs:
        w = json.loads((s / "gen.json").read_text())["wf"]; d = int(w["H"]) * 3600 / (365 * 86400)
        z = np.load(s / "eval" / "0000.npz")
        le += np.log1p(float(np.ravel(z["yb_apy"])[0])) * d; lp += 0.2 * max(float(np.ravel(z["yb_pressure_frac_avg"])[0]), 0) * d; ld += d
    z = np.load(fin / "eval" / "0000.npz")
    dumps = sorted((fin / "dumps").glob("0000-*.json"))
    h = json.loads(dumps[-1].read_text())["historical_state"]
    zl = np.load(OUT / f"live-real-{lab}" / "eval" / "0000.npz")
    la = float(np.ravel(zl["yb_apy"])[0])
    TE += le; TP += lp; TD += ld; LE += np.log1p(la) * ld
    print(f"{lab:8s} {len(segs) - 1:6d} | {np.expm1(le):+8.2%} {np.expm1(lp):6.2%} {np.expm1(le - lp):+8.2%} | {float(h['price_scale']) / float(h['last_prices']):15.3f} "
          f"{float(np.ravel(z['yb_trd_final'])[0]):7.1%} | {la:8.1%} {float(np.ravel(zl['yb_trd_final'])[0]):12.1%}")
print(f"total {TD * 365:.0f} days: earning {np.expm1(TE):+.1%} ({np.expm1(TE / TD):.1%}/yr), peg {np.expm1(TP):.1%} ({np.expm1(TP / TD):.2%}/yr), "
      f"net {np.expm1(TE - TP):+.1%} ({np.expm1((TE - TP) / TD):.1%}/yr); live at fundamental value {np.expm1(LE):+.1%} ({np.expm1(LE / TD):.1%}/yr)")
