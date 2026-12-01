"""Hourly generators over the window T0 .. T0 + H hours, each returning (log prices (H + 1), hourly sigma (H)).

  real        the historical path itself (hourly Pyth closes; sigma = that hour's 1-minute realised volatility): the
              control, which isolates what the downscaling changes
  f4          btc_f4_oscillator_simulator, started at T0 from BTC's price then (f4_paths.f4_hourly, "conditional")
  f4slice     the same model run from its 2016 origin, the window cut out and rescaled to start at P_START
  calib       ~/Projects/yb-correlations/price_generator.py with its BTCUSDT parameters calibrated on 2022-03-25 ..
              2026-10 (in-sample for this window), a conventional multi-timescale volatility model
  gbm         Gaussian hourly returns at the window's realised hourly volatility (41% a year), no drift
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import YB_CORRELATIONS  # noqa: E402
from downscale import H, P_START, T0, RealHF  # noqa: E402
from f4_paths import f4_hourly  # noqa: E402

CALIB_DIR = YB_CORRELATIONS
CALIB_PARAMS = CALIB_DIR / "generator_params_BTCUSDT_since2022-03-25.json"
F4CAL_SCALE = 0.771  # median hourly vol of f4 paths over the window: 53.2% at 1, 40.3% at 0.758 -> 41.0% at 0.771
GBM_SIGMA = 0.0043839  # the window's hourly sd of log returns (Binance 1h closes)


def hourly(gen: str, seed: int, real: RealHF | None = None) -> tuple[np.ndarray, np.ndarray]:
    if gen == "real":
        assert real is not None
        return real.P[::3600].copy(), real.rv1m.copy()
    if gen in ("f4", "f4slice"):
        out = f4_hourly(T0, H, P_START, seed, "slice" if gen == "f4slice" else "conditional")
        return out["logp"], out["sigma"]
    if gen == "calib":
        sys.path.insert(0, str(CALIB_DIR))
        from price_generator import Params, simulate
        x, vol = simulate(Params.load(str(CALIB_PARAMS)), n_hours=H, n_paths=1, seed=seed, t0=T0,
                          x0=np.log(P_START), return_vol=True)
        return x[0], vol[0]
    if gen == "gbm":
        rng = np.random.default_rng(seed)
        r = rng.standard_normal(H) * GBM_SIGMA - GBM_SIGMA ** 2 / 2
        return np.log(P_START) + np.concatenate([[0.0], np.cumsum(r)]), np.full(H, GBM_SIGMA)
    raise ValueError(gen)


def path_stats(logp: np.ndarray) -> dict[str, float]:
    r = np.diff(logp)
    rd = np.diff(logp[::24])
    dd = np.maximum.accumulate(logp) - logp
    return {
        "total_return": float(np.expm1(logp[-1] - logp[0])),
        "vol_1h": float(r.std() * np.sqrt(8766)),
        "vol_1d": float(rd.std() * np.sqrt(365.25)),
        "kurt_1h": float(((r - r.mean()) ** 4).mean() / r.var() ** 2),
        "max_dd": float(-np.expm1(-dd.max())),
        "p_max": float(np.exp(logp.max())),
        "p_min": float(np.exp(logp.min())),
        "p_end": float(np.exp(logp[-1])),
    }
