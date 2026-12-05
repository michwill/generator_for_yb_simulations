"""Selected cells of the donation x base fee scan over both windows: the APR discounted by TRD and net of the pressure
cost at 20% (F4 median, mean of the worst 10%, real), the F4 median average gap, the F4 paths that depeg (a 7-day gap
above 15%), and the F4 medians of yb_apy_par and the LP APY.

usage: uv run python scans/fee_don_2026/cells.py
"""

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import TRD_ADJ, Scan, summarize  # noqa: E402

CELLS = [(0.0055, 0.003), (0.0055, 0.0042426), (0.0055, 0.0050454), (0.0035, 0.0042426), (0.0025, 0.0042426),
         (0.0015, 0.0042426), (0.0010, 0.0042426), (0.0005, 0.0042426), (0.0, 0.0042426), (0.0015, 0.0035676),
         (0.0015, 0.0050454), (0.0005, 0.0035676), (0.0, 0.003), (0.0015, 0.003)]

for name in ("scan.npz", "scan-2025-26.npz"):
    s = Scan(HERE / "results" / name)
    v, f4, R = s.values(TRD_ADJ, 0.2), s.f4, s.real
    gap, d7 = s.m["avg_rel_price_diff"], s.m["max_7d_rel_price_diff"]
    par, lp = s.m["yb_apy_par"], s.m["apy"]
    print(f"\n{s.span}  (TRD+pressure at 20%: F4 median / worst-10% mean / real; F4 medians otherwise)")
    print(f"  {'donation / base fee':>20} {'median':>7} {'worst10':>8} {'real':>7} {'avg gap':>8} {'depeg':>6} {'par':>6} {'LP APY':>7}")
    for d, b in CELLS:
        i = int(np.argmin(np.abs(s.x.values - d)))
        j = int(np.argmin(np.abs(s.y.values - b)))
        assert abs(s.x.values[i] - d) < 1e-6 and abs(s.y.values[j] - b) < 1e-6, (d, b)
        med = np.median(v[f4][:, i, j])
        w = summarize(v[f4][:, i:i + 1, j:j + 1], "worst", 10)[0, 0]
        print(f"  {s.x.fmt(d):>9} / {s.y.fmt(b):>8} {med:7.2%} {w:8.2%} {v[R, i, j]:7.2%} {np.median(gap[f4][:, i, j]):8.2%} "
              f"{np.mean(d7[f4][:, i, j] > 0.15):6.0%} {np.median(par[f4][:, i, j]):6.2%} {np.median(lp[f4][:, i, j]):7.2%}")
