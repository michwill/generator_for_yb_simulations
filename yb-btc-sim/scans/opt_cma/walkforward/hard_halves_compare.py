import glob, json
from pathlib import Path
import numpy as np
R = Path.home() / "generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results"
def endstate(d):
    fs = sorted(glob.glob(str(d / "dumps/0000-*.json")))
    if not fs: return float("nan")
    h = json.load(open(fs[-1]))["historical_state"]; return float(h["price_scale"]) / float(h["last_prices"])
def realrow(f, j):
    z = np.load(f); v = lambda k: float(np.ravel(z[k])[j])
    return (f"{v('yb_apy'):7.1%} {v('yb_apy_gm60'):7.1%} {v('yb_apy_gm60_floor_share'):5.0%} {v('yb_trd_max_7d'):6.1%} {v('yb_trd_max'):6.1%} {v('yb_trd_final'):6.1%}")
for lab, tag, objs in (("H1 2021", "-g3v189y21", [("saturating per-path", "y21s", "mixt90s"), ("user multiplicative", "y21u", "mixumul"), ("user gm60 + quantiles", "y21g", "gq")]),
                       ("H2 2023", "-g3v189y23", [("saturating per-path", "y23s", "mixt90s"), ("user multiplicative", "y23u", "mixumul"), ("user gm60 + quantiles", "y23g", "gq")])):
    W = R / f"walkforward{tag}"; half = "2021-01" if "y21" in tag else "2023-07"
    print(f"== {lab}  {'':22s} {'APY':>7s} {'gm60':>7s} {'60d<0':>5s} {'wk':>6s} {'peak':>6s} {'end':>6s} {'scale/px':>8s} | A, fee, capture, EMAs, rally hold, RPF calm/storm")
    for name, p, o in objs:
        d = W / f"yield-exp-{p}" / f"{o}-{half}"; x = json.loads((d / "real/gen.json").read_text())["candidates"][0]
        print(f"   {name:30s} {realrow(d / 'real/eval/0000.npz', 0)} {endstate(d / 'real'):8.3f} | {x['pool.A']:6.0f} {x['policy_params.0'] * 1e4:4.0f} bp {x['policy_params.1']:.2f} "
              f"{x.get('policy_params.4', 7200) / 3600:4.1f}/{x.get('policy_params.5', 18000) / 3600:4.1f} h {x.get('pool.hold_up', .1):5.1%} {x.get('pool.reserved_profit_fraction', .45):.2f}/{x.get('pool.hot_rpf', 0):.2f}")
    for name, dd in (("G (reference, v18.9, A<=100k)", W / f"wf-real-{half}"), ("live", W / f"live-real-{half}")):
        x = json.loads((dd / "gen.json").read_text())["candidates"][0]
        print(f"   {name:30s} {realrow(dd / 'eval/0000.npz', 0)} {endstate(dd):8.3f} | {x['pool.A']:6.0f} {x['policy_params.0'] * 1e4:4.0f} bp {x['policy_params.1']:.2f} "
              f"{x.get('policy_params.4', 7200) / 3600:4.1f}/{x.get('policy_params.5', 18000) / 3600:4.1f} h {x.get('pool.hold_up', .1):5.1%} {x.get('pool.reserved_profit_fraction', .45):.2f}/{x.get('pool.hot_rpf', 0):.2f}")
    m = R / f"walkforward-m189/wf-real-{half}"
    print(f"   {'M chain (its own state)':30s} {realrow(m / 'eval/0000.npz', 0)} {endstate(m):8.3f}")
    print(f"   forecast bands (median [17-83]) -> real percentile:")
    for name, p, o in objs:
        d = W / f"yield-exp-{p}" / f"{o}-{half}"
        rows = [l for l in (d / "pick.txt").read_text().splitlines()[2:] if l.strip()]
        j = next(i for i, l in enumerate(rows) if l.startswith("->"))
        K = ("yb_apy", "yb_apy_gm60", "yb_trd_max", "yb_trd_tail90_min"); P = {k: [] for k in K}
        for f in sorted((d / "eval").glob("[0-9]*.npz")):
            z = np.load(f)
            for k in K: P[k].append(float(np.ravel(z[k])[j]))
        rz = np.load(d / "real/eval/0000.npz"); out = []
        for k in K[:3]:
            a = np.array(P[k]); a = a[np.isfinite(a)]; r = float(np.ravel(rz[k])[0])
            out.append(f"{k.replace('yb_', '').replace('apy_gm60', 'gm60')} {np.median(a):5.1%} [{np.percentile(a, 16.7):5.1%}, {np.percentile(a, 83.3):5.1%}] -> {r:5.1%} ({(a < r).mean() * 100:3.0f})")
        t = np.array(P["yb_trd_tail90_min"]); out.append(f"T90 q83 {np.percentile(t, 83.3):5.1%}, P(T90>=5%) {(t >= .05).mean():4.1%}")
        print(f"     {name:28s} " + " | ".join(out))
