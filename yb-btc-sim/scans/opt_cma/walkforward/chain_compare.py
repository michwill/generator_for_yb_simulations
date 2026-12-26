"""The gq3 chain against M (-m189) and G (-g3), per half-year: real APY, gm60, peak / end TRD, scale/price at the end,
peg pressure, A, fee, EMAs; totals at fundamental value and market value (fundamental x (1 - TRD) at the end)."""
import glob, json
from pathlib import Path
import numpy as np
R = Path.home() / "generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results"
CH = [("gq3", R / "walkforward-gq3189"), ("M", R / "walkforward-m189"), ("G", R / "walkforward-g3")]
LABS = [f"{y}-{m}" for y in range(2020, 2027) for m in ("01", "07")]
def get(d, lab):
    f = d / f"wf-real-{lab}/eval/0000.npz"
    if not f.exists(): return None
    z = np.load(f); v = lambda k: float(np.ravel(z[k])[0]) if k in z.files else float("nan")
    g = json.loads((d / f"wf-real-{lab}/gen.json").read_text()); x = g["candidates"][0]
    fs = sorted(glob.glob(str(d / f"wf-real-{lab}/dumps/0000-*.json")), key=lambda s: int(s.split("-")[-1].split(".")[0]))
    sp = float("nan")
    if fs:
        h = json.load(open(fs[-1]))["historical_state"]; sp = float(h["price_scale"]) / float(h["last_prices"])
    return dict(apy=v("yb_apy"), gm=v("yb_apy_gm60"), lose=v("yb_apy_gm60_floor_share"), peak=v("yb_trd_max"), end=max(v("yb_trd_final"), 0), sp=sp,
                pr=max(v("yb_pressure_frac_avg"), 0), days=g["wf"]["H"] / 24, A=x["pool.A"], fee=x["policy_params.0"] * 1e4,
                e1=x.get("policy_params.4", 7200) / 3600, e2=x.get("policy_params.5", 18000) / 3600)
print(f"{'':8s} | {'gq3 chain: APY  gm60  lose  peak   end  sc/px  peg':54s} {'A':>6s} {'fee':>4s} {'EMAs':>10s} | {'M: APY   peak   end sc/px':26s} | {'G: APY  end':12s}")
tot = {n: [1.0, 0.0] for n, _ in CH}
for lab in LABS:
    r = {n: get(d, lab) for n, d in CH}; q = r["gq3"]
    if q is None: continue
    s = (f"{lab} | {q['apy']:6.1%} {q['gm']:6.1%} {q['lose']:4.0%} {q['peak']:5.1%} {q['end']:5.1%} {q['sp']:5.2f} {0.2 * q['pr']:4.1%} "
         f"{q['A']:6.0f} {q['fee']:4.0f} {q['e1']:4.1f}/{q['e2']:4.1f}h | ")
    m = r["M"]; s += f"{m['apy']:6.1%} {m['peak']:5.1%} {m['end']:5.1%} {m['sp']:5.2f} | " if m else " " * 29 + "| "
    g = r["G"]; s += f"{g['apy']:6.1%} {g['end']:5.1%}" if g else ""
    print(s)
    for n, _ in CH:
        if r[n]:
            tot[n][0] *= (1 + r[n]["apy"]) ** (r[n]["days"] / 365); tot[n][1] = r[n]["end"]
for n, d in CH:
    f, e = tot[n]; print(f"{n:4s} compounded at fundamental value {f - 1:+7.1%}; last end TRD {e:5.1%}; at market value at the end {f * (1 - e) - 1:+7.1%}")
