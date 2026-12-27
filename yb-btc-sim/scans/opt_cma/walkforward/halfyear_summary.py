# usage: halfyear_summary.py <WF_TAG, e.g. -gs189> <half-year, e.g. 2020-01> (on the cluster, from scans/opt_cma)
"""A half-year of a re-decision chain: each decision's settings and forecast (its pick on the pick paths: objective,
APY, gm60 less peg, P(G90 > 3% / 5%), peak q90) and its real segment (APY, peak and end TRD, peg pressure), the
chained total, and live's half-year."""
import json, sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
R = Path.home() / "generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results"
tag, lab = sys.argv[1], sys.argv[2]
OUT = R / f"walkforward{tag}"
sys.path[:0] = [str(R.parent)]
from space import run_candidate, use_bounds
runs = [f"wf{tag}-fit-{lab}"] + sorted((p.name for p in R.glob(f"wf{tag}-fit-{lab}-m*")), key=lambda x: int(x.split("-m")[-1]))
segs = [OUT / f"wf-real-{lab}-s{i}" for i in range(len(runs) - 1)] + [OUT / f"wf-real-{lab}"]
day = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%b %d")  # noqa: E731
print("wiped (the objective's rule) counted at -100% APY, peak 100%, not caught up; P>x: no day within x July-September")
print(f"{'decision':9s} {'objective':>9s} {'A':>6s} {'fee':>4s} {'RPF':>4s} {'storm':>5s} {'don%':>5s} | {'fc obj':>7s} {'APY':>6s} "
      f"{'gm60-peg':>8s} {'P>3%':>5s} {'P>5%':>5s} {'pk q90':>6s} | {'segment':15s} {'APY':>7s} {'pk TRD':>6s} {'end TRD':>7s} {'press':>5s}")
logg = 0.0
for i, (run, seg) in enumerate(zip(runs, segs)):
    cfg = json.loads((R / run / "config.json").read_text()); use_bounds(cfg.get("bounds", ""))
    p = run_candidate(cfg, json.loads((R / run / "chosen.json").read_text()))
    rows = [l for l in (R / run / "pick.txt").read_text().splitlines()[2:] if l.strip()]
    j = next(k for k, l in enumerate(rows) if l.startswith("->"))
    K = ("yb_gap_tail90_min", "yb_trd_max", "yb_apy", "yb_apy_gm60", "yb_pressure_frac_avg", "status", "yb_debt_ratio_max")
    P = {k: [] for k in K}
    for f in sorted((R / run / "pick" / "eval").glob("[0-9]*.npz")):
        z = np.load(f)
        for k in K:
            P[k].append(float(np.ravel(z[k])[j]))
    P = {k: np.array(v) for k, v in P.items()}
    ok = ((P["status"] <= 0) & (np.nan_to_num(P["yb_apy"], nan=99) < 10) & (np.nan_to_num(P["yb_trd_max"], nan=9) < 1)
          & (np.nan_to_num(P["yb_debt_ratio_max"], nan=9) < 0.56))  # the objective's wiped rule
    g = np.where(ok, np.nan_to_num(P["yb_gap_tail90_min"], nan=1.0), 1.0)
    pr = np.where(P["yb_pressure_frac_avg"] >= 0, P["yb_pressure_frac_avg"], 0.0)
    gm = np.where(ok, np.expm1(np.log1p(np.maximum(P["yb_apy_gm60"], -0.999)) - 0.2 * pr), -1.0)
    pk = np.where(ok, np.minimum(np.nan_to_num(P["yb_trd_max"], nan=1.0), 1.0), 1.0)
    obj = cfg["yield_obj"].split(":")
    kind = "detached" if float(obj[5]) == 0 else "attached"
    fo = float(rows[j][3:].split(")")[1].split()[0].rstrip("%")) / 100
    z = np.load(seg / "eval" / "0000.npz")
    w = json.loads((seg / "gen.json").read_text())["wf"]
    t0, t1 = int(w["T0"]), int(w["T0"]) + int(w["H"]) * 3600
    a = float(np.ravel(z["yb_apy"])[0])
    logg += np.log1p(a) * (t1 - t0) / (365 * 86400)
    name = lab if i == 0 else f"m{i}"
    print(f"{name:9s} {kind:>9s} {p['pool.A']:6.0f} {p['policy_params.0'] * 1e4:4.0f} {p['pool.reserved_profit_fraction']:4.2f} "
          f"{p.get('pool.hot_rpf', np.nan):5.2f} {p.get('pool.donation_apy', np.nan) * 100:5.2f} | {fo:7.1%} "
          f"wiped {np.mean(~ok):4.1%} "
          f"{np.mean(np.where(ok, P['yb_apy'], -1)):6.1%} {np.mean(gm):8.1%} {np.mean(g > 0.03):5.1%} {np.mean(g > 0.05):5.1%} "
          f"{np.percentile(pk, 90):6.1%} | {day(t0) + ' - ' + day(t1):15s} {a:7.1%} {float(np.ravel(z['yb_trd_max'])[0]):6.1%} "
          f"{float(np.ravel(z['yb_trd_final'])[0]):7.1%} {float(np.ravel(z['yb_pressure_frac_avg'])[0]):5.1%}")
tot = np.expm1(logg)
zl = np.load(OUT / f"live-real-{lab}" / "eval" / "0000.npz")
print(f"chained over the half-year: {tot:+.2%} (annualised {np.expm1(logg * 365 / 182):.1%}; the segments' APYs taken as "
      f"compound annual rates); live's settings: APY {float(np.ravel(zl['yb_apy'])[0]):.1%}, peak TRD "
      f"{float(np.ravel(zl['yb_trd_max'])[0]):.1%}, end TRD {float(np.ravel(zl['yb_trd_final'])[0]):.1%}")
