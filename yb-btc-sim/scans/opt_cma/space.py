"""The search space of scans/opt_cma and its objective.

Parameters (PARAMS; DEFAULT_DIMS are searched, every other parameter stays live): each maps a
coordinate u in [0, 1] (what CMA-ES moves) to a value on a linear, logarithmic or quadratic scale (sq: finer near the
lower bound, for the donation). The slow EMA half-life is searched as its ratio to the fast one (>= 1), so slow >= fast
always holds, as the policy requires.

By default the base fee is not searched: every candidate is evaluated over the fee sweep FEES, and its objective is read
where the weekly TRD mask binds (objective() below), which removes the mask as a constraint and one dimension from the
search. With optimize.py --fee-mode searched the fee is a dimension ("fee") instead: each candidate runs at its own fee
and the cap is a penalty (soft_objective()).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np


@dataclass(frozen=True)
class Param:
    name: str
    key: str        # the fxopt parameter it sets
    lo: float
    hi: float
    scale: str      # "lin", "log" or "sq"
    live: float
    integer: bool = False

    def value(self, u: float) -> float:
        u = min(max(float(u), 0.0), 1.0)
        if self.scale == "log":
            v = self.lo * (self.hi / self.lo) ** u
        elif self.scale == "sq":
            v = self.lo + (self.hi - self.lo) * u * u
        else:
            v = self.lo + (self.hi - self.lo) * u
        return float(round(v)) if self.integer else v

    def coord(self, v: float) -> float:
        if self.scale == "log":
            return math.log(v / self.lo) / math.log(self.hi / self.lo)
        if self.scale == "sq":
            return math.sqrt(max(v - self.lo, 0.0) / (self.hi - self.lo))
        return (v - self.lo) / (self.hi - self.lo)


HOT_MAX_ = 0.97
PARAMS = {p.name: p for p in [
    Param("rpf", "pool.reserved_profit_fraction", 0.20, 0.80, "lin", 0.45),
    Param("donation", "pool.donation_apy", 0.0, 0.06, "sq", 0.0055),
    # the donation rate while the RPF driver's regime is hot (harness-yb-hot-donation.patch; user idea 2026-12-16:
    # calm and storm regimes each with their own RPF and donation rate). Live: the calm rate (the driver is off anyway)
    Param("hot_donation", "pool.hot_donation_apy", 0.0, 0.06, "sq", 0.0055),
    # Hold-and-release (patches/twocrypto-hold.patch + harness-yb-hold.patch; the user's idea, 2026-12-16): the driver
    # holds re-pegs (as an admin setting adjustment_step_min = adjustment_step_max) unless the regime is hot, the scale is
    # >= hold_gap above the oracle, or the oracle >= hold_up above the scale. hold_gap 0 is off (live).
    Param("hold_gap", "pool.hold_gap", 0.0, 0.02, "sq", 0.0),
    Param("hold_up", "pool.hold_up", 0.01, 0.20, "lin", 0.1),
    # Linear ramps after the thresholds (hold_shape 5; patches/*-hold-ramp2.patch; the user's idea 2026-12-17): the speed
    # rises from 0 to full over hold_ramp above hold_up and over hold_ramp_down below hold_gap. Width 0: at once.
    Param("hold_shape", "pool.hold_shape", 0.0, 5.0, "lin", 0.0, integer=True),
    Param("hold_ramp", "pool.hold_ramp", 0.0, 0.10, "sq", 0.0),
    Param("hold_ramp_down", "pool.hold_ramp_down", 0.0, 0.10, "sq", 0.0),
    # The hold on even at hold_gap 0 (patches/*-hold-enable.patch): on if hold_enable > 0 or hold_gap > 0. Hold searches
    # fix it at 1 (--fixed hold_enable=1), so a release gap of 0 means release at once instead of switching the hold off.
    Param("hold_enable", "pool.hold_enable", 0.0, 1.0, "lin", 0.0, integer=True),
    # The pool's A (twocrypto units; the live template's 50000), searched by the walk-forward (2026-12-18). A change from
    # a carried pool ramps linearly (patches/*-a-ramp.patch), within 10x per ramp as ramp_A_gamma allows.
    Param("A", "pool.A", 5000.0, 500000.0, "log", 50000.0, integer=True),
    Param("fast_hl", "policy_params.4", 600.0, 86400.0, "log", 7200.0, integer=True),     # 10 min .. 1 day
    Param("slow_ratio", "policy_params.5", 1.0, 20.0, "log", 2.5),                         # slow = fast x ratio
    # optional dimensions (--dims): live values from sim/cbbtc-live-pyth.toml
    Param("trend_gate", "policy_params.6", 0.0005, 0.03, "log", 0.0042),
    Param("step_cap", "policy_params.7", 0.0005, 0.03, "log", 0.003),
    Param("relax_time", "policy_params.3", 30.0, 900.0, "log", 90.0),
    Param("report_lifetime", "policy_params.8", 600.0, 14400.0, "log", 5400.0),
    # the pool's own cap on each price_scale step (the effective step is min(half the gap, step_cap, this))
    Param("adj_step_max", "pool.adjustment_step_max", 0.0005, 0.03, "log", 0.006),
    # the fee of non-corrective swaps, stale reports and liquidity operations; sweep fees above it fail (NaN)
    Param("fallback_fee", "policy_params.2", 0.005, 0.08, "log", 0.02),
    # the LevAMM's releverage fee (its fee band: arbitrageurs rebalance its leverage only beyond it; it keeps the fee),
    # set per candidate in the pool's run table (live 1.8%, YieldBasis proposal 62)
    Param("relev_fee", "pool.run.yb_releverage_fee", 0.002, 0.05, "log", 0.018),
    # the RPF driver (patches/twocrypto-reserve.patch; scans/opt_cma/driver.py): with these dims "rpf" is the calm RPF,
    # the storm RPF is rpf + hot_gap (at most HOT_MAX), set while the hot_hl variance rate of ln price_oracle is at least
    # hot_k x its 10-day one, decided hourly. hot_gap 0 (its live value) is the static RPF exactly.
    Param("hot_gap", "pool.hot_rpf", 0.0, 0.8, "lin", 0.0),
    Param("hot_k", "pool.regime_hot", 1.2, 6.0, "log", 2.0),
    Param("hot_hl", "pool.regime_short_hl", 3600.0, 86400.0, "log", 28800.0, integer=True),   # 1 h .. 1 day
    # the detector's long window: the half-life of the baseline variance rate the short one is compared with
    Param("hot_long_hl", "pool.regime_long_hl", 172800.0, 5184000.0, "log", 864000.0, integer=True),  # 2 .. 60 days
    # heatmap axes (set as they are, not through candidate()'s coupling): the storm RPF itself, and the detachment
    # override, checked at each hourly decision: while |price_oracle / price_scale - 1| >= detach_gap the driver sets
    # detach_rpf instead (above the storm RPF: LPs keep the profit; below: the pool catches up). 0 is off.
    Param("hot_rpf", "pool.hot_rpf", 0.0, HOT_MAX_, "lin", 0.0),
    Param("detach_gap", "pool.detach_gap", 0.0, 0.5, "lin", 0.0),
    Param("detach_rpf", "pool.detach_rpf", 0.0, HOT_MAX_, "lin", 0.0),
    # the override's RPF as a share of the calm RPF (user, 2026-12-26: catch-up only, tied to the calm RPF; an absolute
    # cap let a pick with calm RPF 0.30 set 0.25, freeing almost nothing): detach_rpf = detach_frac x calm, 0 .. 0.5
    Param("detach_frac", "pool.detach_rpf", 0.0, 0.5, "lin", 0.0),
    # the base fee itself (optimize.py --fee-mode searched: each candidate at its own fee, the tail cap a penalty)
    Param("fee", "policy_params.0", 0.0015, 0.019, "log", 0.003),   # 15 .. 190 bp
    # the share of a swapper's edge above the base fee that the fee takes (user, 2026-12-21: searched; arbitrageurs keep
    # the rest, so a lower capture brings them in sooner, e.g. ahead of a large run-up; at 1 nobody trades)
    Param("capture", "policy_params.1", 0.0, 0.99, "lin", 0.875),
    # the volatility-gated base fee: the research policy vol_lean (scans/lib/gridscan.VOL_LEAN; evaluate.py runs it when
    # any candidate sets one of its own parameters, policy_params.9 and up). The base fee becomes
    # clamp(fee x (short / ref)^(vol_e / 2), vol_min_fee, 150 bp), short the variance rate of the reports at vol_hl, ref
    # a fixed 50%/yr: vol_e > 0 lowers the fee in calm periods and raises it in volatile ones, vol_e < 0 the reverse.
    # vol_e 0 (live) is report_lean exactly; any other value also drops the arbitrageur's sizing floor (no on-chain
    # counterpart) from the base fee to vol_min_fee. With vol_lean the fee must stay within vol_min_fee .. 150 bp.
    Param("vol_e", "policy_params.12", -2.0, 2.0, "lin", 0.0),
    Param("vol_hl", "policy_params.9", 3600.0, 604800.0, "log", 14400.0, integer=True),   # 1 h .. 7 d
    Param("vol_min_fee", "policy_params.13", 0.0001, 0.01, "log", 0.0005),
]}
DRIVER_DIMS = ("hot_gap", "hot_k", "hot_hl")
HOT_MAX = HOT_MAX_
DRIVER_FIXED = {"pool.rpf_update_s": 3600.0, "pool.regime_long_hl": 864000.0}
DEFAULT_DIMS = ["rpf", "donation", "fast_hl", "slow_ratio"]


DEFAULT_PARAMS = dict(PARAMS)  # the bounds before any run's override (use_bounds)


def use_bounds(spec: str) -> None:
    """Override bounds for a run, as "name=lo:hi,name=lo:hi" (the run's config keeps it, so its stored coordinates
    always map back to the same values)."""
    for item in filter(None, (spec or "").split(",")):
        name, rng = item.split("=")
        lo, hi = map(float, rng.split(":"))
        # the detach override may be searched in a range that excludes live's "off" (2026-12-26: catch-up only,
        # detach_gap 2-10% and detach_rpf 0-0.3: it must lower RPF, never raise it, while the scale is detached); A's
        # range may exclude live's 50,000 under the walk-forward's catch-up A floor (WF_CATCHUP_A_FLOOR, 2026-12-28)
        if not lo <= PARAMS[name].live <= hi and name not in ("slow_ratio", "detach_gap", "detach_rpf", "detach_frac", "A"):
            raise ValueError(f"{name}: the live value {PARAMS[name].live} is outside {lo}..{hi}")
        PARAMS[name] = replace(PARAMS[name], lo=lo, hi=hi)
# the base-fee sweep: 30 bp x 2^(k/3), 23.8 .. 190 bp (below the 2% fallback fee); 30 bp, the live fee, is on it
FEES = [round(0.003 * 2 ** (k / 3), 7) for k in range(-1, 9)]
FEE_KEY = "policy_params.0"
LIVE_FEE = 0.003


def candidate(dims: list[str], u) -> dict:
    """The fxopt parameters of a coordinate vector u over dims (the slow half-life from the fast one and the ratio; the
    storm RPF from the calm one and the gap)."""
    vals = {d: PARAMS[d].value(x) for d, x in zip(dims, u)}
    out = {}
    for d, v in vals.items():
        if d in ("slow_ratio", "detach_frac"):
            continue
        out[PARAMS[d].key] = v
    if "detach_frac" in vals:  # the override's RPF relative to the calm RPF
        out[PARAMS["detach_frac"].key] = vals["detach_frac"] * vals.get("rpf", PARAMS["rpf"].live)
    if any(d in vals for d in DRIVER_DIMS):  # every driver key, the unsearched ones at their live values
        calm = vals.get("rpf", PARAMS["rpf"].live)
        out[PARAMS["hot_gap"].key] = min(HOT_MAX, calm + vals.get("hot_gap", PARAMS["hot_gap"].live))
        for d in ("hot_k", "hot_hl"):
            out.setdefault(PARAMS[d].key, vals.get(d, PARAMS[d].live))
        for k, v in DRIVER_FIXED.items():  # unless searched (the long window)
            out.setdefault(k, v)
        out.setdefault(PARAMS["rpf"].key, calm)
    if "slow_ratio" in vals:
        fast = vals.get("fast_hl", PARAMS["fast_hl"].live)
        out[PARAMS["slow_ratio"].key] = float(round(fast * vals["slow_ratio"]))
        out.setdefault(PARAMS["fast_hl"].key, fast)
    elif "fast_hl" in vals:  # the live slow half-life (18000 s), but never below the fast one
        out[PARAMS["slow_ratio"].key] = max(18000.0, vals["fast_hl"])
    return out


def live_coords(dims: list[str]) -> list[float]:
    return [PARAMS[d].coord(PARAMS[d].live) for d in dims]


def fixed_of(cfg: dict) -> tuple[dict, dict]:
    """A run's --fixed parameters (values in PARAMS units, slow_ratio a ratio to fast_hl) as fxopt keys, mapped as
    candidate() maps them: at their values, and at live's (the live pool gets the same keys)."""
    fv = dict(kv.split("=") for kv in filter(None, (cfg.get("fixed") or "").split(",")))
    if not fv:
        return {}, {}
    return (candidate(list(fv), [PARAMS[n].coord(float(v)) for n, v in fv.items()]),
            candidate(list(fv), live_coords(list(fv))))


def run_candidate(cfg: dict, u) -> dict:
    """The fxopt parameters of a run's coordinate vector u: its dims and its --fixed values, decoded under the run's own
    bounds (another run's, set by use_bounds, would map u elsewhere), the current bounds restored after."""
    saved = dict(PARAMS)
    try:
        PARAMS.clear()
        PARAMS.update(DEFAULT_PARAMS)
        use_bounds(cfg.get("bounds", ""))
        return {**fixed_of(cfg)[0], **candidate(cfg["dims"].split(","), u)}
    finally:
        PARAMS.clear()
        PARAMS.update(saved)


def run_live(cfg: dict) -> dict:
    """The live pool as the run evaluates it (the same keys, at live values)."""
    dims = cfg["dims"].split(",")
    return {**fixed_of(cfg)[1], **candidate(dims, live_coords(dims))}


def describe(dims: list[str], u) -> str:
    vals = {d: PARAMS[d].value(x) for d, x in zip(dims, u)}
    parts = []
    for d, v in vals.items():
        if d == "rpf":
            parts.append(f"RPF {v:.3f}")
        elif d == "donation":
            parts.append(f"donation {v:.2%}")
        elif d == "fast_hl":
            parts.append(f"fast {v / 3600:.2f} h")
        elif d == "slow_ratio":
            parts.append(f"slow {vals.get('fast_hl', PARAMS['fast_hl'].live) * v / 3600:.2f} h (x{v:.2f})")
        elif d == "hot_gap":
            parts.append(f"storm RPF {min(HOT_MAX, vals.get('rpf', PARAMS['rpf'].live) + v):.3f}")
        elif d == "hot_k":
            parts.append(f"hot at {v:.2f}x")
        elif d == "hot_hl":
            parts.append(f"short window {v / 3600:.1f} h")
        elif d == "hot_long_hl":
            parts.append(f"long window {v / 86400:.1f} d")
        elif d == "vol_e":
            parts.append(f"vol fee e {v:+.2f}")
        elif d == "vol_hl":
            parts.append(f"vol fee hl {v / 3600:.1f} h")
        elif d == "fee":
            parts.append(f"fee {v * 1e4:.1f} bp")
        elif d == "relev_fee":
            parts.append(f"LevAMM fee {v:.2%}")
        elif d == "relax_time":
            parts.append(f"relax {v:.0f} s")
        else:
            parts.append(f"{d} {v:.4g}")
    return ", ".join(parts)


# ---------------------------------------------------------------- the objective
def trd_adj(m: dict, days: float, rate: float = 0.2) -> np.ndarray:
    """yb_apy_trd_adj per path (as scans/lib/explorer.py computes it), NaN where invalid."""
    v = np.expm1(np.log1p(m["yb_apy_par"]) + m["yb_trd_log_avg"] * 365 / days - rate * m["yb_pressure_frac_avg"])
    ok = (m["yb_par_valid"] == 1) & (m["yb_pressure_frac_avg"] >= 0) & (m["yb_trd_log_avg"] <= 0)
    return np.where(ok, v, np.nan)


def gm60_adj(gm60: np.ndarray, pressure: np.ndarray, rate: float = 0.2) -> np.ndarray:
    """yb_apy_gm60 per path less the peg expense: the price-pressure cost (incentives at `rate` a year on the debt the
    pool's crvUSD does not cover), as the path's average share of the YB value (yb_pressure_frac_avg), not that of each
    window. NaN where either is unavailable."""
    ok = (gm60 >= 0) & (pressure >= 0)
    with np.errstate(invalid="ignore"):
        return np.where(ok, np.expm1(np.log1p(np.where(ok, gm60, 0.0)) - rate * np.where(ok, pressure, 0.0)), np.nan)


# what a candidate's sweep is scored by, per fee over the paths: the mean yb_apy_trd_adj (the runs to f4-cvar), or the
# median gm60, plain or less the peg expense
OBJECTIVES = {"trd_adj": "mean yb_apy_trd_adj", "gm60": "median yb_apy_gm60",
              "gm60_adj": "median yb_apy_gm60 less the peg expense"}


def objective_matrix(kind: str, A: np.ndarray, gm60: np.ndarray, pressure: np.ndarray) -> np.ndarray:
    """The per-path values [paths, ...] the objective aggregates, and how (objective_values)."""
    if kind == "trd_adj":
        return A
    g = np.where(gm60 >= 0, gm60, np.nan)
    return g if kind == "gm60" else gm60_adj(gm60, pressure)


def objective_values(kind: str, M: np.ndarray) -> np.ndarray:
    with np.errstate(invalid="ignore"):
        return np.nanmean(M, axis=0) if kind == "trd_adj" else np.nanmedian(M, axis=0)


MASK_STATS = {"pct": "the p{q:g}", "cvar": "the mean of the worst {tail:g}%", "body": "the mean of the best {q:g}%",
              "geobody": "sqrt(the mean of the best 50% x the mean of the best {q:g}%)",
              "geocvar": "sqrt(the mean of the worst {tail:g}% x the mean of the best 90%)"}


def mask_stat(T: np.ndarray, q: float, kind: str = "pct") -> np.ndarray:
    """The mask statistic over paths (axis 0) of the weekly TRD T [paths, ...]: its q-th percentile ("pct"), or the mean
    of its worst 100 - q % ("cvar": the m = ceil(n (1 - q/100)) largest of the n finite values, so every one of them
    counts, not only the few near the percentile). "geobody": the geometric mean of the best-50% and best-q % means
    (user, 2026-12-13: smaller discounts in calm years as well as fewer hard ones). "geocvar": the geometric mean of the
    worst-(100 - q)% mean and the best-90% mean (user, 2026-12-15: the two objectives that proved the most robust, the
    worst 35% and the best 90%, together). NaN values (invalid paths) are left out."""
    if kind == "geobody":
        return np.sqrt(mask_stat(T, 50.0, "body") * mask_stat(T, q, "body"))
    if kind == "geocvar":
        return np.sqrt(mask_stat(T, q, "cvar") * mask_stat(T, 90.0, "body"))
    if kind == "pct":
        return np.nanpercentile(T, q, axis=0)
    if kind == "body":  # the mean of the best (lowest) q %: the m = ceil(n q / 100) smallest finite values
        X = np.sort(np.where(np.isfinite(T), T, np.inf), axis=0)  # ascending, the invalid ones last
        n = np.isfinite(T).sum(axis=0)
        m = np.maximum(np.ceil(n * q / 100).astype(int), 1)
        rank = np.arange(T.shape[0]).reshape((-1,) + (1,) * (T.ndim - 1))
        low = np.where(rank < m, X, 0.0)
        with np.errstate(invalid="ignore"):
            return np.where(n > 0, low.sum(axis=0) / m, np.nan)
    if kind != "cvar":
        raise ValueError(kind)
    X = np.sort(np.where(np.isfinite(T), T, -np.inf), axis=0)[::-1]  # descending, the invalid ones last
    n = np.isfinite(T).sum(axis=0)
    m = np.maximum(np.ceil(n * (1 - q / 100)).astype(int), 1)
    rank = np.arange(T.shape[0]).reshape((-1,) + (1,) * (T.ndim - 1))
    top = np.where(rank < m, X, 0.0)
    with np.errstate(invalid="ignore"):
        return np.where(n > 0, top.sum(axis=0) / m, np.nan)


def mask_label(q: float, kind: str = "pct") -> str:
    return MASK_STATS[kind].format(q=q, tail=100 - q) + " of the weekly TRD"


def decreasing_fit(y: np.ndarray) -> np.ndarray:
    """The best non-increasing fit to y (pool adjacent violators), NaN-free input."""
    blocks = [[float(v), 1] for v in y]
    i = 0
    while i < len(blocks) - 1:
        if blocks[i][0] < blocks[i + 1][0]:  # an increase: merge
            v = (blocks[i][0] * blocks[i][1] + blocks[i + 1][0] * blocks[i + 1][1]) / (blocks[i][1] + blocks[i + 1][1])
            blocks[i] = [v, blocks[i][1] + blocks[i + 1][1]]
            del blocks[i + 1]
            i = max(i - 1, 0)
        else:
            i += 1
    return np.concatenate([[v] * n for v, n in blocks])


def soft_objective(v: float, q: float, cap: float, lam: float) -> dict:
    """A candidate at its own fee (--fee-mode searched): its objective v less lam x the excess of its mask statistic q
    over the cap. Continuous in every parameter, the fee included: no fee is solved, so nothing jumps where q is flat
    in the fee near the cap."""
    excess = max(0.0, q - cap) if np.isfinite(q) else float("nan")
    ok = np.isfinite(v) and np.isfinite(q)
    return dict(value=float(v - lam * excess) if ok else -1.0, raw=float(v), q=float(q), excess=float(excess),
                within=bool(ok and q <= cap), feasible=bool(ok))


def objective(A: np.ndarray, Q: np.ndarray, fees: list[float], cap: float, penalty: float = 0.5) -> dict:
    """A candidate's value from its fee sweep: A[k] the mean yb_apy_trd_adj and Q[k] the mask statistic (mask_stat of
    the weekly TRD) at fee k. Q is fitted non-increasing in the fee; the candidate's fee is where the fit crosses the cap
    (log-linear between sweep points), its value the mean APR there; where the cap holds already at the lowest fee, the
    best feasible sweep point. No feasible fee: the value at the highest fee less penalty x relative excess (so CMA-ES
    is pulled back toward the feasible region)."""
    lf = np.log(np.asarray(fees))
    ok = np.isfinite(A) & np.isfinite(Q)
    if ok.sum() < 2:
        return dict(value=-1.0, fee=np.nan, apr=np.nan, q=np.nan, feasible=False)
    lf, A, Q = lf[ok], A[ok], Q[ok]
    Qf = decreasing_fit(Q)
    feas = Qf <= cap + 1e-12
    if not feas.any():
        excess = (Qf[-1] - cap) / max(cap, 1e-9)
        return dict(value=float(A[-1] - penalty * excess), fee=float(np.exp(lf[-1])), apr=float(A[-1]), q=float(Qf[-1]),
                    feasible=False)
    pts = [(float(A[k]), float(np.exp(lf[k])), float(Qf[k])) for k in np.where(feas)[0]]
    k = int(np.argmax(feas))  # the first feasible sweep point
    if k > 0 and Qf[k - 1] > cap:  # the crossing between k - 1 and k
        t = (Qf[k - 1] - cap) / (Qf[k - 1] - Qf[k]) if Qf[k - 1] != Qf[k] else 1.0
        pts.append((float(A[k - 1] + t * (A[k] - A[k - 1])), float(np.exp(lf[k - 1] + t * (lf[k] - lf[k - 1]))), cap))
    a, f, q = max(pts)
    return dict(value=a, fee=f, apr=a, q=q, feasible=True)
