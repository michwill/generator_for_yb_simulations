"""Paths for the yearly walk-forward (user request, 2026-12-18): F4 v15.2's history-conditioned continuations from the
vote (one week before a year starts), and the real tape over any window, as evaluate.py's source "wf".

A generation's gen["wf"] gives the window and the state carry:
  T0, H            the window (Unix seconds, hours)
  cut              the vote: the continuations are conditioned on the real hourly history up to it (path ids >= 1;
                   the hourly path runs from the cut, so a vote-week window and the year after it join at the hour)
  state_file       a checkpoint every path starts from (the real pool at the vote), or
  state_dir, state_ts   one per path: state_dir/<id:04d>-<state_ts>.json (each path's own pool at the year's start)
  dump_ts, dump_dir     checkpoints to write: dump_dir/<id:04d>-<ts>.json (past the last event: the end state)
  a_ramp_s         a restored pool whose A differs from the run's ramps to it over this many seconds from the start
                   (patches/*-a-ramp.patch; default 7 days)
  gen_end          the continuation is generated from the cut to here and sliced to the window: F4's draws depend on
                   the path's length, so every window of one cut must give the same gen_end (the vote week and the year
                   after it are then one path; without it they differed by up to 4% at the seam)
Path 0 is the real tape. The per-second texture of the continuations comes from the year before the cut (no
lookahead), by windows.downscale's nearest-hour method. The generator: synth/f4_frozen/<wf["f4"]>.py (f4_v15_2 when unset,
the version of the runs before 2026-12-19; f4_v16 has the real halving dates).
"""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "synth")]
from windows import K_NEIGHBOURS, Window, klines  # noqa: E402

YEAR_S = 365 * 86400
_GEN: dict = {}
_COND: dict = {}
_TEX: dict = {}


def generator(name: str = "f4_v15_2"):
    if name not in _GEN:
        spec = importlib.util.spec_from_file_location(f"f4_frozen_{name[3:]}", ROOT / f"synth/f4_frozen/{name}.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        _GEN[name] = mod.F4StepOscillatorGenerator()
    return _GEN[name]


def iso(t: int) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def hourly_history(cut: int, years: int = 4) -> np.ndarray:
    """Real hourly prices up to the cut (inclusive), at most `years` back: the price at hour h is the close of second
    h - 1, as the per-second series reads it."""
    close, e0, _ = klines()
    first = max(e0 + 1, cut - years * YEAR_S)
    first += (-first) % 3600
    t = np.arange(first, cut + 1, 3600)
    p = np.asarray(close[t - 1 - e0], dtype=np.float64)
    ok = np.isfinite(p) & (p > 0)
    idx = np.maximum.accumulate(np.where(ok, np.arange(len(p)), 0))
    return p[idx]


def condition(cut: int, f4: str = "f4_v15_2"):
    if (f4, cut) not in _COND:
        hist = hourly_history(cut)
        _COND[(f4, cut)] = (hist, generator(f4).infer_state_from_history(hist, history_end_utc=iso(cut)))
    return _COND[(f4, cut)]


def continuation(cut: int, seed: int, t_end: int, f4: str = "f4_v15_2") -> tuple[np.ndarray, np.ndarray]:
    """Hourly log prices from the cut to t_end (inclusive) and the model's hourly sigmas, for one seed."""
    hist, st = condition(cut, f4)
    n = (t_end - cut) // 3600
    c = generator(f4).generate_continuations(hist, n_steps=n, n_paths=1, history_end_utc=iso(cut), base_seed=seed,
                                           initial_state=st, return_stitched=False)
    return np.log(c["continuation_prices"][0]), np.asarray(c["continuations"][0]["sigmas"][:n], dtype=np.float64)


class Texture:
    """The real per-second texture of the year before the cut: its hours by (ln realised vol, return / vol)."""

    def __init__(self, cut: int):
        close, e0, _ = klines()
        t0 = cut - YEAR_S
        t0 -= t0 % 3600
        H = (cut - t0) // 3600
        a = t0 - 1 - e0
        L = np.log(np.asarray(close[a:a + H * 3600 + 1], dtype=np.float64))
        L = np.where(np.isfinite(L), L, np.nan)
        idx = np.maximum.accumulate(np.where(np.isfinite(L), np.arange(len(L)), 0))
        self.L = L[idx]
        self.H = H
        r1h = np.diff(self.L[::3600])
        r1m = np.diff(self.L[::60])
        self.rv1m = np.maximum(np.sqrt((r1m.reshape(H, 60) ** 2).sum(axis=1)), 1e-5)
        f = np.column_stack([np.log(self.rv1m), r1h / self.rv1m])
        self.scale = f.std(axis=0)
        self.tree = cKDTree(f / self.scale)


def texture(cut: int) -> Texture:
    if cut not in _TEX:
        _TEX[cut] = Texture(cut)
    return _TEX[cut]


def downscale(tex: Texture, logp: np.ndarray, sigma: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """windows.downscale with the texture's hours (any count) for a path of any length."""
    H = len(sigma)
    r = np.diff(logp)
    f = np.column_stack([np.log(sigma), r / sigma]) / tex.scale
    _, nb = tex.tree.query(f, k=K_NEIGHBOURS)
    j = nb[np.arange(H), rng.integers(0, K_NEIGHBOURS, H)]
    Ph = tex.L[:tex.H * 3600].reshape(tex.H, 3600)
    inc = Ph[j] - Ph[j, :1]
    rj = tex.L[3600 * (j + 1)] - tex.L[3600 * j]
    s = (sigma / tex.rv1m[j])[:, None]
    inc = inc * s
    u = np.arange(3600) / 3600.0
    inc += logp[:-1, None] + (r[:, None] - s * rj[:, None]) * u[None, :]
    return np.concatenate([inc.reshape(-1), logp[-1:]])


def window(wf: dict) -> Window:
    return Window(f"wf{wf['T0']}", int(wf["T0"]), int(wf["H"]))


def real_seconds(win: Window) -> np.ndarray:
    close, e0, e1 = klines()
    a = win.T0 - 1 - e0
    assert 0 < a and a + win.nsec + 1 <= e1 - e0, f"{win.name}: outside the klines"
    return np.log(np.asarray(close[a:a + win.nsec + 1], dtype=np.float64))


def path(wf: dict, i: int) -> np.ndarray:
    """Path i's per-second log prices over the window (NSEC + 1)."""
    win = window(wf)
    if i == 0:
        return real_seconds(win)
    cut = int(wf["cut"])
    t_end = int(wf.get("gen_end", win.T0 + win.nsec))
    assert t_end >= win.T0 + win.nsec, "gen_end before the window's end"
    logp, sig = continuation(cut, i, t_end, wf.get("f4", "f4_v15_2"))
    k0 = (win.T0 - cut) // 3600
    return downscale(texture(cut), logp[k0:k0 + win.H + 1], sig[k0:k0 + win.H],
                     np.random.default_rng([i, 104729, win.T0 % 100003]))


def prepare(wf: dict) -> None:
    """The cut's state and texture, loaded once before evaluate.py forks its workers."""
    if wf.get("cut") is not None:
        condition(int(wf["cut"]), wf.get("f4", "f4_v15_2"))
        texture(int(wf["cut"]))


def state_path(wf: dict, i: int) -> str | None:
    """Path i's starting checkpoint (None: a fresh pool)."""
    return wf.get("state_file") or (f"{wf['state_dir']}/{i:04d}-{wf['state_ts']}.json" if wf.get("state_dir") else None)


def start_reserve(wf: dict, i: int) -> float:
    """The holders' reserve path i starts with: 1 - lp_xcp_profit / virtual_price of its checkpoint (twocrypto.hpp
    reserve_level(); 0 for a fresh pool). Re-pegs spend virtual_price down towards lp_xcp_profit."""
    state = state_path(wf, i)
    if not state or wf.get("reserve_zero"):
        return 0.0
    h = json.loads(Path(state).read_text())["historical_state"]
    vp, lp = float(h["virtual_price"]), float(h["lp_xcp_profit"])
    return max(0.0, 1.0 - lp / vp) if vp > 0 else 0.0


def carry(wf: dict, i: int, template: Path) -> None:
    """Put path i's starting checkpoint and its dump times into the pool template."""
    t = json.loads(template.read_text())
    pool = t["pools"][0]["pool"]
    state = state_path(wf, i)
    if state:
        st = json.loads(Path(state).read_text())
        pool["historical_state"] = st["historical_state"]
        if wf.get("reserve_zero"):  # no spendable reserve at the start (user, 2026-12-22, to choose the objective: an
            # inherited reserve flatters whatever spends it): the LP-protected floor at the virtual price, the holders'
            # value unchanged
            pool["historical_state"] = {**st["historical_state"], "lp_xcp_profit": st["historical_state"]["virtual_price"]}
        pool["yb_state"] = st["yb_state"]
        m = float(wf.get("cash_topup", 0))
        if m > 0:  # governance keeps the LevAMM's crvUSD allocation ahead of the debt (2026-12-20: the harness only ever
            # drains stable_balance, by re-levering up and by paying the debt interest; the chain spent its $91M in the
            # H2 2020 rally and from then on could not re-lever after any rise, leaving holders near 0.8x BTC)
            y = dict(st["yb_state"])
            y["stable_balance"] = max(float(y["stable_balance"]), m * float(y["debt"]))
            pool["yb_state"] = y
        pool["start_timestamp"] = str(max(int(wf["T0"]) - 5, int(st["historical_state"]["source_timestamp"])))
        pool["initial_donation_days"] = "0"  # the checkpoint holds any seed donation
        if "A" in st:  # the carried A: the run's A is reached by a ramp from it
            pool["ramp_from_A"] = st["A"]
            pool["A_ramp_s"] = int(wf.get("a_ramp_s", 7 * 86400))
    if wf.get("dump_ts"):
        Path(wf["dump_dir"]).mkdir(parents=True, exist_ok=True)
        pool["state_dump_ts"] = [int(x) for x in wf["dump_ts"]]
        pool["state_dump_path"] = f"{wf['dump_dir']}/{i:04d}"
    template.write_text(json.dumps(t))
