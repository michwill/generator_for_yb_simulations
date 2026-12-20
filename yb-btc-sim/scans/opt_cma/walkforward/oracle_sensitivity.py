"""(run 2026-12-20 on the cluster: results/walkforward/oracle-sensitivity/results.json)
Oracle sensitivity of the walk-forward's real half-years: the chain's own picks, chained from a fresh pool on
2020-01-01 (each half-year from the previous one's end state), under four oracle feeds: raw Binance (as the chain),
the BTC Pyth lag filter (synth/windows.py pyth_filter), and that filter shifted by +2 bp and -2 bp."""
import glob, json, os, shutil, subprocess, sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np
R = Path.home() / "generator_for_yb_simulations/yb-btc-sim"
sys.path[:0] = [str(R / "scans/opt_cma"), str(R / "scans/lib"), str(R / "scans/opt_cma/walkforward"), str(R / "synth")]
LABS = [("2020-01", 1577836800, 1593561600), ("2020-07", 1593561600, 1609459200), ("2021-01", 1609459200, 1625097600),
        ("2021-07", 1625097600, 1640995200), ("2022-01", 1640995200, 1656633600), ("2022-07", 1656633600, 1672531200)]
OUT = R / "scans/opt_cma/results/walkforward/oracle-sensitivity"

def chain(variant):
    import walkforward as W
    import wf_paths as WP
    import evaluate as E
    from windows import pyth_filter, write_inputs
    from runner import EVALUATOR, FXOPT_CMD, evaluator_wrapper
    rows, state = [], None
    for lab, t0, t1 in LABS:
        pick, _ = W.candidate(f"wf-fit-{lab}")
        d = OUT / variant / lab
        shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True)
        wf = {"T0": t0, "H": (t1 - t0) // 3600, "a_ramp_s": W.A_RAMP_S, "dump_ts": [t1 + 60], "dump_dir": str(d / "dumps")}
        if state:
            wf["state_file"] = state
        E.GEN.clear(); E.GEN.update({"source": "wf", "wf": wf, "candidates": [pick], "fees": []})
        E.POLICY, E.WRAPPER = None, evaluator_wrapper(EVALUATOR)
        win, tape, feed, template = E.build_inputs(0, d / "inputs")
        if variant != "binance":
            S = WP.path(wf, 0)
            o = pyth_filter(S) + {"lag": 0.0, "lag+2bp": 2e-4, "lag-2bp": -2e-4}[variant]
            _, feed, _ = write_inputs(win, S, d / "oracle", oracle=o)
        cfg = d / "run.toml"; cfg.write_text(E.config(win, tape, feed, template, f"osens-{variant}-{lab}", 2))
        p = subprocess.run(FXOPT_CMD + ["run", str(cfg), "--output", str(d / "run")], capture_output=True, text=True,
                           env={**os.environ, "MPLBACKEND": "Agg"})
        if p.returncode:
            return variant, rows, f"{lab} failed: {p.stderr[-500:]}"
        m = E.load_run(d / "run")
        g = lambda k: float(np.asarray(m[k], float).ravel()[0])
        dumps = sorted(glob.glob(str(d / "dumps" / "0000-*.json")))
        state = dumps[-1]
        h = json.load(open(state))["historical_state"]
        rows.append((lab, g("yb_apy"), g("yb_trd_max_7d"), g("yb_trd_max"), g("yb_trd_final"), -np.expm1(g("yb_trd_log_avg")),
                     h["price_scale"] / h["last_prices"]))
        shutil.rmtree(d / "inputs", ignore_errors=True); shutil.rmtree(d / "oracle", ignore_errors=True); shutil.rmtree(d / "run", ignore_errors=True)
    return variant, rows, ""

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with Pool(4) as pool:
        res = pool.map(chain, ["binance", "lag", "lag+2bp", "lag-2bp"])
    out = {}
    for v, rows, err in res:
        out[v] = rows
        if err: print(v, "ERROR", err)
    json.dump(out, open(OUT / "results.json", "w"), indent=1)
    print("half-year | " + " | ".join(f"{v:>26s}" for v in out))
    print("          | " + " | ".join(f"{'APY  wk   end TRD  s/p':>26s}" for v in out))
    for k, (lab, _, _) in enumerate(LABS):
        cells = []
        for v in out:
            r = out[v][k] if k < len(out[v]) else None
            cells.append(f"{r[1]:+6.1%} {r[2]:5.1%} {r[4]:6.1%} {r[6]:5.2f}" if r else f"{'--':>26s}")
        print(f"{lab:9s} | " + " | ".join(f"{c:>26s}" for c in cells))
    for v in out:
        g = np.prod([np.sqrt(1 + r[1]) for r in out[v]]) - 1
        print(f"{v:8s}: compounded 2020-2022 {g:+.1%}, max worst week {max(r[2] for r in out[v]):.1%}")
