"""Historic vs generated BTC volatility and tails, per calendar year 2018 .. 2026 (hourly).

Real: Binance BTCUSDT 1h closes (~/Projects/yb-correlations/data/binance/BTCUSDT-1h, to 2026-10-31).
Generated: btc_f4_oscillator_simulator from its own origin (2016-07-09, $650), N seeds, each year cut from the path.
Per year: hourly vol (annualised), robust vol (returns clipped at 5 x 1.4826 MAD), median rolling 30-day vol, kurtosis,
hours with |r| > 3% and > 5% (per 8766 hours), largest hourly move.

usage: uv run python synth/yearly_compare.py [n_seeds]      -> results/yearly_compare.csv, printed table
"""
import glob
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import YB_CORRELATIONS  # noqa: E402
from f4_paths import HALVING2_TS, P_BASE, F4StepOscillatorGenerator  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
YEARS = range(2018, 2027)


def stats(r):
    s = 1.4826 * np.median(np.abs(r))
    c = np.concatenate([[0], np.cumsum(r * r)])
    rv30 = np.sqrt((c[720:] - c[:-720]) / 720 * 8766) if len(r) > 720 else np.array([np.nan])
    scale = 8766 / len(r)
    return {"vol": r.std() * np.sqrt(8766), "robust_vol": np.sqrt(np.mean(np.clip(r, -5 * s, 5 * s) ** 2) * 8766),
            "med30d": np.median(rv30), "kurt": ((r - r.mean()) ** 4).mean() / r.var() ** 2,
            "n_gt3": (np.abs(r) > 0.03).sum() * scale, "n_gt5": (np.abs(r) > 0.05).sum() * scale, "max": np.abs(r).max()}


def main(n_seeds=40):
    fs = sorted(glob.glob(str(YB_CORRELATIONS / "data/binance/BTCUSDT-1h/*.parquet")))
    df = pd.concat([pd.read_parquet(f, columns=["t", "close"]) for f in fs]).drop_duplicates("t").sort_values("t")
    t, lp = df.t.values, np.log(df.close.values)
    end_ts = int(t[-1])
    rows = []
    for y in YEARS:
        a, b = pd.Timestamp(f"{y}-01-01", tz="UTC").value // 10**9, pd.Timestamp(f"{y + 1}-01-01", tz="UTC").value // 10**9
        m = (t >= a) & (t <= b)
        r = np.diff(lp[m])[np.diff(t[m]) == 3600]
        rows.append({"year": y, "source": "real", "seed": 0, **stats(r)})
    n_hours = (end_ts - HALVING2_TS) // 3600 + 1
    for seed in range(1, n_seeds + 1):
        out = F4StepOscillatorGenerator().generate(n_steps=n_hours, initial_price=P_BASE, seed=seed)
        glp = np.log(out["prices"])
        gts = HALVING2_TS + 3600 * np.arange(len(glp))
        for y in YEARS:
            a, b = pd.Timestamp(f"{y}-01-01", tz="UTC").value // 10**9, pd.Timestamp(f"{y + 1}-01-01", tz="UTC").value // 10**9
            m = (gts >= a) & (gts <= min(b, end_ts))
            rows.append({"year": y, "source": "f4", "seed": seed, **stats(np.diff(glp[m]))})
    res = pd.DataFrame(rows)
    res.to_csv(ROOT / "results/yearly_compare.csv", index=False)
    cols = ["vol", "robust_vol", "med30d", "kurt", "n_gt3", "n_gt5", "max"]
    real = res[res.source == "real"].set_index("year")[cols]
    g = res[res.source == "f4"].groupby("year")[cols]
    med, lo, hi = g.median(), g.quantile(0.1), g.quantile(0.9)
    fmt = {"vol": "{:.0%}", "robust_vol": "{:.0%}", "med30d": "{:.0%}", "kurt": "{:.0f}", "n_gt3": "{:.0f}",
           "n_gt5": "{:.0f}", "max": "{:.1%}"}
    print("per year: real | F4 median [10-90%]   (2026: to 2026-10-31; counts per 8766 hours)")
    for c in cols:
        print(f"\n{c}")
        for y in YEARS:
            f = fmt[c]
            print(f"  {y}: real {f.format(real.loc[y, c]):>6} | F4 {f.format(med.loc[y, c]):>6} "
                  f"[{f.format(lo.loc[y, c])}, {f.format(hi.loc[y, c])}]")


if __name__ == "__main__":
    main(*map(int, sys.argv[1:]))
