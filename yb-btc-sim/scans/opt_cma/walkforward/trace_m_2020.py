"""Hourly price, price_scale and TRD along the real H1 2020 (fresh pools from 2020-01-01) for the M chain's pick (-m189),
-g3's G pick and live: how deep and how long the March crash took each (trace_g3_2026.py's recipe)."""
import json, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
R = Path.home() / "generator_for_yb_simulations/yb-btc-sim"
sys.path[:0] = [str(R / "scans/opt_cma"), str(R / "scans/lib"), str(R / "scans/opt_cma/walkforward")]
import evaluate as E
from runner import FXOPT_CMD, evaluator_wrapper
RES = R / "scans/opt_cma/results"
OUT = Path("/tmp/yb-sim-phil-michwill/trace-m189-2020-01"); OUT.mkdir(parents=True, exist_ok=True)
KEYS = ("t", "token0", "token1", "total_supply", "price_scale", "p_cex", "yb_debt", "yb_collateral_lp",
        "yb_lt_stable_balance", "yb_growth_par", "yb_initialized", "yb_par_valid")
res = {}
for who, gp in (("M", RES / "walkforward-m189/wf-real-2020-01/gen.json"), ("G", RES / "walkforward-g3/wf-real-2020-01/gen.json"),
                ("live", RES / "walkforward-m189/live-real-2020-01/gen.json")):
    g = json.loads(gp.read_text()); wf = {k: v for k, v in g["wf"].items() if k not in ("dump_ts", "dump_dir")}
    cand = g["candidates"][0]
    E.GEN.clear(); E.GEN.update({"source": "wf", "wf": wf, "candidates": [cand], "fees": []})
    E.POLICY, E.WRAPPER = E.policy_of([cand]), evaluator_wrapper(Path(wf["evaluator"]))
    import wf_paths; wf_paths.prepare(wf)
    work = OUT / f"work-{who}"; subprocess.run(["rm", "-rf", str(work)], check=True); work.mkdir(parents=True)
    win, tape, feed, template = E.build_inputs(0, work / "inputs")
    cfg = work / "run.toml"; cfg.write_text(E.config(win, tape, feed, template, f"trace-{who}", 2))
    subprocess.run(FXOPT_CMD + ["run", str(cfg), "--output", str(work / "run")], check=True, capture_output=True)
    subprocess.run(FXOPT_CMD + ["shiftclick", str(work / "run"), "--ordinal", "0", "--output", str(work / "trace"),
                                "--trace-interval", "100"], check=True, capture_output=True)
    rows = json.loads(next((work / "trace").rglob("*.trace.json")).read_text())
    a = {k: np.array([r[k] for r in rows], dtype=float) for k in KEYS}
    ok = (a["yb_initialized"] > 0) & (a["yb_par_valid"] > 0); a = {k: v[ok] for k, v in a.items()}
    px = a["p_cex"]
    redeem = (a["yb_collateral_lp"] * (a["token0"] + px * a["token1"]) / a["total_supply"] - a["yb_debt"] + a["yb_lt_stable_balance"]) / px
    ratio = redeem / a["yb_growth_par"]
    res[who] = {"t": a["t"], "price": px, "scale": a["price_scale"], "trd": 1 - ratio / ratio[0]}
    np.savez_compressed(OUT / f"{who}.npz", **res[who])
    subprocess.run(["rm", "-rf", str(work)], check=True)
d = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%b %d %H:%M")
WH = ("M", "G", "live")
print(f"{'UTC':12s} {'price':>7s} | " + " | ".join(f"{w}: {'scale':>7s} {'TRD':>6s}" for w in WH))
pts = [int(datetime(2020, 2, 15, tzinfo=timezone.utc).timestamp()), int(datetime(2020, 3, 1, tzinfo=timezone.utc).timestamp())]
pts += [int(datetime(2020, 3, dd, h, tzinfo=timezone.utc).timestamp()) for dd in range(8, 32) for h in ((0, 12) if 11 <= dd <= 14 else (0,))]
pts += [int(datetime(2020, m, dd, tzinfo=timezone.utc).timestamp()) for m, dd in ((4, 3), (4, 7), (4, 10), (4, 15), (4, 20), (4, 25), (5, 1), (5, 10), (5, 20), (6, 1), (6, 15), (6, 30))]
for t in pts:
    row = []
    for w in WH:
        r = res[w]; k = min(int(np.searchsorted(r["t"], t)), len(r["t"]) - 1); row.append((r["price"][k], r["scale"][k], r["trd"][k]))
    print(f"{d(t):12s} {row[0][0]:7,.0f} | " + " | ".join(f"{w}: {x[1]:7,.0f} {x[2]:6.2%}" for w, x in zip(WH, row)))
for w in WH:
    r = res[w]; k = int(np.argmax(r["trd"])); s = f"{w}: peak {r['trd'][k]:.2%} at {d(r['t'][k])} (price {r['price'][k]:,.0f}, scale {r['scale'][k]:,.0f})"
    t10 = r["t"][np.nonzero(r["trd"] >= 0.10)[0]]
    if len(t10): s += f"; first >= 10% {d(t10[0])}"
    for x in (0.10, 0.05, 0.02, 0.01):
        after = np.nonzero(r["trd"][k:] < x)[0]
        s += f"; back < {x:.0%} {d(r['t'][k + after[0]]) if len(after) else 'never'}"
    print(s)
