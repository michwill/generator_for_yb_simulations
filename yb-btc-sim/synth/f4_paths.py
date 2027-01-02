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

# "the latest" generator of the pre-SYNONT variants: btc_f4_oscillator_simulator's f4_oscillator_generator.py where that
# directory still exists (the cluster), else the frozen v17 (synth/f4_frozen/f4_v17.py - identical to the repo's old
# btc_f4_oscillator_simulator-v17 directory, removed 2027-01-02; every version is tagged in the F4 agent's repo,
# github.com:michwill/btc_f4_oscillator_simulator, and the ones we ran are frozen in synth/f4_frozen)
F4_DIR = Path(__file__).resolve().parents[2] / "btc_f4_oscillator_simulator"
if (F4_DIR / "f4_oscillator_generator.py").exists():
    sys.path.insert(0, str(F4_DIR))
    from f4_oscillator_generator import F4OscillatorConfig, F4StepOscillatorGenerator  # noqa: E402,F401  (the latest)
else:
    _spec = importlib.util.spec_from_file_location("f4_frozen_f4_v17", Path(__file__).resolve().parent / "f4_frozen" / "f4_v17.py")
    _v17 = importlib.util.module_from_spec(_spec)
    sys.modules[_spec.name] = _v17
    _spec.loader.exec_module(_v17)
    F4OscillatorConfig, F4StepOscillatorGenerator = _v17.F4OscillatorConfig, _v17.F4StepOscillatorGenerator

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
#   f4_v9.py  the ninth, 2026-12-13 (the container repo's a9c4c7f; sha256 e96a6bab...): a capitulation regime (a slow
#             1-year fragility state scaling volatility, cascade hazard and severity; cascades armed mostly once 12-20%
#             off the 30-day high; 1-3 leg sequences ending in a two-punch climax within 24-44 h; a 30-day floor and a
#             210-day pause after a climax), sigma0 1.095%/h, cascade sigma cap 6.8%/h. With the regime off, sigma0
#             at 1.24% and the cap at 3.6% it is v8 bit for bit (400 seeds).
#   f4_v10.py the tenth, 2026-12-13 (the container repo's ff2f6c8; sha256 c050cc4b...): v9's regime with every size and
#             trigger in units of the current volatility (cascade and squeeze drifts, sigma caps, drawdown triggers, the
#             calm range), multi-day legs and a 28-48 h five-wave climax instead of flash punches, a 6-month fragility
#             state, sigma0 1.19%/h and 4 h bursts weighted up. v9 is not reachable from it (frozen above); with the
#             regime off and sigma0 at 1.24% it is v8.
#   f4_v11.py the eleventh, 2026-12-13 (the container repo's edd9951; sha256 93b7615a...): v10 with stronger cycle-phase
#             contrast in cascades and squeezes, 24-40 h climaxes, a cooler post-climax rebound, five-wave bursty squeezes
#             scaled sub-linearly with volatility, and scripted 4-6 h "E1" impulses of about 5-6.4% (6.5 a year).
#   f4_v12.py the twelfth, 2026-12-13 (the container repo's e66c036; sha256 97c70c28...): v11 with fragility driving
#             crash depth convexly, the equilibrium tether off during waterfalls and refills, 44-64 h climaxes, capped
#             calm-phase washouts and 3-5 h impulses of a smooth 3-7.8%.
#   f4_v13.py the thirteenth, 2026-12-13 (the container repo's 3e3e44e; sha256 8ae8d86f...): v12 with 30-46 h climaxes,
#             about a week between legs, a stronger post-climax bounce and crash thresholds set per cycle phase and era.
#   f4_v14.py the fourteenth, 2026-12-13 (the container repo's 30eb57e; sha256 ca9f2c1f...): v13 without the per-era,
#             event-named thresholds (uniform cycle-phase tilts instead), calibrated on 2018-2024 by its author.
#   f4_v15.py the fifteenth, 2026-12-17 (the container repo's 1b945dd; sha256 4557cfcf...): v14 with multi-scale volatility
#             persistence (16 / 30 / 91-day weather) and the 72 h - 1 week variance ratio fixed, calibrated on 2018-2024.
#   f4_v15_2.py v15.2, 2026-12-18 (the container repo's 4f8141f; sha256 01d390ef...): v15 with history-conditioned
#             continuations (generate() = v15); used by the walk-forward's continuations (walkforward/wf_paths.py).
#   f4_v16.py the sixteenth, 2026-12-19 (the container repo's a3e4b66; sha256 8dbd787d...): the epoch clock on the real
#             mainnet halvings (2016-07-09, 2020-05-11, 2024-04-20; later ones 35,000 h apart, overridable), where v15
#             stepped a uniform 35,064 h from 2016 (59 days late by 2020, 81 by 2024). With use_real_halving_times=False
#             it is v15.2.
#   f4_v17.py the seventeenth, 2026-12-19 (the container repo's e091627 / 8a6ed4a; sha256 0eb7f67e...): an epoch-invariant
#             annual macro oscillator (detuning normalised by each epoch's step) with a looser tether, and stacked
#             upward "markup" legs in the year after a halving. With enable_epoch_invariant_oscillator=False and
#             enable_markup_momentum=False it is v16.
_V6, _V7, _V8, _V9, _V10, _V11, _V12, _V13, _V14, _V15, _V16, _V17 = (
    _frozen("f4_v6"), _frozen("f4_v7"), _frozen("f4_v8"), _frozen("f4_v9"), _frozen("f4_v10"), _frozen("f4_v11"),
    _frozen("f4_v12"), _frozen("f4_v13"), _frozen("f4_v14"), _frozen("f4_v15"), _frozen("f4_v16"), _frozen("f4_v17"))
F4_V17 = _V17.F4OscillatorConfig()
F4_V16 = _V16.F4OscillatorConfig()
F4_V15 = _V15.F4OscillatorConfig()
F4_V14 = _V14.F4OscillatorConfig()
F4_V13 = _V13.F4OscillatorConfig()
F4_V12 = _V12.F4OscillatorConfig()
F4_V11 = _V11.F4OscillatorConfig()
F4_V10 = _V10.F4OscillatorConfig()
F4_V9 = _V9.F4OscillatorConfig()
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
VARIANTS = {"latest": None, "v17": F4_V17, "v16": F4_V16, "v15": F4_V15, "v14": F4_V14, "v13": F4_V13, "v12": F4_V12, "v11": F4_V11, "v10": F4_V10, "v9": F4_V9, "v8": F4_V8, "v7": F4_V7, "squeeze": F4_V6, "cascade": F4_V5, "chop": F4_CHOP, "nochop": F4_NOCHOP}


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
