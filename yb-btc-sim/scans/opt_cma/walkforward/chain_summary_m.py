"""The M chain (-m189) per half-year: real outcome and end state, against the -g3 G chain (v17) and live."""
import glob, json
from pathlib import Path
import numpy as np
R = Path.home() / "generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results"
M, G3 = R / "walkforward-m189", R / "walkforward-g3"
v = lambda z, k: float(np.ravel(z[k])[0]) if k in z.files else float("nan")
cm = cg = cl = 1.0
print(f"{'':7s} {'APY':>7s} {'net':>7s} {'wk':>6s} {'peak':>6s} {'end':>6s} {'gm60':>6s} {'60d<=0':>6s} {'press':>6s} {'debt':>5s} {'scale/price':>11s} | "
      f"{'A':>7s} {'fee':>4s} capt  EMAs      rally  RPF/storm relev | {'G (g3)':>7s} {'end':>5s} | {'live':>7s} {'end':>5s}")
for f in sorted(glob.glob(str(M / "wf-real-*/eval/0000.npz"))):
    lab = f.split("wf-real-")[1][:7]; z = np.load(f); d = M / f"wf-real-{lab}"
    h = json.load(open(sorted(glob.glob(str(d / "dumps/0000-*.json")))[-1]))["historical_state"]
    x = json.load(open(d / "gen.json"))["candidates"][0]
    apy, pr = v(z, "yb_apy"), max(v(z, "yb_pressure_frac_avg"), 0)
    net = np.expm1(np.log1p(apy) - 0.2 * pr); cm *= (1 + apy) ** 0.5
    s = (f"{lab} {apy:7.2%} {net:7.2%} {v(z, 'yb_trd_max_7d'):6.2%} {v(z, 'yb_trd_max'):6.2%} {v(z, 'yb_trd_final'):6.2%} {v(z, 'yb_apy_gm60'):6.2%}"
         f" {v(z, 'yb_apy_gm60_floor_share'):6.0%} {pr:6.2%} {v(z, 'yb_debt_ratio_max'):5.3f} {float(h['price_scale']) / float(h['last_prices']):11.3f} | "
         f"{x['pool.A']:7.0f} {x['policy_params.0'] * 1e4:3.0f}b {x['policy_params.1']:4.2f} {x.get('policy_params.4', 7200) / 3600:4.1f}/{x.get('policy_params.5', 18000) / 3600:4.1f}h "
         f"{x.get('pool.hold_up', 0):6.1%} {x.get('pool.reserved_profit_fraction', 0.45):.2f}/{x.get('pool.hot_rpf', 0):.2f} {x.get('pool.run.yb_releverage_fee', 0.018):5.2%} | ")
    g = G3 / f"wf-real-{lab}/eval/0000.npz"
    if g.exists():
        zg = np.load(g); cg *= (1 + v(zg, "yb_apy")) ** 0.5; s += f"{v(zg, 'yb_apy'):7.2%} {v(zg, 'yb_trd_final'):5.1%} | "
    l = M / f"live-real-{lab}/eval/0000.npz"
    if l.exists():
        zl = np.load(l); cl *= (1 + v(zl, "yb_apy")) ** 0.5; s += f"{v(zl, 'yb_apy'):7.2%} {v(zl, 'yb_trd_final'):5.1%}"
    print(s)
print(f"compounded at fundamental value: M {cm - 1:+.1%}, G (g3, same half-years) {cg - 1:+.1%}, live {cl - 1:+.1%}")
for d in sorted(R.glob("wf-m189-fit-*")):
    p = d / "pick.txt"
    if p.exists() and p.stat().st_size:
        print("\n".join(p.read_text().splitlines()[:1] + [l[:175] for l in p.read_text().splitlines()[1:]]))
