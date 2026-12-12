"""Hourly BTC paths from btc_f4_oscillator_simulator, over a window starting at a given time and price.

The model is anchored at the start of its history: $650 on 2016-07-09, from which the damped halving staircase gives
the equilibrium ($75,015 for 2024-28). A window later than that is a continuation, in one of two ways:
  conditional  continuation from the real price: generate(n_hours, initial_price=p_start,
               hours_into_cycle=h(t_start), base_price=650). The staircase stays anchored at $650 (the generator's
               base_price, added for this), the path starts at p_start, and the oscillator and volatility states start
               fresh (the volatility regime driver starts at its stationary distribution).
  slice        run from the model's t = 0 ($650) to t_start + n_hours and keep the window, rescaled to start at
               p_start: each path is wherever the model had BTC at t_start. The rescaling multiplies the whole
               path, equilibrium included, by one constant: returns, volatility and drawdowns are unchanged.
"""

import importlib.util
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

F4_DIR = Path(__file__).resolve().parents[2] / "btc_f4_oscillator_simulator"
sys.path.insert(0, str(F4_DIR))
from f4_oscillator_generator import F4OscillatorConfig, F4StepOscillatorGenerator  # noqa: E402,F401  (the latest)

HALVING2_TS = 1468022400  # 2016-07-09 00:00 UTC, the model's t = 0
P_BASE = 650.0


def _frozen(name: str):
    """A frozen copy of an earlier generator version (synth/f4_frozen/<name>.py), as its own module."""
    spec = importlib.util.spec_from_file_location(f"f4_frozen_{name}", Path(__file__).resolve().parent / "f4_frozen" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


# Frozen versions, so that a scan's paths don't change when the generator does (a run records its SCAN_F4 variant):
#   f4_v6.py  the sixth version, commit 1bde7ae (squeezes, phase-modulated cascades; sha256 5cec7c63...)
#   f4_v7.py  the seventh, 2026-12-12 evening (smoother, slower squeezes; 4 h bursts weighted up, Lorentzian cycle
#             bumps, flat 28-64 h waterfalls; sha256 130d0f1d...). It no longer has the waterfall settings, and its base
#             model differs, so the older versions come from f4_v6.py.
#   f4_v8.py  the eighth, 2026-12-12 night (the container repo's f28770f; sha256 f5cefea9...): v7 plus clustered
#             cascades (a 5-day cooldown instead of 30 days when already 10% down over 30 days, a 2.2x hazard boost
#             there instead of 1.6x) and the waterfall / squeeze settings back as config fields. With the cooldown at 720
#             h and the boost at 1.6 it is v7 bit for bit (400 seeds).
_V6, _V7, _V8 = _frozen("f4_v6"), _frozen("f4_v7"), _frozen("f4_v8")
F4_V8 = _V8.F4OscillatorConfig()
F4_V7 = _V7.F4OscillatorConfig()
F4_V6 = _V6.F4OscillatorConfig()
# The fifth version (deleveraging cascades, 2026-12-10, commit 3ee9ac6) from the sixth's settings: no squeezes, the
# cascade clock unmodulated at 0.5/yr, a 0.16 core drift and flat 48-96 h waterfalls. Bit for bit the fifth version's
# paths (checked on 400 seeds of the 2026 window, 147 with a cascade).
F4_V5 = replace(F4_V6, enable_squeeze_cascade=False, cascade_hazard_per_yr=0.50, cascade_phase_modulation=False,
                cascade_drift_med=0.16, cascade_hours_min=48, cascade_hours_max=96, cascade_front_loaded=False)
F4_CHOP = replace(F4_V5, enable_deleveraging_cascade=False)  # the fourth version (commit 4af1923)
F4_NOCHOP = replace(F4_CHOP, enable_post_shock_chop=False)   # the third
# gridscan's SCAN_F4 variants: the config (None: the generator as it is now)
VARIANTS = {"latest": None, "v8": F4_V8, "v7": F4_V7, "squeeze": F4_V6, "cascade": F4_V5, "chop": F4_CHOP, "nochop": F4_NOCHOP}


def generator(config=None):
    """The generator for a config, of the config's own version (None: the latest)."""
    if config is None:
        return F4StepOscillatorGenerator()
    return sys.modules[type(config).__module__].F4StepOscillatorGenerator(config)


def hours_into_cycle(ts: float) -> float:
    return (ts - HALVING2_TS) / 3600.0


def f4_hourly(t_start: int, n_hours: int, p_start: float, seed: int, mode: str = "conditional",
              config: F4OscillatorConfig | None = None) -> dict[str, np.ndarray]:
    """Hourly log prices (n_hours + 1 points, the first at t_start), the model's hourly sigma per step and its
    equilibrium price per point."""
    gen = generator(config)
    h0 = hours_into_cycle(t_start)
    if mode == "conditional":
        out = gen.generate(n_steps=n_hours, initial_price=p_start, hours_into_cycle=h0, seed=seed, base_price=P_BASE)
        return {"logp": np.log(out["prices"]), "sigma": out["sigmas"], "eq": out["f4_eq_prices"]}
    if mode == "slice":
        k0 = int(round(h0))
        out = gen.generate(n_steps=k0 + n_hours, initial_price=P_BASE, seed=seed)
        logp = np.log(out["prices"][k0:k0 + n_hours + 1])
        shift = np.log(p_start) - logp[0]
        return {"logp": logp + shift, "sigma": out["sigmas"][k0:k0 + n_hours],
                "eq": out["f4_eq_prices"][k0:k0 + n_hours + 1] * np.exp(shift)}
    raise ValueError(mode)
