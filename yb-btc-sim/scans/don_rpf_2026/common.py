"""Donation APY x RPF scan for cbBTC over 2026 (2026-01-01 .. 2026-11-30, the part of the year with real prices),
on the real tape and on F4 variants of the year. Shared definitions.

Windows (SCAN_WINDOW; both end at 2026-11-30 00:00, the end of the kline cache)
  2026     2026-01-01 .. 2026-11-30, 333 days (the default)
  2025-26  2025-01-01 .. 2026-11-30, 698 days: results/raw<grid>-2025-26, results/scan<grid>-2025-26.npz
Paths
  id 0       the real tape of the window (Binance 1 s klines, crvUSD = 1), as synth/windows.py builds it
  id 1..N    F4 seed = id: the two-year continuation from the real price at 2024-11-30 (exactly the paths of
             REPORT.md section 6; seeds 1-40 are those paths), cropped to the window and rescaled to open at the
             real price at its start. Sub-hour texture: the window's own real hours (synth/windows.py bootstrap).
Grids (SCAN_GRID; every other parameter live, sim/cbbtc-live-pyth.toml; the live cell 0.55%, 0.45 is on both)
  base  pool.donation_apy 0.10% .. 2.00% in 0.05% steps (39) x pool.reserved_profit_fraction 0.20 .. 0.60 in 0.01
        steps (41): results/raw, results/scan.npz
  wide  donation 0 .. 2.00% in 0.05% steps (41) x RPF 0.20 .. 1.00 in 0.025 steps (33), out to the end of both
        ranges (RPF 1 with no donation: the pool never rebalances): results/raw-wide, results/scan-wide.npz
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]  # yb-btc-sim
sys.path.insert(0, str(ROOT / "synth"))
from f4_paths import f4_hourly  # noqa: E402
from windows import Library, Window, config_for, downscale, write_inputs  # noqa: E402

T_2Y, H_2Y = 1732924800, 17520  # the two-year window of REPORT.md section 6: 2024-11-30 .. 2026-11-30
WINDOWS = {"2026": 1767225600, "2025-26": 1735689600}  # start: 2026-01-01 / 2025-01-01 00:00 UTC
WINDOW = os.environ.get("SCAN_WINDOW", "2026")
T0 = WINDOWS[WINDOW]
H = (T_2Y + 3600 * H_2Y - T0) // 3600  # to 2026-11-30 00:00 (the end of the kline cache): 7992 hours for 2026
K0 = (T0 - T_2Y) // 3600  # the crop starts at this hour of the two-year path: 9528 for 2026
WIN = Window(f"y{WINDOW}", T0, H)
WIN_2Y = Window("2y", T_2Y, H_2Y)

GRIDS = {"base": ([round(0.001 + 0.0005 * i, 6) for i in range(39)], [round(0.20 + 0.01 * i, 4) for i in range(41)]),
         "wide": ([round(0.0005 * i, 6) for i in range(41)], [round(0.20 + 0.025 * i, 4) for i in range(33)])}
GRID = os.environ.get("SCAN_GRID", "base")
DONATION, RPF = GRIDS[GRID]
SUFFIX = ("" if GRID == "base" else f"-{GRID}") + ("" if WINDOW == "2026" else f"-{WINDOW}")  # results/raw<SUFFIX>, scan<SUFFIX>.npz
LIVE = (0.0055, 0.45)
METRICS = ["yb_apy", "yb_apy_par", "yb_par_valid", "yb_apy_gm", "yb_apy_gm30", "yb_apy_gm60", "yb_apy_gm90",
           "yb_apy_gm60_worst", "yb_final_growth_par", "yb_external_max_drawdown_hourly", "apy", "apy_net",
           "max_7d_rel_price_diff", "max_rel_price_diff", "final_rel_price_diff", "avg_rel_price_diff", "n_rebalances",
           "pool_nav_vs_hold", "xcp_growth_apy", "donated_apy", "tw_avg_pool_fee", "yb_releverage_trades",
           "early_stop_ts", "elapsed_ms",
           # price pressure, max(debt - crvUSD in the pool, 0): needs the patched evaluator (patches/harness-yb-pressure.patch)
           "yb_pressure_frac_avg", "yb_pressure_frac_max", "yb_pressure_signed_frac_avg", "yb_pressure_usd_avg",
           "yb_pressure_time_share",
           # YB equity marked at the market price, in BTC (growth vs holding 1 BTC), and its crvUSD exposure: in the
           # wide run only (the base run's raw results lack them; collect.py leaves them NaN there)
           "yb_external_growth_eth", "yb_exposure_return", "yb_exposure_rms",
           # temporary redemption discount, 1 - market-marked / fundamental value (harness/yb_trd.hpp in the patch):
           # time average of log(1 - TRD), of TRD (clipped at 0 and signed), its maximum and end value; wide run only
           "yb_trd_log_avg", "yb_trd_avg", "yb_trd_signed_avg", "yb_trd_max", "yb_trd_final"]
RAW = Path(os.environ.get("SCAN_RAW", HERE / f"results/raw{SUFFIX}"))  # SCAN_RAW: elsewhere, e.g. for a cross-check run


def real_price(t: int) -> float:
    """The real BTCUSDT price at time t: the close of the kline of second t - 1 (as windows.Library reads it)."""
    from windows import CACHE, E0, E1
    return float(np.memmap(CACHE, mode="r", dtype=np.float64, shape=(E1 - E0,))[t - 1 - E0])


def crop_path(seed: int, p0_2y: float, p0_2026: float) -> tuple[np.ndarray, np.ndarray]:
    """Hourly log prices (H + 1) and sigmas (H) of F4 seed `seed` over 2026: the two-year continuation cropped and
    rescaled to open at p0_2026."""
    out = f4_hourly(T_2Y, H_2Y, p0_2y, seed, "conditional")
    logp = out["logp"][K0:K0 + H + 1]
    return logp - logp[0] + np.log(p0_2026), out["sigma"][K0:K0 + H]


def fresh_path(seed: int, p0_2026: float) -> tuple[np.ndarray, np.ndarray]:
    """F4 continued from the real price at 2026-01-01 directly (for the windowing check only)."""
    out = f4_hourly(T0, H, p0_2026, seed, "conditional")
    return out["logp"], out["sigma"]


def grid_config(tape: Path, feed: Path, template: Path, run_id: str, workers: int, evaluator: Path | None = None) -> str:
    text = config_for(WIN, tape, feed, template, run_id)
    lines = []
    for line in text.splitlines():
        key = line.split("=")[0].strip()
        if key == "evaluator" and evaluator is not None:
            line = f'evaluator = "{evaluator}"'
        elif key == "metric_fields":
            line = "metric_fields = [" + ", ".join(f'"{m}"' for m in METRICS) + "]"
        elif key == "workers":
            line = f"workers = {workers}"
        elif key == "batch_size":
            line = "batch_size = 8"
        lines.append(line)
    lines += ["", "[candidate.axes]", f'"pool.donation_apy" = {DONATION}', f'"pool.reserved_profit_fraction" = {RPF}']
    return "\n".join(lines) + "\n"


__all__ = ["DONATION", "RPF", "GRID", "WINDOW", "SUFFIX", "LIVE", "METRICS", "RAW", "WIN", "WIN_2Y", "T0", "H", "K0", "T_2Y", "H_2Y", "Library",
           "crop_path", "fresh_path", "downscale", "write_inputs", "grid_config", "real_price"]
