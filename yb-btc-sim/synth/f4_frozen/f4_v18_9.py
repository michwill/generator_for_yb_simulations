"""F4 v18.9 (2026-12-24; the SYNONT corridor generator, container repo fe2342c, synont_corridor_generator.py sha256
825d3a4d...; frozen verbatim beside this file as synont_v18_9.py) under v17's names, as the walk-forward and the scans
call a frozen version: generate() drops v17's base_price; generate_continuations is the generator's own (per-path
posterior state draws), plus per-hour sigmas as a centred 24 h realised volatility (wf_paths reads them for the
per-second downscaling; v18.9 outputs none). The yb_checks kit's adapters/synont/ is the same adapter."""
import importlib.util
import sys
from pathlib import Path
import numpy as np

_spec = importlib.util.spec_from_file_location("f4_frozen_synont_v18_9", Path(__file__).resolve().parent / "synont_v18_9.py")
_m = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _m
_spec.loader.exec_module(_m)
F4OscillatorConfig = _m.SynontCorridorConfig
HALVING2_UTC = _m.HALVING2_UTC


class F4StepOscillatorGenerator(_m.SynontCorridorGenerator):
    def __init__(self, cfg=None, **kw):
        super().__init__(cfg, **kw)

    def generate(self, n_steps=87600, initial_price=None, seed=42, hours_into_cycle=0.0, initial_state=None,
                 base_price=None, **kw):
        return super().generate(n_steps=n_steps, initial_price=initial_price, seed=seed,
                                hours_into_cycle=hours_into_cycle, initial_state=initial_state)

    def infer_state_from_history(self, history_prices, history_end_utc, seed=0, **kw):
        st = super().infer_state_from_history(history_prices, history_end_utc, seed=seed)
        st.setdefault("purge_rem_h", 0)
        st.setdefault("inferred_g_long", float("nan"))
        return st

    def generate_continuations(self, history_prices, n_steps, n_paths=100, history_end_utc=None, base_seed=1,
                               initial_state=None, return_stitched=False, **kw):
        res = super().generate_continuations(history_prices, n_steps, n_paths=n_paths, history_end_utc=history_end_utc,
                                             base_seed=base_seed, initial_state=initial_state,
                                             return_stitched=return_stitched)
        lr = np.diff(np.log(res["continuation_prices"]), axis=1)
        res["continuations"] = [{"sigmas": np.sqrt(np.convolve(r ** 2, np.ones(24) / 24, mode="same"))} for r in lr]
        return res
