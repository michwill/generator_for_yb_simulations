"""Hourly price, price_scale, pricePerShare and redemption value (BTC) along a walk-forward real half-year, for the
chain's pick and for live, each from its own carried state (fxopt shiftclick traces); prints them weekly.

    cd yb-btc-sim && SCAN_KLINES=$HOME/data/gena-native-ext SCAN_WINDOW=y2022 SCAN_END=1205 SCAN_F4=v17 \\
        .venv/bin/python scans/opt_cma/walkforward/wf_trace.py 2022-01 1640995200 1656633600 2021-07
    (decision label, half-year start and end, the previous decision's label); writes results/walkforward/trace-<label>/
"""
import glob, json, os, subprocess, sys
from pathlib import Path
import numpy as np
R = Path.home() / "generator_for_yb_simulations/yb-btc-sim"
sys.path[:0] = [str(R / "scans/opt_cma"), str(R / "scans/lib"), str(R / "scans/opt_cma/walkforward")]
import walkforward as W
import evaluate as E
from runner import EVALUATOR, FXOPT_CMD, evaluator_wrapper
lab, t0, t1 = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])  # decision label, half-year start / end
prev = sys.argv[4]  # the previous decision's label (its real run's end state)
pick, live = W.candidate(f"wf-fit-{lab}")
if os.environ.get("WF_TRACE_INCUMBENT") == "1":  # the previous decision's pick from the chain's state, in live's column
    live, _ = W.candidate(f"wf-fit-{prev}")
OUT = W.OUT / f"trace-{lab}"; OUT.mkdir(parents=True, exist_ok=True)
KEYS = ("t", "token0", "token1", "total_supply", "price_scale", "p_cex", "yb_debt", "yb_collateral_lp",
        "yb_lt_stable_balance", "yb_growth_par", "yb_initialized", "yb_par_valid", "vp_boosted", "lp_xcp_profit",
        "n_rebalances")
res = {}
for who, cand in (("wf", pick), ("live", live)):
    src_who = "wf" if os.environ.get("WF_TRACE_INCUMBENT") == "1" else who
    st = sorted(glob.glob(str(W.OUT / f"{src_who}-real-{prev}/dumps/0000-*.json")))[-1]
    wf_ = {"T0": t0, "H": (t1 - t0) // 3600, "state_file": st, "a_ramp_s": W.A_RAMP_S}
    if os.environ.get("WF_TRACE_FRESH") == "1":  # no carried state: a fresh pool at t0
        wf_ = {"T0": t0, "H": (t1 - t0) // 3600}
    E.GEN.clear(); E.GEN.update({"source": "wf", "wf": wf_,
                                 "candidates": [cand], "fees": []})
    E.POLICY, E.WRAPPER = None, evaluator_wrapper(EVALUATOR)
    work = OUT / f"work-{who}"; subprocess.run(["rm", "-rf", str(work)], check=True); work.mkdir(parents=True)
    win, tape, feed, template = E.build_inputs(0, work / "inputs")
    cfg = work / "run.toml"; cfg.write_text(E.config(win, tape, feed, template, f"trace-{who}", 2))
    subprocess.run(FXOPT_CMD + ["run", str(cfg), "--output", str(work / "run")], check=True, capture_output=True)
    subprocess.run(FXOPT_CMD + ["shiftclick", str(work / "run"), "--ordinal", "0", "--output", str(work / "trace"),
                                "--trace-interval", "100"], check=True, capture_output=True)
    rows = json.loads(next((work / "trace").rglob("*.trace.json")).read_text())
    a = {k: np.array([r[k] for r in rows], dtype=float) for k in KEYS}
    ok = (a["yb_initialized"] > 0) & (a["yb_par_valid"] > 0)
    a = {k: v[ok] for k, v in a.items()}
    h = np.unique(((a["t"] - t0) // 3600).astype(int), return_index=True)[1]
    px = a["p_cex"]
    redeem = (a["yb_collateral_lp"] * (a["token0"] + px * a["token1"]) / a["total_supply"] - a["yb_debt"] + a["yb_lt_stable_balance"]) / px
    pps = a["yb_growth_par"]
    res[who] = {"t": a["t"][h], "price": px[h], "scale": a["price_scale"][h], "trd": (1 - redeem / pps)[h], "pps": pps[h], "redeem": redeem[h],
                 "budget": (a["vp_boosted"] / a["lp_xcp_profit"] - 1)[h],
                 "nreb": a["n_rebalances"][h]}
    np.savez_compressed(OUT / f"{who}.npz", **res[who])
    subprocess.run(["rm", "-rf", str(work)], check=True)
from datetime import datetime, timezone
d = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%b %d")
print(f"{lab}: weekly (price; scale; pricePerShare and redemption value in BTC since the start; the re-peg budget, vp_boosted / lp_xcp_profit - 1)")
print(f"{'week':6s} {'price':>7s} | {'scale':>7s} {'pps':>6s} {'redeem':>6s} {'budget':>6s} {'re-pegs':>6s} | (second column: live, or the incumbent with WF_TRACE_INCUMBENT=1)")
for t in range(t0, t1 + 1, 7 * 86400):
    row = []
    for who in ("wf", "live"):
        r = res[who]; k = int(np.searchsorted(r["t"], t)); k = min(k, len(r["t"]) - 1)
        row.append((r["price"][k], r["scale"][k], r["pps"][k] / r["pps"][0], r["redeem"][k] / r["redeem"][0], r["budget"][k],
                    r["nreb"][k] - r["nreb"][0]))
    p = row[0][0]
    print(f"{d(t):6s} {p:7.0f} | {row[0][1]:7.0f} {row[0][2]:6.3f} {row[0][3]:6.3f} {row[0][4]:6.2%} {row[0][5]:6.0f} | {row[1][1]:7.0f} {row[1][2]:6.3f} {row[1][3]:6.3f} {row[1][4]:6.2%} {row[1][5]:6.0f}")
for who in []:
    r = res[who]; days = np.mean(r["trd"] >= 0.05) * (t1 - t0) / 86400; d10 = np.mean(r["trd"] >= 0.10) * (t1 - t0) / 86400
    above = np.nonzero(r["trd"] >= 0.05)[0]
    print(f"{who}: TRD >= 5% on {days:.0f} days, >= 10% on {d10:.0f} days" + (f"; first {d(r['t'][above[0]])}, last {d(r['t'][above[-1]])}" if len(above) else ""))
