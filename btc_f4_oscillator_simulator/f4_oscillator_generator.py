"""
F4 Step-Equilibrium Noisy Oscillator & Multi-Scale Bitcoin Trajectory Simulator
===============================================================================
Derived from "The Living Tree of the Zero Universe" (Chapters 186 & 187):

1. TREATISE ALGEBRAIC CONSTANTS USED IN THE SIMULATOR:
   - Fine-structure inverse: alpha^-1 = 137 + (4 ln 2)/77 ≈ 137.0360076
   - Continuous self-closure productive floor: x* = alpha^(x*) ≈ 0.26778532 (Thm. 764)
   - First vacuum half-offset: b = (1 - x*)/2 ≈ 0.36610734 (Thm. 768)
   - Complementary triage root: 1 - b = (1 + x*)/2 ≈ 0.63389266 (Thm. 783, Table 187.4)
   - Spatial expansion / leverage ceiling: x_2 = 2 + sqrt(3) ≈ 3.73205081 (Thm. 770)
   - Inverse-cubic power-law tail exponent: alpha_tail = nu = x_2 - 1 = 1 + sqrt(3) ≈ 2.73205081 (Eq. 186.29)
   - Elastic-to-cascade crossover ratio: x_c / sigma = sqrt(3) ≈ 1.73205081 (Thm. 774(ii), Eq. 186.44)
   - Cartan condition number: kappa = cot^2(pi/24) - 1 ≈ 56.6954805 (Thm. 763(i), Eq. 186.2)
   - Lorentzian corridor half-width: Delta_rho_1/2 = 1 / sqrt(2*kappa) ≈ 0.09390322 (Thm. 774(ii))
   - Cartan downside leverage skew: A_23 = (|A_23| - |A_32|)/(h_Cox + 1) = 1/13 ≈ 0.07692308 (Eq. 186.30)
   - Chevalley Knight-jump gap fraction: f_gap = h_Cox^2 / 816 = 144/816 = 3/17 ≈ 17.647% (Eq. 186.16)
   - Continuous order-book charge drainage fraction: 1 - f_gap = 14/17 ≈ 82.353% (Eq. 186.16)
   - Golden-ratio retail stop-sweep gap: Delta_sweep = (1 - b) - phi^-1 ≈ 0.01585867 (Eq. 187.3)
   - Rayleigh doublet / Rozhdestvensky hook ratio: R_Rayleigh = Delta_sweep / Delta_rho_1/2 ≈ 0.16888316 (Eq. 187.4)
   - Inverse Basel Weyl-chamber coprime coherence ratio: q_Basel = 1/zeta(2) = 6/pi^2 ≈ 0.60792710 (Eq. 187.20)

2. FINITE ASYMPTOTIC SATURATION VALUE OF BITCOIN (Theorems 771(ii) & 777(iii)):
   Because each halving's log-equilibrium step decays by q_Basel = 6/pi^2 < 1:
       Delta_x_k = (x_2 - x*) * (6 / pi^2)^k * ln(2)   (k = 0, 1, 2, ...)
   the cumulative log-price gain over all future halvings (k -> infinity) converges to a finite geometric sum:
       Delta_x_inf = ((x_2 - x*) * ln(2)) / (1 - 6/pi^2) ≈ 6.1244925
   Anchored at P_base = $650.00 at the July 9, 2016 Halving 2 boundary, the real purchasing-power
   equilibrium price saturates at a finite ceiling rather than diverging to infinity:
       P_eq^(infinity) = $650 * exp(6.1244925) ≈ $296,993  (in constant 2016 purchasing-power USD).

3. EMPIRICAL BOUNDARY / SCALE ANCHORS & STRUCTURAL CHOICES:
   - P_base = $650.00 USD: Historical BTC price at Halving 2 (July 9, 2016, t = 0 boundary condition).
   - sigma0_hourly = 0.01240: Initial Epoch-0 (July 9, 2016) baseline 1-hour return volatility scale.
     Across continuous halving time t / T_H, baseline volatility contracts along block issuance halving
     2^(-t / T_H) toward the self-closure floor x* = 0.267785:
         sigma_base(t) = sigma0_hourly * [x* + (1 - x*) * 2^(-t / T_H)].
   - Note on model provenance: While individual dimensionless constants (x*, b, x_2, nu, A_23, etc.)
     are drawn from the treatise, the specific multi-factor architecture (4 AR(1) rungs split into
     Log-Normal 16d/91d slow weather and bounded Inverse-Gamma 1h/4h/36h bursts, variance cap at 3.0,
     post-shock local Cartan chamber ringing around the new shelf via enable_post_shock_chop,
     the rare-event deleveraging-cascade & liquidity-refill tail extension via enable_deleveraging_cascade,
     cycle-phase modulation, and the 2024 ETF front-running ramp) represents structural modeling choices
     iteratively calibrated against 2017–2026 Binance BTCUSDT multi-horizon and AMM stress diagnostics.
"""

import math
from collections import deque
from datetime import datetime, timezone
import numpy as np
from scipy.stats import norm, gamma as gamma_dist
from scipy.special import erf
from scipy.signal import lfilter
from dataclasses import dataclass, replace
from typing import Tuple, Optional, Dict, List, Sequence

HALVING2_UTC = datetime(2016, 7, 9, 16, 46, 13, tzinfo=timezone.utc)   # Block 420,000 (Epoch 0 start)
HALVING3_UTC = datetime(2020, 5, 11, 19, 23, 43, tzinfo=timezone.utc)  # Block 630,000 (Epoch 1 start)
HALVING4_UTC = datetime(2024, 4, 20, 0, 9, 27, tzinfo=timezone.utc)    # Block 840,000 (Epoch 2 start)
REAL_HALVING_UTCS: Tuple[datetime, ...] = (HALVING2_UTC, HALVING3_UTC, HALVING4_UTC)
REAL_HALVING_HOURS: Tuple[float, ...] = tuple(
    (dt - HALVING2_UTC).total_seconds() / 3600.0 for dt in REAL_HALVING_UTCS
)


def _parse_utc_to_halving_hours(ts: object) -> float:
    """Converts a UTC datetime or ISO-8601 string to hours since Halving 2 (2016-07-09 16:46:13 UTC)."""
    if isinstance(ts, datetime):
        dt = ts
    else:
        s = str(ts).strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return float((dt - HALVING2_UTC).total_seconds() / 3600.0)


def solve_x_star(tol: float = 1e-14) -> float:
    """Solves continuous fine-structure self-closure x* = alpha^(x*) via Newton-Raphson (Theorem 764)."""
    ln2 = math.log(2.0)
    alpha_inv = 137.0 + (4.0 * ln2) / 77.0
    alpha = 1.0 / alpha_inv
    ln_a = math.log(alpha)
    x = 0.2678
    for _ in range(60):
        dx = (x - (alpha ** x)) / (1.0 - (alpha ** x) * ln_a)
        x -= dx
        if abs(dx) < tol:
            break
    return x


# Precompute fundamental constants for dataclass defaults
_X_STAR = solve_x_star()
_B_OFFSET = 0.5 * (1.0 - _X_STAR)
_TRIAGE_1_MINUS_B = 1.0 - _B_OFFSET
_X2_LEVERAGE = 2.0 + math.sqrt(3.0)
_DF_F4 = 1.0 + math.sqrt(3.0)
_KAPPA_F4 = (1.0 / math.tan(math.pi / 24.0)) ** 2 - 1.0
_DELTA_RHO_HALF = 1.0 / math.sqrt(2.0 * _KAPPA_F4)
_PHI_INV = 2.0 / (1.0 + math.sqrt(5.0))
_DELTA_SWEEP = _TRIAGE_1_MINUS_B - _PHI_INV
_RAYLEIGH_HOOK = _DELTA_SWEEP / _DELTA_RHO_HALF
_BASEL_COHERENCE = 6.0 / (math.pi ** 2)
_KNIGHT_GAP_FRAC = 144.0 / 816.0  # 3/17
_CARTAN_SKEW_A23 = 1.0 / 13.0


@dataclass
class F4OscillatorConfig:
    # =========================================================================
    # A. HARD-SET TREATISE ALGEBRAIC CONSTANTS (Zero Free Parameters)
    # =========================================================================
    alpha_inv: float = 137.0 + (4.0 * math.log(2.0)) / 77.0 # 137.0360076 (Fine-structure inverse, Thm. 764)
    x_star: float = _X_STAR                                 # 0.26778532 (Productive self-closure floor, Thm. 764)
    b_offset: float = _B_OFFSET                             # 0.36610734 (1st vacuum half-offset, Thm. 768)
    triage_1_minus_b: float = _TRIAGE_1_MINUS_B             # 0.63389266 (2nd triage level, Thm. 783)
    x2_leverage: float = _X2_LEVERAGE                       # 3.73205081 (Spatial expansion root 2+sqrt(3), Thm. 770)
    df_f4: float = _DF_F4                                   # 2.73205081 (Tail exponent alpha_tail = 1+sqrt(3), Eq. 186.29)
    xc_sigma_ratio: float = math.sqrt(3.0)                  # 1.73205081 (Elastic-yield crossover x_c/sigma, Eq. 186.44)
    kappa_f4: float = _KAPPA_F4                             # 56.6954805 (Cartan condition number, Eq. 186.2)
    delta_rho_half: float = _DELTA_RHO_HALF                 # 0.09390322 (Lorentzian half-width 1/sqrt(2*kappa))
    cartan_skew_a23: float = _CARTAN_SKEW_A23               # 1/13 ≈ 0.07692308 (Downside skew, Eq. 186.30)
    knight_gap_frac: float = _KNIGHT_GAP_FRAC               # 3/17 ≈ 0.17647059 (Discontinuous Knight gap, Eq. 186.16)
    charge_drain_frac: float = 1.0 - _KNIGHT_GAP_FRAC       # 14/17 ≈ 0.82352941 (Continuous charge drainage, Eq. 186.16)
    delta_sweep: float = _DELTA_SWEEP                       # 0.01585867 (Stop-hunt sweep gap (1-b) - phi^-1, Eq. 187.3)
    rayleigh_hook_ratio: float = _RAYLEIGH_HOOK             # 0.16888316 (Rozhdestvensky hook ratio, Eq. 187.4)
    basel_coherence: float = _BASEL_COHERENCE               # 6/pi^2 ≈ 0.60792710 (Inverse Basel ratio, Eq. 187.20)

    # =========================================================================
    # B. HARD-SET PROTON-COMPTON FRUSTRATION LADDER TIMESCALES & WEIGHTS
    # =========================================================================
    halving_period_hours: float = 35064.0                   # Uniform 4-yr legacy period (used when use_real_halving_times=False)
    use_real_halving_times: bool = True                     # Align halvings to real mainnet block times (H2 Jul 2016, H3 May 2020, H4 Apr 2024)
    future_halving_period_hours: float = 35000.0            # Nominal 210,000 blocks * 10 min spacing after last explicit halving (H5 ~2028-04-17)
    future_halving_times_utc: Optional[Tuple[object, ...]] = None  # Optional UTC overrides for future halvings (H5, H6, ...) after real H2-H4
    halving_times_utc: Optional[Tuple[object, ...]] = None         # Optional full override of halving UTC timestamps from H2 (k=0) onward
    halving_times_hours: Optional[Tuple[float, ...]] = None        # Optional explicit halving boundary times in hours since Halving 2 (k=0)
    tether_timescale_hours: float = 8766.0                  # Annual fiscal shell (m = 103, dim F4 = 52 weeks)
    fast_half_period_hours: float = 0.5 * 8766.0            # 6-month fast shell (m = 102, |Phi+(F4)| = 24 roots)

    # 4-Rung Proton-Compton Volatility Cascade (m in {90..93, 95, 98, 101})
    # Rung timescales in hours: [4h (intraday), 36h (diurnal), 384h (16d options), 2190h (91.25d quarter)]
    rung_taus_hours: Tuple[float, ...] = (4.0, 36.0, 384.0, 2190.0)
    # Parameter-free F4 shell weights: (b, 1/2, 6/pi^2, 1/sqrt(3)) = (0.3661, 0.5000, 0.6079, 0.5774)
    rung_amplitudes: Tuple[float, ...] = (
        _B_OFFSET,
        0.5,
        _BASEL_COHERENCE,
        1.0 / math.sqrt(3.0),
    )
    # Instantaneous local thermal share: c_0 = 1 / h_Cox = 1/12 ≈ 0.083333
    white_vol_share: float = 1.0 / 12.0

    # Pre-Halving Spot ETF Reflexive Front-Running (Theorem 778: Broadcast Oracle Absorption at t1 < t2)
    # Window = 1 quarter (m = 101 = 2,190h) before Halving 4 (Jan-Apr 2024).
    # Absorbed fraction = continuous charge drainage fraction 14/17 ≈ 82.35% (Eq. 186.16), leaving 3/17 at block.
    enable_etf_frontrun: bool = True
    etf_frontrun_window_hours: float = 2190.0
    etf_frontrun_fraction_ep2: float = 1.0 - _KNIGHT_GAP_FRAC  # 14/17 ≈ 0.82352941

    # Fast-Not-Instant Microstructure & Rozhdestvensky Hook Parameters (Hard-Set from x* and A_23)
    enable_fast_cascade: bool = True
    enable_post_shock_chop: bool = True                     # Post-shock local Cartan chamber ringing around new shelf
    hook_decay_rate: float = _X_STAR                        # Hourly D1 throwback relaxation rate = x* ≈ 0.267785
    garch_alpha: float = _CARTAN_SKEW_A23                   # Reactive variance innovation weight = 1/13 ≈ 0.076923
    garch_beta: float = 1.0 - _DELTA_RHO_HALF - _DELTA_SWEEP  # Persistence = 1 - Delta_rho_1/2 - Delta_sweep ≈ 0.890238

    # Empirical Bidirectional Leverage-Cascade & Short-Squeeze Breakout Tail Extension
    # (Qualitative motivation: Theorems 766/771/774/776 order-book evaporation & leverage rupture,
    #  Section 186.3.1 / Eq. 187.7 zero-balance retracement attractors {x*, b, 1/2, 1-b}, and
    #  Prop. 765(ii) 3-wave A-B-C spatial relaxation; arrival clock & duration are empirically
    #  calibrated against 2017-2026 BTC crashes [Mar 2020, May 2021, Jun/Nov 2022, Aug 2024, Feb/Dec 2026]
    #  and calm-compression short-squeeze breakouts [Apr 2019, Jan 2023, Feb 2024, Aug 2026].)
    enable_deleveraging_cascade: bool = True
    cascade_hazard_per_yr: float = 0.58                     # Cycle-avg downward liquidation hazard (phase-modulated below)
    cascade_phase_modulation: bool = True                   # Phase-dependent fragility: 1.0x [0,b), 1.6x [b,1-b), 0.35x [1-b,1) + drawdown boost
    cascade_drift_med: float = 0.19                         # Core forced-selling log drift (with vol boost -> -22..-48% 72h)
    cascade_drift_scale: float = 0.08                       # Pareto(alpha_tail = 1+sqrt(3)) severity overhang scale
    cascade_drift_cap: float = 0.45                         # Upper cap on drift component (bounds tail near Mar 2020 ~-50%)
    cascade_vol_boost: float = 3.6                          # Conductance-collapse volatility multiplier during waterfall
    cascade_vol_boost_cap: float = 4.2                      # Upper cap on conductance-collapse vol multiplier
    cascade_sigma_cap: float = 0.036                        # Legacy v8 fixed hourly sigma cap (~3.6%/h; v10 uses cascade_sigma_cap_mult * base_sig)
    cascade_deadcat_prob: float = 0.11                      # ~11% dead-cat / no-bounce stall share (2/19 real BTC crashes)
    cascade_retrace_mean: float = 0.40                      # Target mean refill share (used when quantized attractors disabled)
    cascade_cooldown_hours: int = 720                       # 30-day cooldown between distinct downward cascades in normal/calm regimes
    cascade_drawdown_cooldown_hours: int = 120              # 5-day cooldown when already in >10% 30d drawdown (allows clustered 2nd legs)
    cascade_drawdown_loc_mult: float = 2.20                 # Local fragility boost when trailing 30d return < -10%
    cascade_hours_min: int = 28                             # Minimum downward waterfall duration (hours, legacy v8 mode)
    cascade_hours_max: int = 64                             # Maximum downward waterfall duration (hours, inclusive, legacy v8 mode)
    cascade_gamma_shape: float = 0.50                       # Bursty Gamma shape for Phase 1 waterfall weights
    cascade_front_loaded: bool = False                      # Legacy exp(-t/1.1T) front-load toggle (False = pure Gamma multi-wave)

    # Treatise Rydberg Radiative Cascade & Volatility-Scaled Capitulation Regime (v10):
    # - Dimensionless scaling in units of current epoch-decayed volatility base_sig(t) / ann_vol(t)
    #   (Theorem 770, Theorem 782(i), Eq. 187.7): crash amplitudes, hourly sigma caps, drawdown triggers,
    #   and calm-squeeze thresholds scale automatically as BTC volatility halves across epochs.
    # - Rydberg radiative cascade (Theorem 782(i)-(iii), Theorem 781(vi) l=4 5D=0D wall):
    #   Delta_l = -1 selection rule steps n in {4, 3, 2} -> 1 (1..3 legs) with transition amplitude
    #   sqrt((1-x*)(n_l^-2 - n_u^-2)) * ann_vol(t), delivering real 1-2d preliminary declines and a
    #   5-wave (3+2, Proposition 765(ii)) Lyman-alpha (2p->1s) climax over 24-44h (NO flash punches).
    # - Slow 6-month (m=102) zero-mean fragility OU F_t partitioned with g_long + exact algebraic
    #   g_short split x* (1h) + (1-b) (4h) + (b-x*) (36h) = 1.0, plus n=1 ground-state Q->0 recovery.
    enable_capitulation_regime: bool = True                 # Toggle v10 Treatise Rydberg volatility-scaled capitulation regime
    fragility_tau_hours: float = 4383.0                     # Slow 6-month (m=102) zero-mean leverage-fragility OU timescale
    fragility_vol_scale: float = 0.13                       # Year-to-year base vol dispersion (partitioned with multi-scale V_long)
    fragility_hazard_scale: float = 2.10                    # Cascade hazard dispersion by fragility state (separates calm vs crash years)
    fragility_sev_scale: float = 0.94                       # Convex Onsager/VPIN fragility-to-depth slope for F_t > 0 (Thm. 766(ii))
    # v15 Multi-Scale Volatility Persistence & Post-Shock VR Tuning (applied when enable_capitulation_regime=True;
    # keeps enable_capitulation_regime=False bit-for-bit identical to v8):
    long_vol_sigma: float = 0.65                            # Multi-scale Log-Normal weather log-vol scale (16d/30d/91d)
    long_vol_weights: Tuple[float, float, float] = (0.18, 0.62, 0.20)  # Variance weights on (16d m=98, 30d m=99, 91d m=101)
    long_vol_tanh_cap: float = math.sqrt(3.0)               # Smooth Cartan elastic yield ceiling sqrt(3) on macro log-vol
    short_cavity_tau_hours: float = 1.4                     # Fast m=91 intraday short-root cavity AR(1) timescale (hours)
    short_cavity_cap_mult: float = 2.30                     # Bounded Inverse-Gamma 1h cavity ceiling paired with full V_long
    capitulation_vol_scale: float = 1.032                   # RMS annual vol normalization (keeps sigma0_hourly=0.01175 v8-exact)
    post_shock_chop_rate: float = _X_STAR                   # Post-shock local Cartan chamber restoring rate = x* ≈ 0.2678
    post_shock_dipole_mult: float = 1.35                    # Post-shock Cartan dipole multiplier on A_23 = 1/13
    post_shock_run_frac: float = 0.11                       # Calm-breakout q_run continuation fraction alongside multi-day cascades
    cascade_climax_bounce_min: int = 104                    # Phase-2 climax rebound min duration (h; 4.5-6.5d inside 1w VR window)
    cascade_climax_bounce_max: int = 152                    # Phase-2 climax rebound max duration (h)
    cascade_calm_bounce_min: int = 66                       # Phase-2 single-shell rebound min duration (h)
    cascade_calm_bounce_max: int = 108                      # Phase-2 single-shell rebound max duration (h)
    cascade_bounce_wavec_min: int = 58                      # Phase-2 A-B-C Wave C min duration (h; keeps 72h bear maxup realistic)
    squeeze_calm_boost_mult: float = 0.58                   # Multiplier on squeeze_calm_boost in v15 (rebalanced for realistic 30d calm valleys)
    cascade_unstressed_mult: float = 0.02                   # Minimal cascade hazard when dd30_in_vol < trigger_1_vol
    cascade_dd_trigger_1: float = 0.125                     # Legacy v9 absolute 1st drawdown trigger (kept for config compatibility)
    cascade_dd_trigger_2: float = 0.205                     # Legacy v9 absolute 2nd drawdown trigger (kept for config compatibility)
    cascade_dd_trigger_1_vol: float = 0.38                  # v10+ 1st drawdown stress threshold in units of local regime ann_vol
    cascade_dd_trigger_2_vol: float = 0.50                  # v10+ 2nd drawdown stress threshold in units of local regime ann_vol
    cascade_dd_boost_1: float = 16.0                        # Hazard boost when dd30_in_vol >= trigger_1_vol
    cascade_dd_boost_2: float = 260.0                       # Hazard boost when dd30_in_vol >= trigger_2_vol
    cascade_climax_base_frac: float = 0.45                  # Legacy v9 climax base frac (kept for config compatibility)
    cascade_dd_sev_slope: float = 0.85                      # Legacy v9 dd severity slope (kept for config compatibility)
    cascade_sigma_cap_mult: float = 2.22                    # Volatility-scaled hourly sigma cap (x phase-modulated base_sig)
    cascade_rydberg_scale: float = 0.195                    # Dimensionless Rydberg amplitude prefactor on sqrt((1-x*)(n_l^-2 - n_u^-2))*ann_vol
    cascade_rydberg_pareto: float = 0.100                   # Pareto(1+sqrt(3)) severity overhang on Lyman-alpha (2p->1s) climax
    cascade_drift_cap_vol: float = 0.90                     # Upper cap on single-leg drift in units of local regime ann_vol
    cascade_single_leg_log_cap: float = 0.68                # Absolute single-leg log-drop ceiling (prevents >50% 2d legs distorting VR)
    cascade_exog_frag_threshold: float = 1.10               # Uniform epoch-blind fragility z-threshold for multi-leg crashes outside Markdown
    cascade_exog_frag_halving_pre: float = 0.48             # Legacy v13 per-era field (unused in general epoch-blind v14; kept for config compat)
    cascade_exog_frag_markup_pre: float = 1.02              # Legacy v13 per-era field (unused in general epoch-blind v14; kept for config compat)
    cascade_exog_frag_markup_post: float = 1.90             # Legacy v13 per-era field (unused in general epoch-blind v14; kept for config compat)
    cascade_exog_frag_accum: float = 2.25                   # Legacy v13 per-era field (unused in general epoch-blind v14; kept for config compat)
    cascade_calm_wash_cap_vol: float = 0.42                 # Single-shell non-Markdown washout leg cap in units of local regime ann_vol
    cascade_calm_dd_budget_accum: float = 0.46              # Legacy v13 calm budget (unused in general epoch-blind v14; kept for config compat)
    cascade_calm_dd_budget_markup: float = 0.58             # Legacy v13 calm budget (unused in general epoch-blind v14; kept for config compat)
    cascade_dd_sev_slope_vol: float = 0.55                  # Climax severity growth with prior drawdown / ann_vol
    cascade_climax_hours_min: int = 30                      # Lyman-alpha (2p->1s) 5-wave climax min duration (h, crisp 30-46h < 72h)
    cascade_climax_hours_max: int = 46                      # Lyman-alpha (2p->1s) 5-wave climax max duration (h, <72h)
    cascade_mid_bounce_min: int = 68                        # Inter-leg Rydberg relief bounce min duration (h; bounce+cooldown ~7d m=97)
    cascade_mid_bounce_max: int = 100                       # Inter-leg Rydberg relief bounce max duration (h)
    cascade_mid_cooldown_min: int = 80                      # Inter-leg Rydberg consolidation cooldown min duration (h)
    cascade_mid_cooldown_max: int = 116                     # Inter-leg Rydberg consolidation cooldown max duration (h)
    cascade_multileg_p2: float = 0.32                       # Fragile-regime prob of n_start=3 (2-leg: 3->2->1 Balmer + Lyman)
    cascade_multileg_p3: float = 0.55                       # Fragile-regime prob of n_start=4 (3-leg: 4->3->2->1 Paschen + Balmer + Lyman)
    cascade_climax_cooldown_hours: int = 4320               # 180-day leverage-rebuild cooldown after n=1 ground-state purge
    cascade_purge_hours: int = 720                          # 30-day post-climax n=1 (Q->0) quiet-base window
    cascade_purge_bid_strength: float = 0.115               # Level-3 Archive spot-accumulation bid near n=1 bottom during purge & bounce
    cascade_rebound_vol_decay: float = 0.24                 # Cooled Phase 2 rebound vol boost after Q->0 climax
    cascade_rebound_cap_mult: float = 0.92                  # Sub-linear Phase 2 rebound reference cap at 45% vol baseline
    cascade_rebound_vol_exp: float = 0.26                   # Sub-linear Phase 2 rebound vol exponent (keeps low-vol bounce full, high-vol maxup clean)
    squeeze_drift_vol_med: float = 0.31                     # Upward squeeze drift in units of local ann_vol
    squeeze_drift_vol_scale: float = 0.06                   # Upward squeeze Pareto overhang in units of local ann_vol
    squeeze_drift_cap_vol: float = 0.48                     # Upward squeeze drift cap in units of local ann_vol
    squeeze_calm_range_vol: float = 0.32                    # Calm-compression 30d range threshold in units of local ann_vol (~15% in 2025-26)
    squeeze_sigma_cap_mult: float = 3.0                     # Volatility-scaled hourly sigma cap during squeezes (x base_sig)
    squeeze_vol_exponent: float = 0.55                      # Sub-linear high-vol squeeze scaling (caps 2018 overshoot, exact at 50% vol)
    squeeze_5wave_gamma_shape: float = 0.22                 # Bursty Prop 765(ii) 5-wave (3+2) calm-squeeze Gamma shape (g1 ~4.2%, vr72 ~8.2)

    # Para-Market Singlet (S=0, Delta_S=0) Clean E1 Dipole 4-6h Impulses (v11, Theorem 783(ii)):
    # Everyday ~4-sigma 4-6h repricing impulses (zero mean, sub-linearly scaled, ~2 sig/h -> zero effect on max1h_sig)
    # that close the low-volatility (2023-2026) 6-hour fast-move gap without clumping or inflating VR.
    enable_e1_dipole_impulses: bool = True                  # Toggle v11+ Para-Market Singlet E1 3-5h dipole impulses (active with capitulation regime)
    e1_dipole_hazard_per_yr: float = 26.0                   # Mean arrival rate of clean 3-5h E1 dipole impulses per year
    e1_dipole_amp_min: float = 0.030                        # Smooth lower bound on E1 dipole log amplitude at 47% baseline vol
    e1_dipole_amp_max: float = 0.078                        # Smooth upper bound on E1 dipole log amplitude at 47% baseline vol
    e1_dipole_amp_scale: float = 0.054                      # Mean Gamma amplitude of E1 dipole impulses at 47% baseline vol
    e1_dipole_gamma_shape: float = 5.0                      # Smooth Gamma shape for wide 3-7.8% E1 impulse spectrum (no 5% cliff)
    e1_dipole_vol_exponent: float = 0.40                    # Sub-linear vol exponent on (ann_vol / 0.47)
    e1_dipole_cooldown_hours: int = 96                      # 4-day minimum spacing between distinct E1 dipole impulses

    # Upward Short-Squeeze / Calm-Compression Breakout Cascade (Apr 2019, Jan 2023, Aug 2026)
    enable_squeeze_cascade: bool = True
    squeeze_hazard_per_yr: float = 0.075                    # Minimal active-regime base hazard (~0.075/yr)
    squeeze_calm_boost: float = 16.0                        # Strong coiling boost when trailing 30d range <= 15% (~1.20/yr while calm)
    squeeze_calm_range_max: float = 0.15                    # 30-day calm-compression threshold (15% high/low range)
    squeeze_drift_med: float = 0.175                        # Core upward short-squeeze log drift (+20..+28% peak 72h climb)
    squeeze_drift_scale: float = 0.025                      # Pareto(alpha_tail) severity overhang scale
    squeeze_drift_cap: float = 0.240                        # Upper cap on upward squeeze drift (prevents >+40% overshoots)
    squeeze_vol_boost: float = 1.45                         # Low vol boost -> reproduces steady, low-pullback real climbs (-1.0..-1.8% dd)
    squeeze_sigma_floor: float = 0.0045                     # Gentle hourly vol floor during calm climb (~0.45%/h)
    squeeze_sigma_cap: float = 0.018                        # Hourly sigma cap during upward short squeeze
    squeeze_hold_prob: float = 0.45                         # ~45% near-zero giveback shelf-hold share (Jan 2023, Aug 2026)
    squeeze_cooldown_hours: int = 720                       # 30-day minimum cooldown between distinct upward squeezes
    squeeze_hours_min: int = 36                             # Minimum upward squeeze climb duration (hours)
    squeeze_hours_max: int = 64                             # Maximum upward squeeze climb duration (hours, inclusive)
    squeeze_gamma_shape: float = 0.45                       # Bursty positive Gamma shape for Phase 3 climb weights
    squeeze_pause_mult: float = 0.25                        # Consolidation pause weight multiplier between advancing legs
    squeeze_pause_hours: int = 3                            # Duration (hours) of each brief consolidation pause (0 disables pauses)
    squeeze_front_loaded: bool = False                      # Legacy exp(-t/1.1T) front-load toggle (False = multi-wave climb)

    # Epoch-Invariant Macro Oscillator & Conjugate Markup Momentum (v17):
    # Scales anharmonic softening by dimensionless epoch detuning u = delta / Delta_x_k around the m=103
    # annual half-period (365.25d) so cycle tops (~520-550d = b*T_H) and bear durations (~370-400d = x**T_H)
    # stay invariant across halvings, relaxes the over-stiff 6-month tether pinch, and adds conjugate
    # multi-leg Markup burst-stacking in the Q2-Q3 post-halving expansion window.
    enable_epoch_invariant_oscillator: bool = True          # Toggle v17 epoch-invariant m=103 macro oscillator & non-pinching tether
    oscillator_half_period_hours: float = 8766.0            # Base m=103 annual half-period (365.25d -> bear bottom ~375d, top ~530d)
    oscillator_norm_kappa: float = 1.0                      # Dimensionless Lorentzian softening on (delta / Delta_x_k)^2
    oscillator_stiffness_scale: float = 0.05                # Non-pinching Cartan corridor cubic stiffness scale
    oscillator_skel_coupling_scale: float = 0.25            # Gentle oscillator-skeleton spring coupling scale
    oscillator_tether_scale: float = 0.40                   # Non-pinching corridor tether drift scale
    oscillator_markup_up_tether_scale: float = 0.15         # Relaxed upward tether during post-halving Markup (ph < b)
    enable_markup_momentum: bool = True                     # Toggle v17 conjugate multi-leg Markup burst stacking in Q2-Q3 post-halving
    markup_phase_min: float = 0.06                          # Post-halving expansion window start (~87d after halving)
    markup_phase_max: float = 0.25                          # Post-halving expansion window end (~365d after halving)
    markup_hazard_mult: float = 20.0                        # Expansion-window upward breakout hazard multiplier
    markup_momentum_boost: float = 1.8                      # Self-exciting momentum multiplier when trailing 30d rise >= 0.25*ann_vol
    markup_multileg_p2: float = 0.35                        # Prob of 2-leg stacked markup breakout sequence
    markup_multileg_p3: float = 0.30                        # Prob of 3-leg stacked markup breakout sequence
    markup_leg_amp_scale: float = 0.76                      # Compact per-leg amplitude scale for stacked markup bursts
    markup_interleg_cooldown_min: int = 96                  # Min inter-leg shelf consolidation between stacked markup legs (h)
    markup_interleg_cooldown_max: int = 192                 # Max inter-leg shelf consolidation between stacked markup legs (h)

    # =========================================================================
    # C. EMPIRICAL DIMENSIONAL SCALE ANCHOR (Only 1 Volatility Scale Input)
    # =========================================================================
    # Epoch-0 (July 9, 2016 Halving 2) baseline hourly volatility scale sigma_0.
    # Decays continuously along block issuance halving 2^(-t/T_H) (Eq. 187.7 two-beam
    # crossover resonance 1/2) toward the continuous self-closure floor x* = 0.267785:
    #     sigma_base(t) = sigma0_hourly * [x* + (1 - x*) * 2^(-t / T_H)]
    sigma0_hourly: float = 0.01175


class F4StepOscillatorGenerator:
    """
    Generates Bitcoin price trajectories where:
      - Halvings act as instantaneous S2F equilibrium step shifts,
      - Price responds as a noisy underdamped F4 anharmonic oscillator around the new equilibrium,
      - Volatility clusters across a 4-rung Proton-Compton timescale ladder with 1/13 downside skew,
      - Extreme jumps (> sqrt(3)*sigma) unfold rapidly via 3/17 Knight gap + 14/17 intra-hour charge
        drainage and exhibit the treatise's fine-structure D1 throwback / Rozhdestvensky price hook.
    """

    def __init__(
        self,
        config: Optional[F4OscillatorConfig] = None,
        future_halving_times_utc: Optional[Sequence[object]] = None,
        halving_times_utc: Optional[Sequence[object]] = None,
        halving_times_hours: Optional[Sequence[float]] = None,
    ):
        cfg = config if config is not None else F4OscillatorConfig()
        overrides = {}
        if future_halving_times_utc is not None:
            overrides["future_halving_times_utc"] = tuple(future_halving_times_utc)
        if halving_times_utc is not None:
            overrides["halving_times_utc"] = tuple(halving_times_utc)
        if halving_times_hours is not None:
            overrides["halving_times_hours"] = tuple(float(x) for x in halving_times_hours)
        self.config = replace(cfg, **overrides) if overrides else cfg

    def _use_custom_halving_schedule(self) -> bool:
        """Returns True if real/custom halving timestamps should be used instead of the legacy uniform grid."""
        c = self.config
        has_explicit = (
            c.halving_times_hours is not None
            or c.halving_times_utc is not None
            or c.future_halving_times_utc is not None
        )
        if has_explicit:
            return True
        # Preserve exact v8 bit-for-bit compatibility when enable_capitulation_regime=False with no override
        return bool(c.use_real_halving_times and c.enable_capitulation_regime)

    def get_halving_boundaries_hours(self, min_end_hour: float = 150000.0) -> np.ndarray:
        """
        Returns strictly increasing halving boundary times (hours since Halving 2: 2016-07-09 16:46:13 UTC)
        extending strictly beyond `min_end_hour`.

        Priority:
          1. `config.halving_times_hours` (explicit hours from k=0 onward)
          2. `config.halving_times_utc` (explicit UTC timestamps from k=0 onward)
          3. Real mainnet Halvings 2, 3, 4 + optional `config.future_halving_times_utc`
             (when `use_real_halving_times=True`)
          4. Legacy uniform `k * config.halving_period_hours` (when `use_real_halving_times=False`)

        Any future halvings beyond the last explicit entry extrapolate by `config.future_halving_period_hours`
        (default 35,000.0h = 210,000 blocks * 10 min, placing Halving 5 at 2028-04-17 08:09 UTC).
        """
        c = self.config
        if not self._use_custom_halving_schedule():
            step = float(c.halving_period_hours)
            n_ep = max(6, int(math.floor(max(0.0, float(min_end_hour)) / step)) + 2)
            return np.arange(n_ep, dtype=np.float64) * step

        if c.halving_times_hours is not None:
            base = [float(x) for x in c.halving_times_hours]
        elif c.halving_times_utc is not None:
            base = [_parse_utc_to_halving_hours(ts) for ts in c.halving_times_utc]
        else:
            base = list(REAL_HALVING_HOURS)
            if c.future_halving_times_utc is not None:
                for ts in c.future_halving_times_utc:
                    base.append(_parse_utc_to_halving_hours(ts))

        if len(base) < 1:
            raise ValueError("Halving schedule must contain at least one boundary (Halving 2 at k=0).")
        for i in range(1, len(base)):
            if base[i] <= base[i - 1]:
                raise ValueError(
                    f"Halving boundaries must be strictly increasing (got {base[i]} <= {base[i - 1]} at index {i})."
                )

        fut_step = float(c.future_halving_period_hours)
        if fut_step <= 0.0:
            raise ValueError("future_halving_period_hours must be positive.")
        target_end = max(float(min_end_hour), base[-1] + 1.0)
        while len(base) < 6 or base[-1] <= target_end:
            base.append(base[-1] + fut_step)
        return np.asarray(base, dtype=np.float64)

    def compute_epoch_coordinates(
        self,
        hours: np.ndarray,
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Maps continuous wall-clock hours since Halving 2 to exact halving-epoch coordinates:
          - `epoch_float`: continuous epoch coordinate (integer k at halving boundary k)
          - `epoch_idx`: integer epoch index k = floor(epoch_float)
          - `phase_in_epoch`: fractional position within the current epoch in [0, 1)
        """
        c = self.config
        h = np.asarray(hours, dtype=np.float64)
        if not self._use_custom_halving_schedule():
            epoch_float = h / c.halving_period_hours
            epoch_idx = np.floor(epoch_float).astype(int)
            phase_in_epoch = epoch_float - epoch_idx
            return epoch_float, epoch_idx, phase_in_epoch

        max_h = float(np.max(h)) if h.size > 0 else 0.0
        bounds = self.get_halving_boundaries_hours(min_end_hour=max(0.0, max_h) + 1.0)
        b0 = float(bounds[0])
        epoch_float = np.empty_like(h, dtype=np.float64)
        epoch_idx = np.empty(h.shape, dtype=int)
        phase_in_epoch = np.empty_like(h, dtype=np.float64)

        pos = h >= b0
        if np.any(pos):
            hp = h[pos]
            idx = np.searchsorted(bounds, hp, side="right") - 1
            idx = np.clip(idx, 0, len(bounds) - 2)
            span = bounds[idx + 1] - bounds[idx]
            ph = (hp - bounds[idx]) / span
            epoch_idx[pos] = idx
            phase_in_epoch[pos] = ph
            epoch_float[pos] = idx.astype(np.float64) + ph
        if np.any(~pos):
            hn = h[~pos]
            ef_n = (hn - b0) / c.halving_period_hours
            ei_n = np.floor(ef_n).astype(int)
            epoch_idx[~pos] = ei_n
            phase_in_epoch[~pos] = ef_n - ei_n
            epoch_float[~pos] = ef_n
        return epoch_float, epoch_idx, phase_in_epoch

    def compute_saturation_ceiling(self, initial_price: float = 650.0, max_epochs: int = 33) -> Dict[str, object]:
        """
        Computes the exact analytical and epoch-by-epoch saturation trajectory of Bitcoin's
        F4-damped S2F equilibrium price (Theorems 771(ii) & 777(iii)).
        """
        c = self.config
        q = c.basel_coherence  # 6 / pi^2 ≈ 0.60792710
        dx0 = (c.x2_leverage - c.x_star) * math.log(2.0)  # ≈ 2.4012475

        # Infinite geometric series limit as k -> infinity (S2F -> infinity, block reward -> 0)
        total_log_gain_inf = dx0 / (1.0 - q)  # ≈ 6.1244925
        eq_price_inf = initial_price * math.exp(total_log_gain_inf)

        # Maximum mania overshoot peak in asymptotic regime (+Delta_rho_1/2 or +b*Delta_x_k)
        epochs = np.arange(max_epochs)
        step_increments = dx0 * (q ** epochs)
        cum_log_gains = np.cumsum(step_increments)
        eq_prices = initial_price * np.exp(cum_log_gains)
        mania_peaks = eq_prices * np.exp(c.b_offset * step_increments)
        trough_levels = eq_prices * np.exp(-(c.b_offset ** 2) * step_increments)

        # Secular baseline hourly volatility per epoch: sigma_base(k) = sigma_0 * [x* + (1 - x*) * 2^(-k)]
        sigma_epochs = c.sigma0_hourly * (c.x_star + (1.0 - c.x_star) * (0.5 ** epochs))
        sigma_inf = c.sigma0_hourly * c.x_star

        return {
            "initial_price": initial_price,
            "dx0": dx0,
            "q_basel": q,
            "total_log_gain_inf": total_log_gain_inf,
            "multiplier_inf": math.exp(total_log_gain_inf),
            "P_eq_infinity": eq_price_inf,
            "market_cap_infinity_trillions": (21.0e6 * eq_price_inf) / 1.0e12,
            "sigma_hourly_infinity": sigma_inf,
            "sigma_annual_infinity_pct": sigma_inf * math.sqrt(24.0 * 365.25) * 100.0,
            "epochs": epochs,
            "step_increments": step_increments,
            "eq_prices": eq_prices,
            "mania_peaks": mania_peaks,
            "trough_levels": trough_levels,
            "sigma_epochs": sigma_epochs,
        }

    def compute_equilibrium_staircase(
        self,
        hours: np.ndarray,
        initial_price: float = 650.0
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """
        Computes:
          1. F4-Damped S2F Step-Equilibrium Price P_eq(t) (piecewise constant per epoch),
          2. PlanB Undamped Cubic S2F Staircase P_s2f_planb(t) = 0.4 * S2F^3,
          3. Epoch index array,
          4. Step increments Delta_x_k = (x_2 - x*) * (6 / pi^2)^k * ln(2).
        """
        c = self.config
        epoch_float, epoch_idx, _ = self.compute_epoch_coordinates(hours)
        max_ep = max(6, int(np.max(epoch_idx)) + 1)

        # Parameter-free F4-damped S2F step heights:
        #   Epoch 0 (2016-2020): P_eq = $7,168
        #   Epoch 1 (2020-2024): P_eq = $30,856
        #   Epoch 2 (2024-2028): P_eq = $74,904
        #   Epoch 3 (2028-2032): P_eq = $128,450
        #   Epoch -> infinity:   P_eq^(inf) = $296,993
        step_increments = np.array([
            (c.x2_leverage - c.x_star) * (c.basel_coherence ** k) * math.log(2.0)
            for k in range(max_ep)
        ])

        cum_log_eq = np.log(initial_price) + np.cumsum(step_increments)
        log_eq_series = cum_log_eq[np.clip(epoch_idx, 0, max_ep - 1)].copy()

        # Apply Pre-Halving Spot ETF Reflexive Front-Running Ramp ONLY to the Extraordinary 2024 ETF Event (k=2)
        # Absorbs exactly 14/17 (82.35%, continuous charge drainage fraction) over the m=101 quarter prior to Halving 4.
        if c.enable_etf_frontrun and max_ep > 2:
            target_ep = 2
            front_frac = c.etf_frontrun_fraction_ep2
            bounds = self.get_halving_boundaries_hours(min_end_hour=float(np.max(hours)) + 1.0)
            h_boundary = float(bounds[target_ep])
            pre_mask = (hours >= h_boundary - c.etf_frontrun_window_hours) & (hours < h_boundary)
            if np.any(pre_mask):
                u_ramp = (hours[pre_mask] - (h_boundary - c.etf_frontrun_window_hours)) / c.etf_frontrun_window_hours
                smooth_ramp = 0.5 * (1.0 - np.cos(math.pi * u_ramp))
                log_eq_series[pre_mask] += front_frac * step_increments[target_ep] * smooth_ramp

        f4_eq_price = np.exp(log_eq_series)

        # Undamped PlanB S2F reference staircase: P = 0.4 * (27 * 2^k)^3
        curr_s2f = 27.0 * (2.0 ** epoch_idx)
        planb_s2f_price = 0.40 * (curr_s2f ** 3.0)

        return f4_eq_price, planb_s2f_price, epoch_idx, step_increments

    def generate(
        self,
        n_steps: int,
        initial_price: float = 650.0,
        hours_into_cycle: float = 0.0,
        seed: Optional[int] = 42,
        enable_secular_vol_decay: bool = True,
        base_price: float = 650.0,
        initial_state: Optional[Dict[str, object]] = None,
    ) -> Dict[str, np.ndarray]:
        """
        Simulates n_steps hourly bars using the hard-set F4 step-equilibrium noisy oscillator recipe.
        If hours_into_cycle == 0.0 and base_price == 650.0, initial_price anchors the 2016 staircase;
        if hours_into_cycle > 0.0 (continuation mode), base_price (default $650.0) anchors the 2016
        halving staircase while initial_price sets the starting price at hours_into_cycle.
        If initial_state (from infer_state_from_history) is provided, all latent volatility rungs,
        fragility OU, Cartan GARCH, post-shock local chamber, rolling 30-day high/low history, and
        cooldown/purge states are initialized seamlessly from the conditioned history.
        """
        rng = np.random.default_rng(seed)
        c = self.config
        st = initial_state
        z_cond = None
        if st is not None:
            if "z_sample" in st and st["z_sample"] is not None:
                z_cond = np.asarray(st["z_sample"], dtype=np.float64)
            elif "kalman_mean" in st:
                z_mean = np.asarray(st["kalman_mean"], dtype=np.float64)
                if st.get("sample_posterior", True) and ("kalman_chol" in st):
                    post_rng = np.random.default_rng((seed if seed is not None else 0) + 774199)
                    z_chol = np.asarray(st["kalman_chol"], dtype=np.float64)
                    z_cond = z_mean + z_chol @ post_rng.standard_normal(len(z_mean))
                else:
                    z_cond = z_mean.copy()

        hours = np.arange(n_steps + 1, dtype=np.float64) + hours_into_cycle
        staircase_anchor = initial_price if (hours_into_cycle == 0.0 and base_price == 650.0) else base_price
        f4_eq_price, planb_s2f_price, epoch_idx, step_increments = self.compute_equilibrium_staircase(
            hours, initial_price=staircase_anchor
        )
        log_eq = np.log(f4_eq_price)
        epoch_float_all, _, phase_in_epoch = self.compute_epoch_coordinates(hours)

        # ---------------------------------------------------------------------
        # 1. Anharmonic F4 Lorentzian Softening Resonator Kinematics
        # ---------------------------------------------------------------------
        # By Theorem 766(ii) Eq. (186.12) & Theorem 774(i) Eq. (186.42), effective Onsager conductance
        # is throttled at large detuning |delta| by T_F4(delta) = 1 / (1 + kappa_osc * delta^2), where
        # the macro softening coefficient is twice the net spatial overhang:
        #     kappa_osc = 2 * (x_2 - x*) ≈ 6.92853  (≈ rank(F4) * sqrt(3))
        # yielding effective squared frequency:
        #     omega_eff^2(delta) = omega_fast^2 / (1 + 2 * (x_2 - x*) * delta^2).
        use_ep_inv_osc = bool(c.enable_epoch_invariant_oscillator and c.enable_capitulation_regime)
        use_markup_mom = bool(c.enable_markup_momentum and c.enable_capitulation_regime)
        if use_ep_inv_osc:
            omega_fast = math.pi / c.oscillator_half_period_hours
            omega_fast_sq = omega_fast ** 2
            kappa_osc = c.oscillator_norm_kappa
        else:
            omega_fast = math.pi / c.fast_half_period_hours
            omega_fast_sq = omega_fast ** 2
            kappa_osc = 2.0 * (c.x2_leverage - c.x_star)

        # Damping ratio zeta_f4 from vacuum half-offset amplitude retention b = (1 - x*)/2 per half-cycle:
        zeta_f4 = -math.log(c.b_offset) / math.sqrt(math.pi ** 2 + (math.log(c.b_offset) ** 2))

        # ---------------------------------------------------------------------
        # 2. Orthogonal F4 Short-Root / Long-Root Hierarchical Volatility
        #    (292*.tex Eq. 16.19, 054*.tex Theorems 770 & 774, 223*.tex Thm. 782):
        #    In F4, the 48 roots split 50/50 into 24 Short Roots and 24 Long Roots:
        #    (A) 24 Long Roots ONLY (16d & 91d slow shells) -> Log-Normal Macro Regime
        #        Weather V_long(t) = exp(2*b*g_long - 2*b^2) with scale sigma_long = b ≈ 0.3661;
        #    (B) 24 Short Roots ONLY (1h local, 4h intraday, 36h diurnal shells) -> Bounded
        #        Inverse-Gamma(nu/2) Cavity Bursts V_short(t) driven by the exact unit-sum
        #        triage partition: 1/2 (1h) + b (4h) + x*/2 (36h) = 1, capped at z_c^2 = 3.0.
        # ---------------------------------------------------------------------
        eps = rng.standard_normal(n_steps)
        eps_prev0 = float(st.get("eps_last", 0.0)) if st is not None else 0.0
        eps_lagged = np.concatenate(([eps_prev0], eps[:-1]))

        # Generate 4 stationary unit-normal AR(1) rungs (4h, 36h, 384h, 2190h)
        # Initialized at exact stationary variance 1.0 (no in-sample centering so short
        # continuation windows retain the exact ergodic regime distribution of 2016 slices!)
        # When conditioned via initial_state, z_cond indices [1, 2, 3, 5] provide exact
        # Markov continuation zi = [phi * z_prev] for (4h, 36h, 16d, 91d).
        _rung_z_idx = (1, 2, 3, 5)
        rungs = []
        for k_idx, tau_h in enumerate(c.rung_taus_hours):
            phi = math.exp(-1.0 / tau_h)
            g_indep = rng.standard_normal(n_steps)
            # Outward short-root Cartan weight |A_23| = 2 on fast rungs vs |A_32| = 1 on slow rungs (Eq. 186.30)
            skew_rho = 2.0 * c.cartan_skew_a23 if k_idx < 2 else c.cartan_skew_a23
            combined_innov = (
                math.sqrt(1.0 - skew_rho * skew_rho) * g_indep - skew_rho * eps_lagged
            ) * math.sqrt(1.0 - phi * phi)
            if z_cond is not None and k_idx < len(_rung_z_idx):
                zi_val = phi * float(z_cond[_rung_z_idx[k_idx]])
            else:
                zi_val = rng.standard_normal()
            ar_rung = lfilter([1.0], [1.0, -phi], combined_innov, zi=[zi_val])[0]
            rungs.append(ar_rung)

        # (A) 24 Long Roots ONLY (m=98 16d, m=99 30d, m=101 91d): Log-Normal Macro Weather
        amps = np.array(c.rung_amplitudes, dtype=np.float64)
        w_long = np.array([amps[2] ** 2, amps[3] ** 2], dtype=np.float64)
        w_long /= np.sum(w_long)
        if c.enable_capitulation_regime:
            # v15: Full multi-scale within-year volatility persistence across 16d (m=98), 30d (m=99), 91d (m=101)
            # bounded smoothly at the Cartan elastic yield ceiling sqrt(3) and analytically unit-mean normalized.
            w16, w30, w91 = c.long_vol_weights
            w_tot = max(1e-12, w16 + w30 + w91)
            w16, w30, w91 = w16 / w_tot, w30 / w_tot, w91 / w_tot
            if w30 > 0.0:
                m99_rng = np.random.default_rng((seed if seed is not None else 0) + 774190)
                phi_m99 = math.exp(-1.0 / 720.0)
                r_m99_in = (
                    math.sqrt(1.0 - c.cartan_skew_a23 * c.cartan_skew_a23) * m99_rng.standard_normal(n_steps)
                    - c.cartan_skew_a23 * eps_lagged
                ) * math.sqrt(1.0 - phi_m99 * phi_m99)
                zi_m99 = (phi_m99 * float(z_cond[4])) if z_cond is not None else m99_rng.standard_normal()
                r_m99 = lfilter([1.0], [1.0, -phi_m99], r_m99_in, zi=[zi_m99])[0]
                g_long = math.sqrt(w16) * rungs[2] + math.sqrt(w30) * r_m99 + math.sqrt(w91) * rungs[3]
            else:
                g_long = math.sqrt(w16) * rungs[2] + math.sqrt(w91) * rungs[3]
            sig_long = c.long_vol_sigma
            gcap = c.long_vol_tanh_cap
            g_eff = gcap * np.tanh(g_long / gcap)
            z_norm = np.linspace(-6.0, 6.0, 2001)
            w_zn = norm.pdf(z_norm)
            mean_v_long = float(np.sum(w_zn * np.exp(2.0 * sig_long * gcap * np.tanh(z_norm / gcap))) / np.sum(w_zn))
            regime_var_mult = np.exp(2.0 * sig_long * g_eff) / mean_v_long
        else:
            g_long = math.sqrt(w_long[0]) * rungs[2] + math.sqrt(w_long[1]) * rungs[3]
            sig_long = c.b_offset
            regime_var_mult = np.exp(2.0 * sig_long * g_long - 2.0 * (sig_long ** 2))

        # (B) 24 Short Roots ONLY: Bounded Inverse-Gamma Cavity Bursts
        # v15 exact algebraic partition: b (1h m=90) + (1 - b) (fast intraday m=91) = 1.0
        eta_1h = rng.standard_normal(n_steps)
        if c.enable_capitulation_regime:
            m91_rng = np.random.default_rng((seed if seed is not None else 0) + 774191)
            phi_m91 = math.exp(-1.0 / c.short_cavity_tau_hours)
            rho_m91 = 2.0 * c.cartan_skew_a23
            r_m91_in = (
                math.sqrt(1.0 - rho_m91 * rho_m91) * m91_rng.standard_normal(n_steps)
                - rho_m91 * eps_lagged
            ) * math.sqrt(1.0 - phi_m91 * phi_m91)
            zi_m91 = (phi_m91 * float(z_cond[0])) if z_cond is not None else m91_rng.standard_normal()
            r_m91 = lfilter([1.0], [1.0, -phi_m91], r_m91_in, zi=[zi_m91])[0]
            g_short = math.sqrt(c.b_offset) * eta_1h + math.sqrt(c.triage_1_minus_b) * r_m91
        else:
            g_short = (
                math.sqrt(c.b_offset) * eta_1h
                + math.sqrt(0.5) * rungs[0]
                + math.sqrt(0.5 * c.x_star) * rungs[1]
            )

        grid_g = np.linspace(-7.5, 7.5, 5001)
        chi_grid = gamma_dist.ppf(norm.cdf(-grid_g), a=0.5 * c.df_f4, scale=2.0)
        # Single-hour cavity ceiling: c.short_cavity_cap_mult (v15) or z_c^2 = 3.0 (v8 compat):
        max_mult_1h = c.short_cavity_cap_mult if c.enable_capitulation_regime else (c.xc_sigma_ratio ** 2)
        chi_grid = np.maximum(chi_grid, (c.df_f4 - 2.0) / (max_mult_1h ** 2))
        ig_var_grid = (c.df_f4 - 2.0) / chi_grid
        w_gauss = norm.pdf(grid_g)
        ig_var_grid /= np.sum(ig_var_grid * w_gauss) / np.sum(w_gauss)
        fast_ig_var_mult = np.exp(np.interp(g_short, grid_g, np.log(ig_var_grid)))

        superstat_var_mult = regime_var_mult * fast_ig_var_mult

        # ---------------------------------------------------------------------
        # 3. Parameter-Free Continuous Secular Volatility Decay (043*.tex Shell III
        #    & 223*.tex Eq. 187.7):
        #    sigma_base(t) = sigma_0 * [x* + (1 - x*) * 2^(-t / T_H)]
        # ---------------------------------------------------------------------
        epoch_float = epoch_float_all[:-1]
        sig0_eff = c.sigma0_hourly * (c.capitulation_vol_scale if c.enable_capitulation_regime else 1.0)
        if enable_secular_vol_decay:
            base_sig_arr = sig0_eff * (c.x_star + (1.0 - c.x_star) * (0.5 ** epoch_float))
        else:
            base_sig_arr = np.full(n_steps, sig0_eff, dtype=np.float64)
        base_v_arr = base_sig_arr ** 2

        # ---------------------------------------------------------------------
        # 4. State Variables for Price, Noisy Oscillator, and Microstructure Hooks
        # ---------------------------------------------------------------------
        log_prices = np.empty(n_steps + 1, dtype=np.float64)
        log_prices[0] = math.log(initial_price)

        osc_log_prices = np.empty(n_steps + 1, dtype=np.float64)
        osc_log_prices[0] = math.log(initial_price)

        delta_osc = float(st.get("delta_osc", log_prices[0] - log_eq[0])) if st is not None else (log_prices[0] - log_eq[0])
        v_osc = float(st.get("v_osc", 0.0)) if st is not None else 0.0
        v_price = float(st.get("v_price", 0.0)) if st is not None else 0.0

        returns = np.empty(n_steps, dtype=np.float64)
        sigmas = np.empty(n_steps, dtype=np.float64)
        cascade_flow = np.empty(n_steps, dtype=np.float64)
        cascade_phase_arr = np.zeros(n_steps, dtype=np.int8)

        # Dedicated deterministic sub-streams for Deleveraging Cascade & Upward Squeeze so core RNG stays invariant
        casc_rng = np.random.default_rng((seed if seed is not None else 0) + 774186)
        sqz_rng = np.random.default_rng((seed if seed is not None else 0) + 774187)
        frag_rng = np.random.default_rng((seed if seed is not None else 0) + 774188)
        e1_rng = np.random.default_rng((seed if seed is not None else 0) + 774189)
        e1_rem_h = 0
        e1_cooldown = int(st.get("e1_cooldown", 0)) if st is not None else 0
        e1_weights = None
        e1_step_i = 0
        e1_target = 0.0
        p_e1_hr = c.e1_dipole_hazard_per_yr / 8766.0
        casc_phase = 0           # 0=idle, 1=down waterfall, 2=down refill, 3=up squeeze, 4=up shelf consolidation
        casc_armed = False
        casc_cooldown = int(st.get("casc_cooldown", 0)) if st is not None else 0
        sqz_armed = False
        sqz_cooldown = int(st.get("sqz_cooldown", 0)) if st is not None else 0
        sqz_n_cur = 1
        frag_phi = math.exp(-1.0 / max(24.0, c.fragility_tau_hours))
        frag_innov_sd = math.sqrt(max(1e-12, 1.0 - frag_phi * frag_phi))
        if z_cond is not None and c.enable_capitulation_regime:
            frag_state = float(z_cond[6])
        else:
            frag_state = float(frag_rng.standard_normal()) if c.enable_capitulation_regime else 0.0
        casc_n_cur = 1           # Current Rydberg nesting depth n in {1, 2, 3, 4} (Thm. 782; n=1 = ground state)
        casc_is_climax = True
        casc_is_calm_wash = False
        seq_high_lp = float(st.get("seq_high_lp", log_prices[0])) if st is not None else log_prices[0]
        purge_rem_h = int(st.get("purge_rem_h", 0)) if st is not None else 0
        purge_floor_lp = float(st.get("purge_floor_lp", log_prices[0])) if st is not None else log_prices[0]
        purge_scale = float(st.get("purge_scale", 0.0)) if st is not None else 0.0
        sqrt_yr = math.sqrt(8766.0)
        e0_ryd = 1.0 - c.x_star  # Fundamental n=1 single-stream wipeout energy E_0 = 1 - x* = 0.732215 (Thm. 782)
        casc_rem_h = 0
        casc_weights = None
        casc_step_i = 0
        casc_target_drop = 0.0
        sqz_target_gain = 0.0
        casc_start_lp = 0.0
        casc_bounce_target = 0.0
        casc_vol_mult_cur = 1.0
        sqz_vol_mult_cur = 1.0
        p_arm_hr = c.cascade_hazard_per_yr / 8766.0
        p_sqz_hr = c.squeeze_hazard_per_yr / 8766.0
        calm_log_rng_max = math.log(1.0 + c.squeeze_calm_range_max)
        pareto_med = (2.0 ** (1.0 / c.df_f4)) - 1.0
        dq_min = deque()
        dq_max = deque()
        hist_tail_lp = None
        hist_len = 0
        if st is not None and st.get("hist_tail_lp") is not None:
            hist_tail_lp = np.asarray(st["hist_tail_lp"], dtype=np.float64)
            hist_len = len(hist_tail_lp) - 1
            for _j in range(len(hist_tail_lp)):
                _idx = _j - hist_len
                _lv = float(hist_tail_lp[_j])
                while dq_min and dq_min[-1][1] >= _lv:
                    dq_min.pop()
                dq_min.append((_idx, _lv))
                while dq_max and dq_max[-1][1] <= _lv:
                    dq_max.pop()
                dq_max.append((_idx, _lv))
        else:
            dq_min.append((0, log_prices[0]))
            dq_max.append((0, log_prices[0]))

        garch_mult = float(st.get("garch_mult", 1.0)) if st is not None else 1.0
        g_alpha = c.garch_alpha
        g_beta = c.garch_beta

        q_hook = float(st.get("q_hook", 0.0)) if st is not None else 0.0
        prev_u = float(st.get("prev_u", 0.0)) if st is not None else 0.0
        prev_u_chop = float(st.get("prev_u_chop", 0.0)) if st is not None else 0.0
        lam_tether = 1.0 / c.tether_timescale_hours

        # Immediate Post-Shock Local Cartan Chamber & Calm-Breakout Shelf Drift:
        x_shelf = float(st.get("x_shelf", log_prices[0])) if st is not None else log_prices[0]
        a_chop = float(st.get("a_chop", 0.0)) if st is not None else 0.0
        tau_diurnal = c.rung_taus_hours[1]        # 36h diurnal shell (m=95)
        phi_chop = math.exp(-1.0 / tau_diurnal)
        alpha_shelf = 1.0 / 168.0                 # 1-week relaxation of local shelf once calm
        q_run = float(st.get("q_run", 0.0)) if st is not None else 0.0
        lam_run = 1.0 / tau_diurnal               # 36h diurnal breakout shelf drift (>99% done in 1w)
        z4_shock_mult = 2.0 * c.df_f4             # 2 * (1 + sqrt(3)) ≈ 5.464 (nu on 4h scale)
        last_shock_t = int(st.get("last_shock_t", -10)) if st is not None else -10

        # Strictly causal Bayesian posterior over hidden discrete cascade state (casc_phase in {0, 1, 2})
        # when history ends inside or immediately after a fresh sharp waterfall drop.
        if (
            st is not None
            and c.enable_deleveraging_cascade
            and st.get("fresh_drop_state") is not None
        ):
            fds = st["fresh_drop_state"]
            disc_rng = np.random.default_rng((seed if seed is not None else 0) + 774201)
            u_reg = float(disc_rng.random())
            p_reb = float(fds["p_rebound"])
            p_con = float(fds["p_continue"])
            if u_reg < p_reb:
                # Regime 2: Climax bottomed -> enter F4 Phase-2 3-wave A-B-C spatial repacking rebound
                drop_ref = float(fds["drop_ref"])
                recov_done = float(fds["recov_done"])
                trough_lp = float(fds["trough_lp"])
                age_low = int(fds["age_low"])
                if c.enable_capitulation_regime:
                    attractors = (c.x_star, c.b_offset, 0.5, c.triage_1_minus_b)
                    probs_ret = (0.20, 0.35, 0.30, 0.15)
                    attr_idx = int(disc_rng.choice(4, p=probs_ret))
                    f_ret = float(np.clip(attractors[attr_idx] + disc_rng.normal(0.0, 0.05), 0.15, 0.72))
                    T_full = int(disc_rng.integers(c.cascade_climax_bounce_min, c.cascade_climax_bounce_max + 1))
                else:
                    attractors = (c.x_star, c.b_offset, 0.5, c.triage_1_minus_b)
                    probs_ret = (0.20, 0.35, 0.30, 0.15)
                    attr_idx = int(disc_rng.choice(4, p=probs_ret))
                    f_ret = float(np.clip(attractors[attr_idx] + disc_rng.normal(0.0, 0.05), 0.15, 0.72))
                    T_full = int(disc_rng.integers(48, 109))
                rem_bounce = max(0.02, f_ret * drop_ref - recov_done)
                T_bounce = max(36, T_full - age_low)
                n_a = max(14, int(round(0.28 * T_bounce)))
                n_b = max(12, int(round(0.26 * T_bounce)))
                n_c = max(14, T_bounce - n_a - n_b)
                T_bounce = n_a + n_b + n_c
                w_a = disc_rng.gamma(shape=1.3, scale=1.0, size=n_a); w_a = 0.68 * w_a / np.sum(w_a)
                w_b_leg = disc_rng.gamma(shape=1.3, scale=1.0, size=n_b); w_b_leg = -0.32 * w_b_leg / np.sum(w_b_leg)
                w_c = disc_rng.gamma(shape=1.3, scale=1.0, size=n_c); w_c = 0.64 * w_c / np.sum(w_c)
                casc_weights = np.concatenate((w_a, w_b_leg, w_c))
                casc_bounce_target = rem_bounce
                casc_step_i = 0
                casc_rem_h = T_bounce
                casc_phase = 2
                casc_n_cur = 1
                casc_vol_mult_cur = 1.0  # Kalman state already captures elevated post-crash vol
                x_shelf = log_prices[0]
                a_chop = min(a_chop, 0.35)
                prev_u_chop = 0.0
                if c.enable_capitulation_regime:
                    purge_rem_h = max(0, int(c.cascade_purge_hours) - age_low)
                    purge_floor_lp = trough_lp
                    purge_scale = drop_ref
            elif u_reg < p_reb + p_con:
                # Regime 1: Waterfall not finished -> arm Rydberg follow-through leg down
                casc_phase = 0
                casc_armed = True
                casc_cooldown = 0
                purge_rem_h = 0
                a_chop = 0.0
                x_shelf = log_prices[0]
            else:
                # Regime 3: High-vol post-shock drift without deterministic bounce or fresh leg
                casc_phase = 0
                casc_armed = False
                casc_cooldown = 0
                purge_rem_h = 0
                a_chop = min(a_chop, 0.40)
                x_shelf = log_prices[0]

        for t in range(n_steps):
            ep = int(epoch_idx[t])
            base_v = base_v_arr[t]

            # 4-Phase Eversion Cycle Energy Modulation (043*.tex Thm. 26, 054*.tex Thm. 774(i), 262*.tex Thm. 498):
            # - Phase E^1..E^2: true Lorentzian mania resonance at phi = b = 0.3661 with HWHM Delta_rho_1/2
            # - Phase E^0: true Lorentzian halving-boundary resonance with HWHM A_23 = 1/13
            # - Phase E^3..E^4 (phi in [1-b, 1.0]): Archive consolidation shelf relaxing by -b(1-b)*sin^2
            # - In Epoch k >= 2 (post-ETF front-run, Theorem 778), only the 3/17 Knight-gap share remains.
            ph = phase_in_epoch[t]
            ep_diseq = c.knight_gap_frac if (c.enable_etf_frontrun and ep >= 2) else 1.0
            u_mania = (ph - c.b_offset) / c.delta_rho_half
            mania_boost = ep_diseq * c.b_offset / (1.0 + u_mania * u_mania)
            u_halv = ph / c.cartan_skew_a23
            halving_pulse = ep_diseq * c.rayleigh_hook_ratio / (1.0 + u_halv * u_halv)
            if ph > c.triage_1_minus_b:
                u_quiet = (ph - c.triage_1_minus_b) / c.b_offset
                quiet_dip = c.b_offset * c.triage_1_minus_b * (math.sin(math.pi * u_quiet) ** 2)
            else:
                quiet_dip = 0.0
            phase_mult = ((1.0 - c.cartan_skew_a23) + mania_boost + halving_pulse - quiet_dip) ** 2

            # Slow 6-month (m=102) zero-mean leverage-fragility OU state F_t
            if c.enable_capitulation_regime:
                frag_state = frag_phi * frag_state + frag_innov_sd * float(frag_rng.standard_normal())
                frag_clamped = max(-2.2, min(2.2, frag_state))
                frag_var_mult = math.exp(2.0 * c.fragility_vol_scale * frag_clamped - 2.0 * (c.fragility_vol_scale ** 2))
                frag_haz_mult = math.exp(c.fragility_hazard_scale * frag_clamped - 0.5 * (c.fragility_hazard_scale ** 2))
                # Convex Onsager/VPIN fragility-to-depth coupling (Theorem 766(ii))
                frag_sev_mult = max(0.24, min(3.60, math.exp((c.fragility_sev_scale if frag_clamped > 0.0 else 0.72) * frag_clamped)))
            else:
                frag_var_mult = 1.0
                frag_haz_mult = 1.0
                frag_sev_mult = 1.0

            # Check trailing 30-day (720h) calm-compression regime in O(1) via monotonic deques.
            # True local regime annualized volatility includes BOTH 4-phase eversion envelope AND slow fragility weather!
            sig_base_t = base_sig_arr[t]
            sig_ph_t = sig_base_t * math.sqrt(phase_mult)
            sig_loc_t = sig_ph_t * math.sqrt(frag_var_mult)
            ann_vol_t = (sig_loc_t if c.enable_capitulation_regime else sig_base_t) * sqrt_yr
            ann_vol_calm = sig_ph_t * sqrt_yr
            t_eff = t + hist_len
            if c.enable_squeeze_cascade or c.enable_deleveraging_cascade:
                win_lo = t - 720
                while dq_min and dq_min[0][0] < win_lo:
                    dq_min.popleft()
                while dq_max and dq_max[0][0] < win_lo:
                    dq_max.popleft()
                calm_thr_t = math.log(1.0 + c.squeeze_calm_range_vol * ann_vol_calm) if c.enable_capitulation_regime else calm_log_rng_max
                is_calm_30d = (t_eff >= 168) and ((dq_max[0][1] - dq_min[0][1]) <= calm_thr_t)
            else:
                is_calm_30d = False

            dd30_now = (dq_max[0][1] - log_prices[t]) if (dq_max and t_eff >= 24) else 0.0
            dd30_in_vol = dd30_now / max(0.15, ann_vol_t)
            if purge_rem_h > 0:
                purge_rem_h -= 1

            # Arm leverage-fragility catalysts via rare Poisson clocks when idle & off cooldown
            if casc_phase == 0:
                if c.enable_deleveraging_cascade:
                    if casc_cooldown > 0:
                        casc_cooldown -= 1
                    elif not casc_armed:
                        if c.enable_capitulation_regime:
                            if casc_n_cur > 1:
                                # Next Delta_l=-1 Rydberg step (3->2 or 2->1) arms once intermediate consolidation completes
                                if (seq_high_lp - log_prices[t]) >= 0.10 * ann_vol_t:
                                    casc_armed = True
                                else:
                                    casc_n_cur = 1
                            else:
                                if c.cascade_phase_modulation:
                                    # General, epoch-blind Proposition 765(i) Wyckoff 3-phase tilt + uniform fragility hazard:
                                    # Markdown [b, 1-b) has higher crash propensity; Markup [0, b) & Accumulation [1-b, 1) stay
                                    # milder at median fragility while remaining fully open to fragile-state multi-leg crashes.
                                    frag_t_mod = max(0.72, min(1.28, math.exp(-0.20 * frag_clamped)))
                                    if c.b_offset <= ph < c.triage_1_minus_b:
                                        ph_mult_c = 2.30
                                        t1_eff = c.cascade_dd_trigger_1_vol * 0.86 * frag_t_mod
                                        t2_eff = c.cascade_dd_trigger_2_vol * 0.88 * frag_t_mod
                                    elif ph < c.b_offset:
                                        ph_mult_c = 0.44
                                        t1_eff = c.cascade_dd_trigger_1_vol * 0.94 * frag_t_mod
                                        t2_eff = c.cascade_dd_trigger_2_vol * 1.08 * frag_t_mod
                                    else:
                                        ph_mult_c = 0.38
                                        t1_eff = c.cascade_dd_trigger_1_vol * 0.96 * frag_t_mod
                                        t2_eff = c.cascade_dd_trigger_2_vol * 1.10 * frag_t_mod
                                else:
                                    ph_mult_c = 1.0
                                    t1_eff = c.cascade_dd_trigger_1_vol
                                    t2_eff = c.cascade_dd_trigger_2_vol
                                if dd30_in_vol >= t2_eff:
                                    dd_mult_c = c.cascade_dd_boost_2
                                elif dd30_in_vol >= t1_eff:
                                    dd_mult_c = c.cascade_dd_boost_1
                                elif is_calm_30d:
                                    dd_mult_c = c.cascade_unstressed_mult * 0.25
                                else:
                                    dd_mult_c = c.cascade_unstressed_mult
                                p_arm_now = p_arm_hr * ph_mult_c * dd_mult_c * frag_haz_mult
                                if purge_rem_h > 0:
                                    p_arm_now = 0.0
                                if casc_rng.random() < p_arm_now:
                                    casc_armed = True
                        elif c.cascade_phase_modulation:
                            # Legacy v8 Wyckoff cycle-phase dependence
                            if ph < c.b_offset:
                                ph_mult_c = 1.00
                            elif ph < c.triage_1_minus_b:
                                ph_mult_c = 1.60
                            else:
                                ph_mult_c = 0.35
                            lp_720 = log_prices[t - 720] if t >= 720 else (float(hist_tail_lp[hist_len + t - 720]) if (hist_tail_lp is not None and t_eff >= 720) else log_prices[t])
                            if (t_eff >= 720) and ((log_prices[t] - lp_720) < -0.105):
                                loc_mult_c = c.cascade_drawdown_loc_mult
                            elif is_calm_30d:
                                loc_mult_c = 0.50
                            else:
                                loc_mult_c = 1.00
                            p_arm_now = p_arm_hr * ph_mult_c * loc_mult_c
                            if casc_rng.random() < p_arm_now:
                                casc_armed = True
                        else:
                            p_arm_now = p_arm_hr
                            if casc_rng.random() < p_arm_now:
                                casc_armed = True
                if c.enable_squeeze_cascade:
                    if sqz_cooldown > 0:
                        sqz_cooldown -= 1
                    elif not sqz_armed:
                        if use_markup_mom:
                            _dx_sq = float(step_increments[min(ep, len(step_increments) - 1)])
                            _headroom_sq = (log_prices[t] - log_eq[t]) < 0.45 * _dx_sq
                            if sqz_n_cur > 1:
                                if (ph < c.b_offset) and _headroom_sq:
                                    sqz_armed = True
                                else:
                                    sqz_n_cur = 1
                            else:
                                if c.cascade_phase_modulation:
                                    if ph < c.b_offset:
                                        ph_mult_sqz = 1.05
                                    elif ph < c.triage_1_minus_b:
                                        ph_mult_sqz = 1.35 if is_calm_30d else 0.05
                                    else:
                                        ph_mult_sqz = 1.75
                                else:
                                    ph_mult_sqz = 1.0
                                calm_boost_eff = c.squeeze_calm_boost * c.squeeze_calm_boost_mult
                                r30_up = (log_prices[t] - dq_min[0][1]) if (dq_min and t_eff >= 168) else 0.0
                                in_markup_win = (c.markup_phase_min <= ph < c.markup_phase_max) and _headroom_sq
                                if is_calm_30d:
                                    loc_sqz_mult = calm_boost_eff
                                elif in_markup_win:
                                    mom_boost = c.markup_momentum_boost if (r30_up >= 0.25 * ann_vol_t) else 1.0
                                    loc_sqz_mult = c.markup_hazard_mult * mom_boost
                                else:
                                    loc_sqz_mult = 1.0
                                p_sqz_now = p_sqz_hr * ph_mult_sqz * loc_sqz_mult
                                if sqz_rng.random() < p_sqz_now:
                                    sqz_armed = True
                        else:
                            if c.enable_capitulation_regime and c.cascade_phase_modulation:
                                # Conjugate Wyckoff phase (Theorem 783(iv)): 21-cm hyperfine quiet-base E1 breakouts
                                # peak in Late Bear / Accumulation [1-b, 1), suppressed in active Markdown unless calm-coiled
                                if ph < c.b_offset:
                                    ph_mult_sqz = 1.05
                                elif ph < c.triage_1_minus_b:
                                    ph_mult_sqz = 1.35 if is_calm_30d else 0.05
                                else:
                                    ph_mult_sqz = 1.75
                            else:
                                ph_mult_sqz = 1.0
                            calm_boost_eff = (c.squeeze_calm_boost * c.squeeze_calm_boost_mult) if c.enable_capitulation_regime else c.squeeze_calm_boost
                            p_sqz_now = p_sqz_hr * ph_mult_sqz * (calm_boost_eff if is_calm_30d else 1.0)
                            if sqz_rng.random() < p_sqz_now:
                                sqz_armed = True
                # Para-Market Singlet (S=0, Delta_S=0) clean E1 dipole 3-5h repricing impulses (Theorem 783(ii)):
                if c.enable_capitulation_regime and c.enable_e1_dipole_impulses:
                    if e1_cooldown > 0:
                        e1_cooldown -= 1
                    elif e1_rem_h == 0 and (not is_calm_30d) and (purge_rem_h == 0):
                        if e1_rng.random() < p_e1_hr:
                            T_e1 = int(e1_rng.integers(3, 6))
                            p_up_e1 = 0.50 if (ph >= c.triage_1_minus_b) else (0.43 if (ph >= c.b_offset) else 0.48)
                            sgn_e1 = 1.0 if (e1_rng.random() < p_up_e1) else -1.0
                            e1_raw = float(e1_rng.gamma(shape=c.e1_dipole_gamma_shape, scale=c.e1_dipole_amp_scale / max(1.0, c.e1_dipole_gamma_shape)))
                            e1_amp = min(c.e1_dipole_amp_max, max(c.e1_dipole_amp_min, e1_raw)) * (
                                (ann_vol_calm / 0.47) ** c.e1_dipole_vol_exponent
                            )
                            e1_target = sgn_e1 * e1_amp
                            w_e1 = e1_rng.gamma(shape=1.6, scale=1.0, size=T_e1)
                            e1_weights = w_e1 / np.sum(w_e1)
                            e1_step_i = 0
                            e1_rem_h = T_e1
                            e1_cooldown = c.e1_dipole_cooldown_hours

            # Active cascade / squeeze volatility modulation — caps scale with current base_sig_t in v10
            s2_unboosted = base_v * phase_mult * frag_var_mult * superstat_var_mult[t] * garch_mult
            sig_unboosted = math.sqrt(max(s2_unboosted, 1e-10))
            casc_cap_t = (c.cascade_sigma_cap_mult * sig_ph_t) if c.enable_capitulation_regime else c.cascade_sigma_cap
            sqz_cap_t = (c.squeeze_sigma_cap_mult * sig_ph_t) if c.enable_capitulation_regime else c.squeeze_sigma_cap
            sqz_floor_t = (0.85 * sig_ph_t) if c.enable_capitulation_regime else c.squeeze_sigma_floor
            if casc_phase == 1:
                sig = min(sig_unboosted * casc_vol_mult_cur, max(sig_unboosted, casc_cap_t))
            elif casc_phase == 2:
                frac_b = casc_rem_h / max(1, len(casc_weights))
                cur_b = 1.0 + ((c.cascade_rebound_vol_decay if c.enable_capitulation_regime else 0.65) * (casc_vol_mult_cur - 1.0)) * frac_b
                sig = min(sig_unboosted * cur_b, max(sig_unboosted, casc_cap_t))
            elif casc_phase == 3:
                sig_sqz = max(sig_unboosted * sqz_vol_mult_cur, sqz_floor_t)
                sig = min(sig_sqz, max(sig_unboosted, sqz_cap_t))
            elif casc_phase == 4:
                frac_b = casc_rem_h / max(1, len(casc_weights))
                cur_b = 1.0 + (0.45 * (sqz_vol_mult_cur - 1.0)) * frac_b
                sig = min(sig_unboosted * cur_b, max(sig_unboosted, sqz_cap_t))
            else:
                sig = sig_unboosted
            sigmas[t] = sig
            cascade_phase_arr[t] = casc_phase

            u_raw = sig * eps[t]

            # Forced-liquidation (1/2) & short-squeeze breakout (3/4) drift impulse
            casc_drift = 0.0
            if casc_phase == 1:
                casc_drift = -casc_target_drop * casc_weights[casc_step_i]
                casc_step_i += 1
                casc_rem_h -= 1
            elif casc_phase == 2:
                casc_drift = casc_bounce_target * casc_weights[casc_step_i]
                casc_step_i += 1
                casc_rem_h -= 1
            elif casc_phase == 3:
                casc_drift = sqz_target_gain * casc_weights[casc_step_i]
                casc_step_i += 1
                casc_rem_h -= 1
            elif casc_phase == 4:
                casc_drift = casc_bounce_target * casc_weights[casc_step_i]
                casc_step_i += 1
                casc_rem_h -= 1
            elif c.enable_capitulation_regime and c.enable_e1_dipole_impulses and e1_rem_h > 0:
                casc_drift = e1_target * e1_weights[e1_step_i]
                e1_step_i += 1
                e1_rem_h -= 1
                if e1_rem_h == 0 and c.enable_post_shock_chop:
                    x_shelf = log_prices[t] + casc_drift
                    a_chop = 1.0
                    prev_u_chop = 0.0
                    q_run = 0.0

            # -----------------------------------------------------------------
            # Microstructure Execution & Post-Shock Local Cartan Chamber
            # -----------------------------------------------------------------
            xc_t = c.xc_sigma_ratio * sig  # F4 elastic-yield threshold x_c = sqrt(3)*sigma
            sig_macro = math.sqrt(max(base_v * phase_mult * frag_var_mult * regime_var_mult[t], 1e-10))
            if c.enable_fast_cascade:
                hook_now = c.hook_decay_rate * q_hook
                q_hook -= hook_now

                if c.enable_post_shock_chop and casc_phase == 0:
                    run_now = lam_run * q_run
                    q_run -= run_now
                    x_shelf += run_now
                else:
                    run_now = 0.0

                # Post-shock local Cartan chamber ringing around moving shelf x_shelf
                # Suspended during active down-waves & Phase 3 squeeze, but re-armed during
                # Proposition 765(ii) Wave 2 / Wave 4 D1 throwback breathers (casc_drift > 0).
                in_mid_whipsaw = (casc_phase == 1) and (casc_drift > 0.0)
                if in_mid_whipsaw:
                    if a_chop < 0.5:
                        x_shelf = log_prices[t]
                        a_chop = 1.0
                        prev_u_chop = 0.0
                    x_shelf += casc_drift
                if c.enable_post_shock_chop and a_chop > 0.0 and ((casc_phase not in (1, 3)) or in_mid_whipsaw):
                    chop_gate = a_chop * a_chop
                    chop_r = c.post_shock_chop_rate if c.enable_capitulation_regime else c.rayleigh_hook_ratio
                    chop_dip_c = (c.post_shock_dipole_mult * c.cartan_skew_a23) if c.enable_capitulation_regime else c.cartan_skew_a23
                    chop_pull = -chop_r * chop_gate * (log_prices[t] - x_shelf)
                    chop_dipole = -(chop_dip_c * chop_gate) * prev_u_chop
                else:
                    chop_gate = 0.0
                    chop_pull = 0.0
                    chop_dipole = 0.0

                # Young's double-slit bid-ask dipole bounce inside elastic passband (Prop. 767(i)):
                # amplitude = -Delta_sweep / 2 ≈ -0.00793
                dipole_recoil = -0.5 * c.delta_sweep * prev_u + chop_dipole
                prev_u = u_raw
                prev_u_chop = u_raw

                # Unified 1h / 4h shock detection
                trig_1h = (
                    c.enable_post_shock_chop
                    and (abs(u_raw) > c.x2_leverage * sig_macro)
                    and (abs(eps[t]) > c.xc_sigma_ratio)
                )
                trig_4h = False
                if c.enable_post_shock_chop and (not trig_1h) and (t_eff >= 3) and (t - last_shock_t >= 4):
                    lp_m3 = log_prices[t - 3] if t >= 3 else float(hist_tail_lp[hist_len + t - 3])
                    r4_est = (log_prices[t] - lp_m3) + u_raw
                    if abs(r4_est) > z4_shock_mult * sig_macro:
                        trig_4h = True

                is_calm_breakout = (
                    c.enable_post_shock_chop
                    and (a_chop < c.rayleigh_hook_ratio)
                    and (trig_1h or trig_4h)
                    and (casc_phase == 0)
                    and (e1_rem_h == 0)
                    and ((not c.enable_capitulation_regime) or (e1_cooldown < max(0, c.e1_dipole_cooldown_hours - 8)))
                )

                # When shock breaches elastic wall |u_raw| > sqrt(3)*sigma (outside calm breakout/waterfall/squeeze),
                # queue a D1 throwback hook of ratio R_Rayleigh = 0.1689 (Theorem 779(i), Eq. 187.4)
                if abs(u_raw) > xc_t and (not is_calm_breakout) and (casc_phase not in (1, 3)):
                    excess_u = u_raw - math.copysign(xc_t, u_raw)
                    q_hook -= c.rayleigh_hook_ratio * (c.x_star * u_raw + 0.5 * excess_u)

                stoch_step = u_raw + hook_now + dipole_recoil + chop_pull + run_now + casc_drift
                cascade_flow[t] = hook_now + dipole_recoil + chop_pull + run_now + casc_drift
            else:
                chop_gate = 0.0
                trig_4h = False
                is_calm_breakout = False
                stoch_step = u_raw + casc_drift
                cascade_flow[t] = casc_drift

            # -----------------------------------------------------------------
            # Update Reactive Asymmetric Volatility Multiplier (Cartan 1/13 Skew)
            # -----------------------------------------------------------------
            # Neutralize downside Cartan skew during n=1 post-climax quiet floor (Q -> 0, Prop. 765(i))
            skew_weight = (
                1.0
                if (c.enable_capitulation_regime and purge_rem_h > 0)
                else (1.0 + 2.0 * c.cartan_skew_a23 if u_raw < 0.0 else 1.0 - 2.0 * c.cartan_skew_a23)
            )
            norm_sq = min((u_raw / sig) ** 2, c.x2_leverage ** 2)
            garch_mult = (1.0 - g_alpha - g_beta) + g_alpha * norm_sq * skew_weight + g_beta * garch_mult

            # -----------------------------------------------------------------
            # Update Underdamped Noisy F4 Oscillator Around S2F Step-Equilibrium
            # -----------------------------------------------------------------
            # Dynamic damping factor = (1 - x*) * zeta_f4 ≈ 0.7322 * zeta_f4;
            # Skeleton coupling = (1 - b) * omega_fast^2 ≈ 0.6339 * omega_fast^2;
            # Nonlinear Cartan corridor stiffness = 1 + b * kappa * gap^2.
            dyn_complement = 1.0 - c.x_star  # 0.732215

            if use_ep_inv_osc:
                dx_k = float(step_increments[min(ep, len(step_increments) - 1)])
                u_osc_n = delta_osc / max(0.30, dx_k)
                omega_eff_clean_sq = omega_fast_sq / (1.0 + kappa_osc * (u_osc_n ** 2))
                gamma_eff_clean = dyn_complement * zeta_f4 * math.sqrt(omega_eff_clean_sq)
                accel_clean = -omega_eff_clean_sq * delta_osc - 2.0 * gamma_eff_clean * v_osc
                v_osc = v_osc + accel_clean + 0.5 * c.delta_rho_half * math.sqrt(omega_eff_clean_sq) * u_raw
                delta_osc = delta_osc + v_osc

                actual_delta = log_prices[t] - log_eq[t]
                gap_from_osc = actual_delta - delta_osc
                u_prc_n = actual_delta / max(0.30, dx_k)
                omega_eff_price_sq = omega_fast_sq / (1.0 + kappa_osc * (u_prc_n ** 2))
                gamma_eff_price = dyn_complement * zeta_f4 * math.sqrt(omega_eff_price_sq)
                corridor_stiffness = 1.0 + (c.oscillator_stiffness_scale * c.b_offset * c.kappa_f4) * (gap_from_osc ** 2)
                accel_price = (
                    -omega_eff_price_sq * actual_delta
                    - 2.0 * gamma_eff_price * v_price
                    - (c.oscillator_skel_coupling_scale * c.triage_1_minus_b) * omega_fast_sq * gap_from_osc
                )
            else:
                omega_eff_clean_sq = omega_fast_sq / (1.0 + kappa_osc * (delta_osc ** 2))
                gamma_eff_clean = dyn_complement * zeta_f4 * math.sqrt(omega_eff_clean_sq)
                accel_clean = -omega_eff_clean_sq * delta_osc - 2.0 * gamma_eff_clean * v_osc
                v_osc = v_osc + accel_clean + 0.5 * c.delta_rho_half * math.sqrt(omega_eff_clean_sq) * u_raw
                delta_osc = delta_osc + v_osc

                actual_delta = log_prices[t] - log_eq[t]
                gap_from_osc = actual_delta - delta_osc
                omega_eff_price_sq = omega_fast_sq / (1.0 + kappa_osc * (actual_delta ** 2))
                gamma_eff_price = dyn_complement * zeta_f4 * math.sqrt(omega_eff_price_sq)
                corridor_stiffness = 1.0 + c.b_offset * c.kappa_f4 * (gap_from_osc ** 2)
                accel_price = (
                    -omega_eff_price_sq * actual_delta
                    - 2.0 * gamma_eff_price * v_price
                    - c.triage_1_minus_b * omega_fast_sq * gap_from_osc
                )
            v_price = v_price + accel_price

            # Equilibrium step shift at halving boundary vs pre-halving Spot ETF inflow ramp
            eq_jump = log_eq[t + 1] - log_eq[t]
            is_halving_block = (int(epoch_idx[t + 1]) > int(epoch_idx[t]))
            if is_halving_block:
                delta_osc -= eq_jump
                etf_inflow_drift = 0.0
            else:
                etf_inflow_drift = eq_jump

            osc_log_prices[t + 1] = log_eq[t + 1] + delta_osc

            # Corridor tether drift scaled by (1 + A_23) = 14/13 ≈ 1.0769
            tether_scale_eff = c.oscillator_tether_scale if use_ep_inv_osc else 1.0
            tether_drift = -tether_scale_eff * (1.0 + c.cartan_skew_a23) * lam_tether * corridor_stiffness * gap_from_osc
            if use_ep_inv_osc:
                if ph < c.b_offset and gap_from_osc > 0.0:
                    tether_drift *= c.oscillator_markup_up_tether_scale
                if casc_phase == 3 and tether_drift < 0.0:
                    tether_drift = 0.0
            v_price_eff = v_price
            if c.enable_capitulation_regime:
                if casc_phase == 1:
                    # Theorem 766(ii): Onsager conductance collapses during active liquidation waterfall
                    tether_drift = 0.0
                    if v_price_eff > 0.0:
                        v_price_eff = 0.0
                elif casc_phase == 2 and tether_drift > 0.0:
                    # Avoid double-counting explicit 3-wave A-B-C Phase 2 spatial repacking
                    tether_drift = 0.0
                elif casc_n_cur > 1 and tether_drift > 0.0:
                    tether_drift *= 0.25

            # Post-climax n=1 (Q->0) Level-3 Archive spot-accumulation floor (Prop. 765(i)):
            # Active both during Phase 2 bounce (defends capitulation low against Wave-B undercut) and 30d purge
            purge_bid = 0.0
            if c.enable_capitulation_regime and purge_rem_h > 0 and casc_phase in (0, 2):
                if c.cascade_purge_bid_strength > 0.0:
                    support_lvl = purge_floor_lp + (0.30 if casc_phase == 0 else 0.10) * purge_scale
                    if log_prices[t] < support_lvl:
                        fade = purge_rem_h / max(1.0, float(c.cascade_purge_hours))
                        purge_bid = c.cascade_purge_bid_strength * (0.45 + 0.55 * fade) * (support_lvl - log_prices[t])
                if casc_phase == 0 and v_price_eff < 0.0:
                    v_price_eff = 0.08 * v_price_eff

            step_return = v_price_eff + etf_inflow_drift + tether_drift + stoch_step + purge_bid
            returns[t] = step_return
            lp_next = log_prices[t] + step_return
            log_prices[t + 1] = lp_next

            if c.enable_squeeze_cascade or c.enable_deleveraging_cascade:
                while dq_min and dq_min[-1][1] >= lp_next:
                    dq_min.pop()
                dq_min.append((t + 1, lp_next))
                while dq_max and dq_max[-1][1] <= lp_next:
                    dq_max.pop()
                dq_max.append((t + 1, lp_next))

            # Advance Bidirectional Deleveraging Cascade (1/2) & Short-Squeeze Breakout (3/4) state machine
            if c.enable_deleveraging_cascade or c.enable_squeeze_cascade:
                if casc_phase == 0:
                    trig_mult = 0.95 if (c.enable_capitulation_regime and (dd30_in_vol >= c.cascade_dd_trigger_1_vol or casc_n_cur > 1)) else c.xc_sigma_ratio
                    if c.enable_deleveraging_cascade and casc_armed and (u_raw < -trig_mult * sig_macro) and (step_return < 0.0):
                        casc_armed = False
                        casc_phase = 1
                        casc_start_lp = log_prices[t]
                        if c.enable_capitulation_regime:
                            if casc_n_cur <= 1:
                                seq_high_lp = dq_max[0][1] if dq_max else log_prices[t]
                                # Sample entry Rydberg level n_start in {2, 3, 4} (Thm. 781(vi) l=4 5D=0D wall -> max 3 legs)
                                # Calm/Markup/Accumulation favors n_start=2 (crisp 1-leg flush); Markdown/high-frag stacks n=3,4
                                in_mkdn = c.cascade_phase_modulation and (c.b_offset <= ph < c.triage_1_minus_b)
                                if (dd30_in_vol >= 0.68) or (frag_state < (-0.25 if in_mkdn else c.cascade_exog_frag_threshold)):
                                    casc_n_cur = 2
                                else:
                                    f_pos = max(0.0, frag_state + (0.40 if in_mkdn else 0.0))
                                    ph_ml = 1.25 if in_mkdn else 0.80
                                    p4 = min(0.55, c.cascade_multileg_p3 * ph_ml * (0.75 + 0.35 * f_pos))
                                    p3 = min(0.42, c.cascade_multileg_p2 * ph_ml * (0.90 + 0.15 * f_pos))
                                    p2 = max(0.15, 1.0 - p3 - p4)
                                    u_n = casc_rng.random() * (p2 + p3 + p4)
                                    casc_n_cur = 2 if u_n < p2 else (3 if u_n < p2 + p3 else 4)
                            n_u = casc_n_cur
                            n_l = n_u - 1
                            casc_is_climax = (n_l == 1)
                            # Exact Theorem 782(i) Rydberg transition amplitude in variance units: sqrt(E_0 * (1/n_l^2 - 1/n_u^2)) * ann_vol
                            ryd_amp = math.sqrt(e0_ryd * ((1.0 / (n_l * n_l)) - (1.0 / (n_u * n_u))))
                            u_p = casc_rng.random()
                            pareto_draw = ((1.0 - u_p) ** (-1.0 / c.df_f4)) - 1.0
                            if casc_is_climax:
                                # Lyman-alpha (2p -> 1s) 5-wave (3+2, Prop. 765(ii)) waterfall over 24-44h (<72h), scaled with ann_vol
                                T_drop = int(casc_rng.integers(c.cascade_climax_hours_min, c.cascade_climax_hours_max + 1))
                                in_mkdn_s = c.cascade_phase_modulation and (c.b_offset <= ph < c.triage_1_minus_b)
                                is_exog_tail = (frag_state >= c.cascade_exog_frag_threshold)
                                casc_is_calm_wash = (not in_mkdn_s) and (not is_exog_tail)
                                if casc_is_calm_wash:
                                    # General single-shell (2p->1s) washout outside Markdown at normal fragility:
                                    # mild Wyckoff tilt & smooth fragility scaling, NO per-era hard drawdown ceilings
                                    ph_sev_c = 0.60
                                    cap_leg = min(c.cascade_calm_wash_cap_vol * ann_vol_t, c.cascade_single_leg_log_cap)
                                    T_drop = int(casc_rng.integers(24, 38))
                                else:
                                    ph_sev_c = 1.00
                                    cap_leg = min(c.cascade_drift_cap_vol * ann_vol_t, c.cascade_single_leg_log_cap)
                                dd_sev = 1.0 + c.cascade_dd_sev_slope_vol * min(dd30_in_vol, 0.95)
                                d_tot = (
                                    c.cascade_rydberg_scale * ryd_amp
                                    + c.cascade_rydberg_pareto * ryd_amp * (pareto_draw / pareto_med)
                                ) * ann_vol_t * frag_sev_mult * dd_sev * ph_sev_c
                                floor_leg = (0.10 if casc_is_calm_wash else 0.14) * ann_vol_t
                                casc_target_drop = min(max(floor_leg, d_tot), cap_leg)
                                n1 = max(5, int(round(0.24 * T_drop)))
                                n2 = max(3, int(round(0.13 * T_drop)))
                                n3 = max(6, int(round(0.25 * T_drop)))
                                n4 = max(3, int(round(0.13 * T_drop)))
                                n5 = max(5, T_drop - n1 - n2 - n3 - n4)
                                T_drop = n1 + n2 + n3 + n4 + n5
                                r_tb = 0.5 * (c.rayleigh_hook_ratio + c.x_star)  # Mean D1 throwback (R_Rayleigh + x*)/2 = 0.2183
                                g_imp = 1.0 + 2.0 * r_tb
                                w1 = casc_rng.gamma(shape=2.7, scale=1.0, size=n1); w1 = (0.33 * g_imp) * w1 / np.sum(w1)
                                w2 = casc_rng.gamma(shape=1.9, scale=1.0, size=n2); w2 = -r_tb * w2 / np.sum(w2)
                                w3 = casc_rng.gamma(shape=2.7, scale=1.0, size=n3); w3 = (0.34 * g_imp) * w3 / np.sum(w3)
                                w4 = casc_rng.gamma(shape=1.9, scale=1.0, size=n4); w4 = -r_tb * w4 / np.sum(w4)
                                w5 = casc_rng.gamma(shape=2.7, scale=1.0, size=n5); w5 = (0.33 * g_imp) * w5 / np.sum(w5)
                                casc_weights = np.concatenate((w1, w2, w3, w4, w5))
                            else:
                                # True Theorem 782(i) Balmer (3->2) / Paschen (4->3) prelim leg scaled by fragility
                                casc_is_calm_wash = False
                                T_drop = int(casc_rng.integers(24, 37))
                                d_tot = (
                                    c.cascade_rydberg_scale * max(ryd_amp, 0.30) * 1.38
                                    + 0.032 * min(pareto_draw / pareto_med, 1.5)
                                ) * ann_vol_t * (0.55 + 0.45 * frag_sev_mult)
                                casc_target_drop = min(max(0.15 * ann_vol_t, d_tot), min(0.34 * ann_vol_t, 0.30))
                                n1 = max(5, int(round(0.24 * T_drop)))
                                n2 = max(3, int(round(0.13 * T_drop)))
                                n3 = max(6, int(round(0.25 * T_drop)))
                                n4 = max(3, int(round(0.13 * T_drop)))
                                n5 = max(5, T_drop - n1 - n2 - n3 - n4)
                                T_drop = n1 + n2 + n3 + n4 + n5
                                r_tb = 0.5 * (c.rayleigh_hook_ratio + c.x_star)
                                g_imp = 1.0 + 2.0 * r_tb
                                w1 = casc_rng.gamma(shape=2.7, scale=1.0, size=n1); w1 = (0.33 * g_imp) * w1 / np.sum(w1)
                                w2 = casc_rng.gamma(shape=1.9, scale=1.0, size=n2); w2 = -r_tb * w2 / np.sum(w2)
                                w3 = casc_rng.gamma(shape=2.7, scale=1.0, size=n3); w3 = (0.34 * g_imp) * w3 / np.sum(w3)
                                w4 = casc_rng.gamma(shape=1.9, scale=1.0, size=n4); w4 = -r_tb * w4 / np.sum(w4)
                                w5 = casc_rng.gamma(shape=2.7, scale=1.0, size=n5); w5 = (0.33 * g_imp) * w5 / np.sum(w5)
                                casc_weights = np.concatenate((w1, w2, w3, w4, w5))
                            vb_ref = max(0.08, 0.24 * ann_vol_t)
                            vb_scale = (0.78 * c.cascade_vol_boost) if casc_is_climax else (0.64 * c.cascade_vol_boost)
                            casc_vol_mult_cur = min(
                                vb_scale * math.sqrt(casc_target_drop / vb_ref),
                                c.cascade_vol_boost_cap,
                            )
                        else:
                            casc_is_climax = True
                            T_drop = int(casc_rng.integers(c.cascade_hours_min, c.cascade_hours_max + 1))
                            u_p = casc_rng.random()
                            pareto_draw = ((1.0 - u_p) ** (-1.0 / c.df_f4)) - 1.0
                            d_tot = c.cascade_drift_med * 0.65 + c.cascade_drift_scale * (pareto_draw / pareto_med)
                            casc_target_drop = min(d_tot, c.cascade_drift_cap)
                            w_raw = casc_rng.gamma(shape=c.cascade_gamma_shape, scale=1.0, size=T_drop)
                            if c.cascade_front_loaded:
                                w_raw = w_raw * np.exp(-np.arange(T_drop, dtype=np.float64) / (1.1 * T_drop))
                            casc_weights = w_raw / np.sum(w_raw)
                            casc_vol_mult_cur = min(
                                c.cascade_vol_boost * math.sqrt(casc_target_drop / c.cascade_drift_med),
                                c.cascade_vol_boost_cap,
                            )
                        casc_step_i = 0
                        casc_rem_h = T_drop
                        q_hook = 0.0
                        q_run = 0.0
                        a_chop = 0.0
                        x_shelf = lp_next
                    elif c.enable_squeeze_cascade and sqz_armed and (
                        u_raw > ((0.95 if (sqz_n_cur > 1 or (c.markup_phase_min <= ph < c.markup_phase_max)) else 1.35) if use_markup_mom else 1.35) * sig_macro
                    ) and (step_return > 0.0):
                        sqz_armed = False
                        casc_phase = 3
                        casc_start_lp = log_prices[t]
                        _is_markup_stack = False
                        if use_markup_mom:
                            _dx_tr = float(step_increments[min(ep, len(step_increments) - 1)])
                            _is_markup_stack = (sqz_n_cur > 1) or (
                                (c.markup_phase_min <= ph < c.markup_phase_max)
                                and ((log_prices[t] - log_eq[t]) < 0.40 * _dx_tr)
                                and (not is_calm_30d)
                            )
                            if sqz_n_cur <= 1 and _is_markup_stack:
                                _u_ms = float(sqz_rng.random())
                                if _u_ms < c.markup_multileg_p3:
                                    sqz_n_cur = 3
                                elif _u_ms < (c.markup_multileg_p3 + c.markup_multileg_p2):
                                    sqz_n_cur = 2
                                else:
                                    sqz_n_cur = 1
                        T_sqz = int(sqz_rng.integers(c.squeeze_hours_min, c.squeeze_hours_max + 1))
                        u_p = sqz_rng.random()
                        pareto_draw = ((1.0 - u_p) ** (-1.0 / c.df_f4)) - 1.0
                        if c.enable_capitulation_regime:
                            ann_sqz_eff = (ann_vol_calm ** c.squeeze_vol_exponent) * (0.50 ** (1.0 - c.squeeze_vol_exponent))
                            g_tot = (c.squeeze_drift_vol_med + c.squeeze_drift_vol_scale * (pareto_draw / pareto_med)) * ann_sqz_eff
                            sqz_target_gain = min(g_tot, c.squeeze_drift_cap_vol * ann_sqz_eff)
                            if _is_markup_stack:
                                sqz_target_gain *= c.markup_leg_amp_scale
                            # Prop 765(ii) 5-wave (3+2) bursty upward squeeze: crisp g1 (~4.2%), vr72 (~8.2), pullback (~2.0%)
                            n1 = max(6, int(round(0.26 * T_sqz)))
                            n2 = max(3, int(round(0.10 * T_sqz)))
                            n3 = max(7, int(round(0.28 * T_sqz)))
                            n4 = max(3, int(round(0.10 * T_sqz)))
                            n5 = max(6, T_sqz - n1 - n2 - n3 - n4)
                            T_sqz = n1 + n2 + n3 + n4 + n5
                            w1 = sqz_rng.gamma(shape=c.squeeze_5wave_gamma_shape, scale=1.0, size=n1); w1 = 0.34 * w1 / np.sum(w1)
                            w2 = np.zeros(n2, dtype=np.float64)
                            w3 = sqz_rng.gamma(shape=c.squeeze_5wave_gamma_shape, scale=1.0, size=n3); w3 = 0.36 * w3 / np.sum(w3)
                            w4 = np.zeros(n4, dtype=np.float64)
                            w5 = sqz_rng.gamma(shape=c.squeeze_5wave_gamma_shape, scale=1.0, size=n5); w5 = 0.30 * w5 / np.sum(w5)
                            casc_weights = np.concatenate((w1, w2, w3, w4, w5))
                            sqz_vol_mult_cur = (c.squeeze_vol_boost * 0.96) * math.sqrt(
                                sqz_target_gain / max(0.08, 0.34 * ann_sqz_eff)
                            )
                        else:
                            g_tot = c.squeeze_drift_med * 0.90 + c.squeeze_drift_scale * (pareto_draw / pareto_med)
                            sqz_target_gain = min(g_tot, c.squeeze_drift_cap)
                            w_raw = sqz_rng.gamma(shape=c.squeeze_gamma_shape, scale=1.0, size=T_sqz)
                            if c.squeeze_front_loaded:
                                w_raw = w_raw * np.exp(-np.arange(T_sqz, dtype=np.float64) / (1.1 * T_sqz))
                            if c.squeeze_pause_hours > 0 and c.squeeze_pause_mult < 1.0:
                                n_leg = max(8, T_sqz // 3)
                                p1 = max(2, n_leg - 2)
                                p2 = max(p1 + 4, 2 * n_leg - 2)
                                w_raw[p1:min(T_sqz, p1 + c.squeeze_pause_hours)] *= c.squeeze_pause_mult
                                w_raw[p2:min(T_sqz, p2 + c.squeeze_pause_hours)] *= c.squeeze_pause_mult
                            casc_weights = w_raw / np.sum(w_raw)
                            sqz_vol_mult_cur = c.squeeze_vol_boost * math.sqrt(sqz_target_gain / c.squeeze_drift_med)
                        casc_step_i = 0
                        casc_rem_h = T_sqz
                        q_hook = 0.0
                        q_run = 0.0
                        a_chop = 0.0
                        x_shelf = lp_next
                elif casc_phase == 1 and casc_rem_h == 0:
                    actual_drop = max(0.03 if c.enable_capitulation_regime else 0.05, casc_start_lp - lp_next)
                    if c.enable_capitulation_regime and (not casc_is_climax):
                        # Compact 2-3.5 day choppy intermediate relief consolidation (Prop. 765(ii) 3-wave A-B-C)
                        f_ret = float(casc_rng.uniform(0.26, 0.42))
                        casc_bounce_target = min(f_ret * actual_drop, 0.12 * ann_vol_t)
                        T_bounce = int(casc_rng.integers(c.cascade_mid_bounce_min, c.cascade_mid_bounce_max + 1))
                        n_a = max(18, int(round(0.35 * T_bounce)))
                        n_b = max(16, int(round(0.30 * T_bounce)))
                        n_c = max(18, T_bounce - n_a - n_b)
                        T_bounce = n_a + n_b + n_c
                        w_a = casc_rng.gamma(shape=1.2, scale=1.0, size=n_a); w_a = 0.58 * w_a / np.sum(w_a)
                        w_b_leg = casc_rng.gamma(shape=1.2, scale=1.0, size=n_b); w_b_leg = -0.26 * w_b_leg / np.sum(w_b_leg)
                        w_c = casc_rng.gamma(shape=1.2, scale=1.0, size=n_c); w_c = 0.68 * w_c / np.sum(w_c)
                        casc_weights = np.concatenate((w_a, w_b_leg, w_c))
                    else:
                        reb_vol_cap = c.cascade_rebound_cap_mult * (ann_vol_calm ** c.cascade_rebound_vol_exp) * (0.45 ** (1.0 - c.cascade_rebound_vol_exp))
                        ref_drop = max(
                            actual_drop,
                            min(0.98 * (seq_high_lp - lp_next), reb_vol_cap) if c.enable_capitulation_regime else actual_drop,
                        )
                        dc_p = (0.02 if c.enable_capitulation_regime else c.cascade_deadcat_prob)
                        if casc_rng.random() < dc_p:
                            f_ret = float(casc_rng.uniform(0.08, 0.18)) if c.enable_capitulation_regime else float(casc_rng.uniform(0.0, 0.12))
                            is_deadcat = True
                        else:
                            if c.enable_capitulation_regime:
                                attractors = (c.x_star, c.b_offset, 0.5, c.triage_1_minus_b, 1.0 / math.sqrt(2.0))
                                probs_ret = (0.01, 0.01, 0.08, 0.36, 0.54)
                                attr_idx = int(casc_rng.choice(5, p=probs_ret))
                                f_ret = float(np.clip(attractors[attr_idx] + casc_rng.normal(0.0, 0.05), 0.30, 0.90))
                                if casc_is_calm_wash:
                                    f_ret = min(0.92, f_ret + 0.08)
                            else:
                                attractors = (c.x_star, c.b_offset, 0.5, c.triage_1_minus_b)
                                probs_ret = (0.15, 0.30, 0.35, 0.20)
                                attr_idx = int(casc_rng.choice(4, p=probs_ret))
                                f_ret = float(np.clip(attractors[attr_idx] + casc_rng.normal(0.0, 0.05), 0.15, 0.80))
                            is_deadcat = False
                        casc_bounce_target = f_ret * ref_drop
                        if c.enable_capitulation_regime:
                            T_bounce = (
                                int(casc_rng.integers(c.cascade_calm_bounce_min, c.cascade_calm_bounce_max + 1))
                                if casc_is_calm_wash
                                else int(casc_rng.integers(c.cascade_climax_bounce_min, c.cascade_climax_bounce_max + 1))
                            )
                        else:
                            T_bounce = int(casc_rng.integers(48, 109))
                        if is_deadcat:
                            t_grid = np.arange(T_bounce, dtype=np.float64)
                            w_b = casc_rng.gamma(shape=0.7, scale=1.0, size=T_bounce) / (1.0 + (t_grid / (0.5 * T_bounce)) ** 2)
                            casc_weights = w_b / np.sum(w_b)
                        elif c.enable_capitulation_regime:
                            # Choppy 3-wave A-B-C spatial repacking (Prop. 765(ii) & Thm. 780 rho_0 = 1/sqrt(2)):
                            # Completes inside 4-6d (96-144h) so rebound offsets crash VR_1w instead of creating a 1w trend
                            n_a = max(24, int(round(0.28 * T_bounce)))
                            n_b = max(20, int(round(0.24 * T_bounce)))
                            n_c = max(c.cascade_bounce_wavec_min, T_bounce - n_a - n_b)
                            T_bounce = n_a + n_b + n_c
                            w_a = casc_rng.gamma(shape=1.3, scale=1.0, size=n_a); w_a = 0.44 * w_a / np.sum(w_a)
                            w_b_leg = casc_rng.gamma(shape=1.3, scale=1.0, size=n_b); w_b_leg = -0.20 * w_b_leg / np.sum(w_b_leg)
                            w_c = casc_rng.gamma(shape=1.3, scale=1.0, size=n_c); w_c = 0.76 * w_c / np.sum(w_c)
                            casc_weights = np.concatenate((w_a, w_b_leg, w_c))
                        else:
                            n_a = max(12, int(round(0.35 * T_bounce)))
                            n_b = max(10, int(round(0.25 * T_bounce)))
                            n_c = max(12, T_bounce - n_a - n_b)
                            T_bounce = n_a + n_b + n_c
                            w_a = casc_rng.gamma(shape=0.7, scale=1.0, size=n_a); w_a = 0.60 * (w_a / np.sum(w_a))
                            w_b_leg = casc_rng.gamma(shape=0.8, scale=1.0, size=n_b); w_b_leg = -0.20 * (w_b_leg / np.sum(w_b_leg))
                            w_c = casc_rng.gamma(shape=0.7, scale=1.0, size=n_c); w_c = 0.60 * (w_c / np.sum(w_c))
                            casc_weights = np.concatenate((w_a, w_b_leg, w_c))
                        if c.enable_capitulation_regime and ref_drop >= 0.10 * ann_vol_t:
                            purge_rem_h = c.cascade_purge_hours
                            purge_floor_lp = lp_next
                            purge_scale = ref_drop
                            if v_price < 0.0:
                                v_price *= 0.15
                    casc_step_i = 0
                    casc_rem_h = T_bounce
                    casc_phase = 2
                    x_shelf = lp_next
                    a_chop = 1.0
                    prev_u_chop = 0.0
                    last_shock_t = t
                elif casc_phase == 2:
                    x_shelf += casc_drift
                    if casc_rem_h == 0:
                        casc_phase = 0
                        if c.enable_capitulation_regime and casc_n_cur > 2:
                            casc_n_cur -= 1
                            # True ~7-day (m=97) inter-leg Rydberg spacing (bounce + cooldown ~168h > 120h)
                            casc_cooldown = int(casc_rng.integers(c.cascade_mid_cooldown_min, c.cascade_mid_cooldown_max + 1))
                        else:
                            casc_n_cur = 1
                            if c.enable_capitulation_regime:
                                casc_cooldown = c.cascade_climax_cooldown_hours
                            else:
                                lp_720_b = log_prices[t - 720] if t >= 720 else (float(hist_tail_lp[hist_len + t - 720]) if (hist_tail_lp is not None and t_eff >= 720) else lp_next)
                                in_dd_30d = (t_eff >= 720) and ((lp_next - lp_720_b) < -0.105)
                                casc_cooldown = c.cascade_drawdown_cooldown_hours if in_dd_30d else c.cascade_cooldown_hours
                        x_shelf = lp_next
                elif casc_phase == 3 and casc_rem_h == 0:
                    actual_gain = max(0.05, lp_next - casc_start_lp)
                    # Real BTC upward short squeezes hold most of their gain (median 7d retrace ~22-30%,
                    # ~14-22% after calm compression): 45% pure shelf-hold (0-6%), else modest pullback
                    # around {x*/4, x*/2, x*} so observed 7d min retrace (including noise) lands ~25-30%.
                    if sqz_rng.random() < c.squeeze_hold_prob:
                        f_ret = float(sqz_rng.uniform(0.0, 0.06))
                    else:
                        sqz_attrs = (0.25 * c.x_star, 0.5 * c.x_star, c.x_star)
                        attr_idx = int(sqz_rng.choice(3, p=(0.30, 0.45, 0.25)))
                        f_ret = float(np.clip(sqz_attrs[attr_idx] + sqz_rng.normal(0.0, 0.03), 0.03, 0.35))
                    casc_bounce_target = -f_ret * actual_gain
                    T_cool = int(sqz_rng.integers(48, 97))
                    t_grid = np.arange(T_cool, dtype=np.float64)
                    w_c = sqz_rng.gamma(shape=0.8, scale=1.0, size=T_cool) / (1.0 + (t_grid / (0.5 * T_cool)) ** 2)
                    casc_weights = w_c / np.sum(w_c)
                    casc_step_i = 0
                    casc_rem_h = T_cool
                    casc_phase = 4
                    x_shelf = lp_next
                    a_chop = 1.0
                    prev_u_chop = 0.0
                    last_shock_t = t
                elif casc_phase == 4:
                    x_shelf += casc_drift
                    if casc_rem_h == 0:
                        casc_phase = 0
                        if use_markup_mom and sqz_n_cur > 1:
                            sqz_n_cur -= 1
                            sqz_cooldown = int(sqz_rng.integers(c.markup_interleg_cooldown_min, c.markup_interleg_cooldown_max + 1))
                        else:
                            sqz_cooldown = c.squeeze_cooldown_hours
                        x_shelf = lp_next

            # Advance Post-Shock Local Cartan Chamber state machine (immediate chop, zero delay)
            if c.enable_fast_cascade and c.enable_post_shock_chop and casc_phase not in (1, 3):
                is_sec_shock = (not is_calm_breakout) and (
                    ((abs(step_return) > c.x2_leverage * sig_macro) and (abs(eps[t]) > c.xc_sigma_ratio))
                    or trig_4h
                )
                if is_calm_breakout:
                    last_shock_t = t
                    x_shelf = lp_next
                    a_chop = 1.0
                    prev_u_chop = 0.0
                    if t_eff >= 3:
                        lp_m3 = log_prices[t - 3] if t >= 3 else float(hist_tail_lp[hist_len + t - 3])
                        ret_4h = lp_next - lp_m3
                        run_mult = c.post_shock_run_frac if c.enable_capitulation_regime else dyn_complement
                        q_run += run_mult * ret_4h
                elif is_sec_shock:
                    last_shock_t = t
                    x_shelf = lp_next
                    a_chop = 1.0
                    prev_u_chop = 0.0
                    q_run = 0.0  # fresh shock extinguishes prior breakout drift
                else:
                    a_chop *= phi_chop
                    if a_chop < 0.01:
                        a_chop = 0.0
                    x_shelf += (alpha_shelf * (1.0 - chop_gate)) * (lp_next - x_shelf)
            elif casc_phase in (1, 3):
                x_shelf = lp_next

        # ---------------------------------------------------------------------
        # 5. Ontological Oological Candlestick Foam (Open, High, Low, Close)
        #    & Delta-Cell Dual-Flow Decomposition (Chapters 43, 182, 186, 187, 243, 292)
        # ---------------------------------------------------------------------
        # Using a dedicated deterministic sub-stream so the primary Close-to-Close
        # RNG trajectory remains 100% invariant.
        wick_rng = np.random.default_rng((seed if seed is not None else 0) + 137036)
        log_open = log_prices[:-1].copy()
        log_close = log_prices[1:].copy()
        log_body_top = np.maximum(log_open, log_close)
        log_body_bot = np.minimum(log_open, log_close)
        abs_body = np.abs(returns)

        # Intra-bubble Albumen frustration membrane breathing (Ch. 243.10 Thm. 946 & Ch. 182.2.3):
        # Two-way cancelled sub-bubble excursions scaled by b = (1-x*)/2 and x* = 0.2678,
        # plus Rayleigh-Taylor splash fingers (R_Rayleigh = 0.1689, Eq. 187.4) when |r_t| > sqrt(3)*sigma_t
        z_up = np.abs(wick_rng.standard_normal(n_steps))
        z_dn = np.abs(wick_rng.standard_normal(n_steps))
        xc_arr = c.xc_sigma_ratio * sigmas
        excess_shock = np.maximum(abs_body - xc_arr, 0.0)

        # Upper wick (log H_t - max(log O_t, log C_t)):
        wick_up = (
            c.b_offset * sigmas * z_up
            + 0.5 * c.x_star * abs_body * (1.0 + 0.5 * z_up)
            + c.rayleigh_hook_ratio * excess_shock * np.where(returns >= 0.0, 1.0, c.x_star)
        )
        # Lower wick (min(log O_t, log C_t) - log L_t), including Cartan 14/13 downside skew:
        down_skew = 1.0 + c.cartan_skew_a23
        wick_dn = (
            c.b_offset * down_skew * sigmas * z_dn
            + 0.5 * c.x_star * abs_body * (1.0 + 0.5 * z_dn)
            + c.rayleigh_hook_ratio * down_skew * excess_shock * np.where(returns < 0.0, 1.0, c.x_star)
        )

        log_high = log_body_top + wick_up
        log_low = log_body_bot - wick_dn

        # Delta-cell dual flows Phi_t^+ (Universe expansion) and Phi_t^- (Antiverse shedding)
        # satisfying Eq. (292.2):  Delta x_t = Phi_t^+ - Phi_t^-  and  ln(H_t / L_t) = Phi_t^+ + Phi_t^-
        cancelled_foam_flux = 0.5 * (wick_up + wick_dn)
        phi_plus = np.maximum(returns, 0.0) + cancelled_foam_flux
        phi_minus = np.maximum(-returns, 0.0) + cancelled_foam_flux

        # 4-Phase Wyckoff / Eversion Cycle state Delta s in {0, 1, 2, 3} (Proposition 765(i)):
        # 0: Accumulation floor (delta < 0, rising/flat)
        # 1: Markup expansion (E^0 -> E^1, forward impulse)
        # 2: Frustration / Distribution focus (E^1 -> E^2, |delta| near peak)
        # 3: Markdown / Archive shedding (E^2 -> E^3, return flow)
        eversion_phase = np.zeros(n_steps, dtype=np.int32)
        for t in range(n_steps):
            ph = phase_in_epoch[t]
            if ph < 0.08:
                eversion_phase[t] = 0
            elif ph < c.b_offset:
                eversion_phase[t] = 1
            elif ph < c.triage_1_minus_b:
                eversion_phase[t] = 2
            else:
                eversion_phase[t] = 3

        return {
            "prices": np.exp(log_prices),
            "open_prices": np.exp(log_open),
            "high_prices": np.exp(log_high),
            "low_prices": np.exp(log_low),
            "close_prices": np.exp(log_close),
            "wick_up_log": wick_up,
            "wick_down_log": wick_dn,
            "phi_plus": phi_plus,
            "phi_minus": phi_minus,
            "eversion_phase": eversion_phase,
            "returns": returns,
            "sigmas": sigmas,
            "f4_eq_prices": f4_eq_price,
            "planb_s2f_prices": planb_s2f_price,
            "osc_prices": np.exp(osc_log_prices),
            "cascade_flow": cascade_flow,
            "cascade_phase": cascade_phase_arr,
            "hours": hours,
        }

    @staticmethod
    def _resolve_history_end_hours(
        n_hist_returns: int,
        history_end_hours: Optional[float] = None,
        history_end_utc: Optional[object] = None,
    ) -> float:
        """
        Resolves the cycle-time coordinate (hours since Halving 2: 2016-07-09 16:46:13 UTC)
        of the final historical price bar history_prices[-1].
        """
        if history_end_hours is not None and history_end_utc is not None:
            raise ValueError("Specify at most one of history_end_hours or history_end_utc.")
        if history_end_hours is not None:
            return float(history_end_hours)
        if history_end_utc is not None:
            if isinstance(history_end_utc, datetime):
                dt = history_end_utc
            else:
                s = str(history_end_utc).strip()
                if s.endswith("Z"):
                    s = s[:-1] + "+00:00"
                dt = datetime.fromisoformat(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return float((dt - HALVING2_UTC).total_seconds() / 3600.0)
        return float(n_hist_returns)

    def infer_state_from_history(
        self,
        history_prices: Sequence[float],
        history_end_hours: Optional[float] = None,
        history_end_utc: Optional[object] = None,
        enable_secular_vol_decay: bool = True,
        base_price: float = 650.0,
        infer_cooldowns: bool = True,
        sample_posterior: bool = True,
        max_filter_hours: int = 35040,
    ) -> Dict[str, object]:
        """
        Infers the latent F4 Markov state at the end of an observed hourly price tape
        so stochastic continuations splice seamlessly onto real or synthetic history
        without breaking cross-seam volatility clustering, ACF(|r|), Variance Ratios,
        trailing drawdown/calm-compression state, or post-shock Cartan chamber ringing.

        Method:
          1. Exact 7-state causal linear-Gaussian Kalman filter on log-squared returns
             over the 7 latent AR(1) volatility & fragility rungs:
               z = [r_m91 (1.4h), r_4h, r_36h, r_16d, r_30d, r_91d, F_182d]
             with exact Gaussian-quadrature Jensen-bias subtraction (E[ln V] < 0),
             exact Stein linear loadings H, unobserved short-cavity + chi^2_1 observation
             noise R, and exact Cartan leverage drift (-rho_j * sqrt(1 - phi_j^2) * eps_{t-1}).
          2. Exact posterior covariance P_T and Cholesky/spectral factor L_T so each
             continuation draws z_T ~ N(z_hat_T, P_T), preserving exact marginal
             stationary covariance Cov(z_hat_T) + E[P_T] = I_7 across the splice.
          3. Causal replay of GARCH(1,1) asymmetric multiplier, local Cartan shock
             chamber (a_chop, x_shelf, q_hook, q_run, prev_u, last_shock_t), trailing
             721-bar monotonic deque history (30d drawdown & calm-compression range),
             and (optional) recent climax purge / cascade / squeeze / E1 cooldowns.

        Args:
            history_prices: 1D sequence of positive hourly prices (length >= 2).
            history_end_hours: Optional hours since Halving 2 (2016-07-09 16:46:13 UTC)
                for history_prices[-1]. Mutually exclusive with history_end_utc.
            history_end_utc: Optional ISO-8601 UTC string or datetime for history_prices[-1].
            enable_secular_vol_decay: Must match the setting used for continuations.
            base_price: Equilibrium staircase anchor (default 650.0 at Halving 2).
            infer_cooldowns: If True, infers recent post-climax purge floor and
                cascade/squeeze/E1 cooldown timers from the trailing history.
            sample_posterior: If True (recommended), each continuation samples
                z_T ~ N(kalman_mean, P_T) to preserve exact marginal dispersion;
                if False, starts every path at the posterior mean kalman_mean.
            max_filter_hours: Maximum trailing hours to run through the Kalman filter
                (default 35,040h = 4 years, >8x the longest 4,383h fragility timescale).

        Returns:
            Dictionary suitable for passing as `initial_state` to `generate(...)`,
            plus human-readable diagnostic summaries (`inferred_ann_vol_pct`, etc.).
        """
        c = self.config
        prices = np.asarray(history_prices, dtype=np.float64)
        if prices.ndim != 1 or len(prices) < 2:
            raise ValueError("history_prices must be a 1D sequence with at least 2 prices.")
        if not np.all(np.isfinite(prices)) or np.any(prices <= 0.0):
            raise ValueError("history_prices must contain finite positive values.")

        n_ret_total = len(prices) - 1
        h_end = self._resolve_history_end_hours(n_ret_total, history_end_hours, history_end_utc)

        # Slice to max_filter_hours (preserving exact end alignment) for O(1) speed on decade tapes
        if max_filter_hours is not None and n_ret_total > int(max_filter_hours):
            prices_use = prices[-(int(max_filter_hours) + 1) :]
        else:
            prices_use = prices
        log_hist = np.log(prices_use)
        r_hist = np.diff(log_hist)
        T = len(r_hist)

        # Deterministic secular volatility & 4-phase eversion envelopes across history
        h_steps = h_end - np.arange(T, 0, -1, dtype=np.float64)
        ep_float, ep_idx, ph_arr = self.compute_epoch_coordinates(np.maximum(h_steps, 0.0))

        sig0_eff = c.sigma0_hourly * (c.capitulation_vol_scale if c.enable_capitulation_regime else 1.0)
        if enable_secular_vol_decay:
            base_sig_arr = sig0_eff * (c.x_star + (1.0 - c.x_star) * (0.5 ** ep_float))
        else:
            base_sig_arr = np.full(T, sig0_eff, dtype=np.float64)
        base_v_arr = base_sig_arr ** 2

        ep_diseq_arr = np.where(c.enable_etf_frontrun & (ep_idx >= 2), c.knight_gap_frac, 1.0)
        u_mania = (ph_arr - c.b_offset) / c.delta_rho_half
        mania_boost = ep_diseq_arr * c.b_offset / (1.0 + u_mania * u_mania)
        u_halv = ph_arr / c.cartan_skew_a23
        halving_pulse = ep_diseq_arr * c.rayleigh_hook_ratio / (1.0 + u_halv * u_halv)
        u_quiet = np.clip((ph_arr - c.triage_1_minus_b) / c.b_offset, 0.0, 1.0)
        quiet_dip = np.where(
            ph_arr > c.triage_1_minus_b,
            c.b_offset * c.triage_1_minus_b * (np.sin(math.pi * u_quiet) ** 2),
            0.0,
        )
        phase_mult_arr = ((1.0 - c.cartan_skew_a23) + mania_boost + halving_pulse - quiet_dip) ** 2

        # Exact equilibrium at splice end so delta_osc = log P_end - log Eq_end (zero artificial tether jerk)
        staircase_anchor = float(prices_use[0]) if (h_end == float(T) and base_price == 650.0) else base_price
        f4_eq_end, _, _, _ = self.compute_equilibrium_staircase(
            np.array([max(0.0, h_end)], dtype=np.float64), initial_price=staircase_anchor
        )
        log_eq_end = float(math.log(f4_eq_end[0]))

        # ---------------------------------------------------------------------
        # Exact Gaussian-Quadrature Log-Variance Moments (Zero Jensen Bias)
        # State vector z (7D): [r_m91, r_4h, r_36h, r_16d, r_30d, r_91d, F_182d]
        # ---------------------------------------------------------------------
        z_grid = np.linspace(-7.0, 7.0, 4001)
        w_z = norm.pdf(z_grid)
        w_z /= np.sum(w_z)

        # (1) Standard-normal log chi^2_1 noise with exact floor exp(-10)
        log_chi_floor = -10.0
        u_chi = np.log(np.maximum(z_grid * z_grid, math.exp(log_chi_floor)))
        mu_chi2 = float(np.sum(w_z * u_chi))
        R_chi2 = float(np.sum(w_z * (u_chi - mu_chi2) ** 2))

        # (2) Short-root bounded Inverse-Gamma cavity V_short
        grid_g = np.linspace(-7.5, 7.5, 5001)
        chi_grid = gamma_dist.ppf(norm.cdf(-grid_g), a=0.5 * c.df_f4, scale=2.0)
        max_mult_1h = c.short_cavity_cap_mult if c.enable_capitulation_regime else (c.xc_sigma_ratio ** 2)
        chi_grid = np.maximum(chi_grid, (c.df_f4 - 2.0) / (max_mult_1h ** 2))
        ig_var_grid = (c.df_f4 - 2.0) / chi_grid
        w_g = norm.pdf(grid_g)
        w_g /= np.sum(w_g)
        ig_var_grid /= float(np.sum(ig_var_grid * w_g))
        log_ig = np.log(ig_var_grid)
        mu_short = float(np.sum(w_g * log_ig))
        s_short = float(np.sum(w_g * grid_g * (log_ig - mu_short)))
        var_short = float(np.sum(w_g * (log_ig - mu_short) ** 2))

        H = np.zeros(7, dtype=np.float64)
        H_short = np.zeros(7, dtype=np.float64)
        if c.enable_capitulation_regime:
            H_short[0] = s_short * math.sqrt(c.triage_1_minus_b)
        else:
            H_short[1] = s_short * math.sqrt(0.5)
            H_short[2] = s_short * math.sqrt(0.5 * c.x_star)
        H += H_short
        R_short = max(0.0, var_short - float(np.dot(H_short, H_short)))

        # (3) Long-root macro weather V_long
        amps = np.array(c.rung_amplitudes, dtype=np.float64)
        w_long_v8 = np.array([amps[2] ** 2, amps[3] ** 2], dtype=np.float64)
        w_long_v8 /= np.sum(w_long_v8)
        if c.enable_capitulation_regime:
            w16, w30, w91 = c.long_vol_weights
            w_tot = max(1e-12, w16 + w30 + w91)
            w16, w30, w91 = w16 / w_tot, w30 / w_tot, w91 / w_tot
            sig_long = c.long_vol_sigma
            gcap = c.long_vol_tanh_cap
            mean_v_long = float(np.sum(w_z * np.exp(2.0 * sig_long * gcap * np.tanh(z_grid / gcap))))
            log_vl = 2.0 * sig_long * gcap * np.tanh(z_grid / gcap) - math.log(mean_v_long)
            mu_long = float(np.sum(w_z * log_vl))
            s_long = float(np.sum(w_z * z_grid * (log_vl - mu_long)))
            var_long = float(np.sum(w_z * (log_vl - mu_long) ** 2))
            H[3] = s_long * math.sqrt(w16)
            H[4] = s_long * math.sqrt(w30) if w30 > 0.0 else 0.0
            H[5] = s_long * math.sqrt(w91)
            R_long = max(0.0, var_long - (H[3] ** 2 + H[4] ** 2 + H[5] ** 2))
        else:
            w16, w30, w91 = float(w_long_v8[0]), 0.0, float(w_long_v8[1])
            sig_long = c.b_offset
            gcap = 0.0
            mean_v_long = math.exp(2.0 * (sig_long ** 2))
            mu_long = -2.0 * (sig_long ** 2)
            s_long = 2.0 * sig_long
            H[3] = s_long * math.sqrt(w16)
            H[4] = 0.0
            H[5] = s_long * math.sqrt(w91)
            R_long = 0.0

        # (4) Slow 6-month leverage-fragility OU state V_frag
        if c.enable_capitulation_regime:
            f_cl = np.clip(z_grid, -2.2, 2.2)
            log_vf = 2.0 * c.fragility_vol_scale * f_cl - 2.0 * (c.fragility_vol_scale ** 2)
            mu_frag = float(np.sum(w_z * log_vf))
            s_frag = float(np.sum(w_z * z_grid * (log_vf - mu_frag)))
            var_frag = float(np.sum(w_z * (log_vf - mu_frag) ** 2))
            H[6] = s_frag
            R_frag = max(0.0, var_frag - s_frag * s_frag)
        else:
            mu_frag = 0.0
            H[6] = 0.0
            R_frag = 0.0

        mu_obs = mu_chi2 + mu_short + mu_long + mu_frag
        R_obs = R_chi2 + R_short + R_long + R_frag

        # 7-state AR(1) transition parameters matching generate() exactly
        taus = np.array(
            [
                c.short_cavity_tau_hours,
                c.rung_taus_hours[0],
                c.rung_taus_hours[1],
                c.rung_taus_hours[2],
                720.0,
                c.rung_taus_hours[3],
                max(24.0, c.fragility_tau_hours),
            ],
            dtype=np.float64,
        )
        phi = np.exp(-1.0 / taus)
        rho = np.array(
            [
                2.0 * c.cartan_skew_a23,
                2.0 * c.cartan_skew_a23,
                2.0 * c.cartan_skew_a23,
                c.cartan_skew_a23,
                c.cartan_skew_a23,
                c.cartan_skew_a23,
                0.0,
            ],
            dtype=np.float64,
        )
        b_lev = -rho * np.sqrt(np.maximum(0.0, 1.0 - phi * phi))
        q_diag = (1.0 - phi * phi) * (1.0 - rho * rho)
        phi_outer = np.outer(phi, phi)

        # Stationary prior N(0, I_7)
        z_hat = np.zeros(7, dtype=np.float64)
        P = np.eye(7, dtype=np.float64)

        # Causal GARCH & local Cartan chamber state replay
        garch_mult = 1.0
        g_alpha = c.garch_alpha
        g_beta = c.garch_beta
        q_hook = 0.0
        prev_u = 0.0
        prev_u_chop = 0.0
        x_shelf = float(log_hist[0])
        a_chop = 0.0
        q_run = 0.0
        eps_prev = 0.0
        last_shock_t = -10

        tau_diurnal = c.rung_taus_hours[1]
        phi_chop = math.exp(-1.0 / tau_diurnal)
        alpha_shelf = 1.0 / 168.0
        lam_run = 1.0 / tau_diurnal
        z4_shock_mult = 2.0 * c.df_f4
        dyn_complement = 1.0 - c.x_star
        chop_r = c.post_shock_chop_rate if c.enable_capitulation_regime else c.rayleigh_hook_ratio
        chop_dip_c = (c.post_shock_dipole_mult * c.cartan_skew_a23) if c.enable_capitulation_regime else c.cartan_skew_a23
        sqrt_w16 = math.sqrt(w16)
        sqrt_w30 = math.sqrt(w30) if w30 > 0.0 else 0.0
        sqrt_w91 = math.sqrt(w91)
        frag_v_bias = 2.0 * (c.fragility_vol_scale ** 2)
        exp_floor = math.exp(log_chi_floor)
        y_hi_clip = 9.0

        H_macro = H - H_short
        for t in range(T):
            # 1. Kalman predict step from t-1 -> t (with exact Cartan leverage drift from eps_prev)
            if t > 0:
                z_hat = phi * z_hat + b_lev * eps_prev
                P = P * phi_outer
                P[0, 0] += q_diag[0]
                P[1, 1] += q_diag[1]
                P[2, 2] += q_diag[2]
                P[3, 3] += q_diag[3]
                P[4, 4] += q_diag[4]
                P[5, 5] += q_diag[5]
                P[6, 6] += q_diag[6]

            r_t = float(r_hist[t])
            det_v = float(base_v_arr[t] * phase_mult_arr[t])

            # Predicted conditional variances prior to observing r_t (including exact posterior RMS factor)
            g_long_p = sqrt_w16 * z_hat[3] + sqrt_w30 * z_hat[4] + sqrt_w91 * z_hat[5]
            if c.enable_capitulation_regime:
                v_long_p = math.exp(2.0 * sig_long * gcap * math.tanh(g_long_p / gcap)) / mean_v_long
                f_cl_p = max(-2.2, min(2.2, float(z_hat[6])))
                v_frag_p = math.exp(2.0 * c.fragility_vol_scale * f_cl_p - frag_v_bias)
                v_short_p = math.exp(mu_short + float(H_short[0] * z_hat[0]) + 0.5 * R_short)
            else:
                v_long_p = math.exp(2.0 * sig_long * g_long_p - 2.0 * (sig_long ** 2))
                v_frag_p = 1.0
                v_short_p = math.exp(mu_short + float(H_short[1] * z_hat[1] + H_short[2] * z_hat[2]) + 0.5 * R_short)

            var_y_macro = float(H_macro @ (P @ H_macro))
            sig_macro = math.sqrt(max(det_v * v_frag_p * v_long_p * math.exp(0.5 * var_y_macro), 1e-10))
            sig_pred = math.sqrt(max(det_v * v_frag_p * v_long_p * v_short_p * garch_mult, 1e-10))

            # 2. Kalman measurement update on log-squared return y_t
            ratio_sq = (r_t * r_t) / max(det_v * garch_mult, 1e-16)
            y_t = math.log(max(ratio_sq, exp_floor)) - mu_obs
            if y_t > y_hi_clip:
                y_t = y_hi_clip
            pred_y = float(np.dot(H, z_hat))
            PH = P @ H
            S_inn = float(np.dot(H, PH)) + R_obs
            K = PH / S_inn
            z_hat = z_hat + K * (y_t - pred_y)
            P = P - np.outer(K, PH)

            # 3. Causal microstructure & post-shock local Cartan chamber replay
            if c.enable_fast_cascade:
                hook_now = c.hook_decay_rate * q_hook
                q_hook -= hook_now
                if c.enable_post_shock_chop:
                    run_now = lam_run * q_run
                    q_run -= run_now
                    x_shelf += run_now
                else:
                    run_now = 0.0

                if c.enable_post_shock_chop and a_chop > 0.0:
                    chop_gate = a_chop * a_chop
                    chop_pull = -chop_r * chop_gate * (float(log_hist[t]) - x_shelf)
                    chop_dipole = -(chop_dip_c * chop_gate) * prev_u_chop
                else:
                    chop_gate = 0.0
                    chop_pull = 0.0
                    chop_dipole = 0.0

                dipole_recoil = -0.5 * c.delta_sweep * prev_u + chop_dipole
                # Recover causal stochastic innovation u_est (clamped gently against drift runaway)
                fb_total = hook_now + dipole_recoil + chop_pull + run_now
                u_est = r_t - fb_total
                eps_est = max(-4.0, min(4.0, u_est / sig_pred))
                prev_u = u_est
                prev_u_chop = u_est

                trig_1h = (
                    c.enable_post_shock_chop
                    and (abs(u_est) > c.x2_leverage * sig_macro)
                    and (abs(eps_est) > c.xc_sigma_ratio)
                )
                trig_4h = False
                if c.enable_post_shock_chop and (not trig_1h) and (t >= 3) and (t - last_shock_t >= 4):
                    r4_est = float(log_hist[t + 1] - log_hist[t - 3])
                    if abs(r4_est) > z4_shock_mult * sig_macro:
                        trig_4h = True

                is_calm_breakout = (
                    c.enable_post_shock_chop
                    and (a_chop < c.rayleigh_hook_ratio)
                    and (trig_1h or trig_4h)
                )
                xc_t = c.xc_sigma_ratio * sig_pred
                if abs(u_est) > xc_t and (not is_calm_breakout):
                    excess_u = u_est - math.copysign(xc_t, u_est)
                    q_hook -= c.rayleigh_hook_ratio * (c.x_star * u_est + 0.5 * excess_u)
            else:
                chop_gate = 0.0
                trig_4h = False
                is_calm_breakout = False
                u_est = r_t
                eps_est = max(-4.0, min(4.0, r_t / sig_pred))

            # 4. Causal GARCH(1,1) asymmetric multiplier update
            skew_w = (1.0 + 2.0 * c.cartan_skew_a23) if r_t < 0.0 else (1.0 - 2.0 * c.cartan_skew_a23)
            norm_sq = min((r_t / sig_pred) ** 2, c.x2_leverage ** 2)
            garch_mult = (1.0 - g_alpha - g_beta) + g_alpha * norm_sq * skew_w + g_beta * garch_mult
            eps_prev = max(-3.5, min(3.5, r_t / sig_pred))

            # 5. Advance post-shock Cartan chamber state to t + 1
            lp_next = float(log_hist[t + 1])
            if c.enable_fast_cascade and c.enable_post_shock_chop:
                is_sec_shock = (not is_calm_breakout) and (
                    ((abs(r_t) > c.x2_leverage * sig_macro) and (abs(eps_est) > c.xc_sigma_ratio))
                    or trig_4h
                )
                if is_calm_breakout:
                    last_shock_t = t
                    x_shelf = lp_next
                    a_chop = 1.0
                    prev_u_chop = 0.0
                    if t >= 3:
                        ret_4h = lp_next - float(log_hist[t - 3])
                        run_mult = c.post_shock_run_frac if c.enable_capitulation_regime else dyn_complement
                        q_run += run_mult * ret_4h
                elif is_sec_shock:
                    last_shock_t = t
                    x_shelf = lp_next
                    a_chop = 1.0
                    prev_u_chop = 0.0
                    q_run = 0.0
                else:
                    a_chop *= phi_chop
                    if a_chop < 0.01:
                        a_chop = 0.0
                    x_shelf += (alpha_shelf * (1.0 - chop_gate)) * (lp_next - x_shelf)

        # Symmetrize posterior covariance P_T and compute PSD square-root factor L_T
        P = 0.5 * (P + P.T)
        eigvals, eigvecs = np.linalg.eigh(P)
        eigvals = np.maximum(eigvals, 1e-9)
        kalman_chol = eigvecs @ np.diag(np.sqrt(eigvals))

        # Trailing 721-bar log-price history for exact 30d drawdown & calm-compression deques
        hist_tail_lp = log_hist[max(0, len(log_hist) - 721) :].copy()
        trailing_30d_high_lp = float(np.max(hist_tail_lp))
        trailing_30d_low_lp = float(np.min(hist_tail_lp))
        trailing_30d_dd = trailing_30d_high_lp - float(log_hist[-1])
        trailing_30d_range = trailing_30d_high_lp - trailing_30d_low_lp

        # Optional recent climax purge / fresh-drop regime posterior / cooldown inference
        purge_rem_h = 0
        purge_floor_lp = float(log_hist[-1])
        purge_scale = 0.0
        casc_cooldown = 0
        sqz_cooldown = 0
        e1_cooldown = 0
        seq_high_lp = trailing_30d_high_lp
        fresh_drop_state = None

        if infer_cooldowns and T >= 24:
            # 1. Check for a FRESH sharp waterfall drop in the last 72h (strictly causal, zero lookahead)
            scan_fresh = min(T, 72)
            sub_f = log_hist[-(scan_fresh + 1) :]
            best_f_drop = 0.0
            best_f_low = -1
            for j in range(1, len(sub_f)):
                lo_j = max(0, j - 72)
                d72 = float(np.max(sub_f[lo_j : j + 1]) - sub_f[j])
                if d72 > best_f_drop:
                    best_f_drop = d72
                    best_f_low = j
            if best_f_low >= 0:
                age_f = (len(sub_f) - 1) - best_f_low
                idx_low_abs = (len(log_hist) - 1) - age_f
                lo_30_f = max(0, idx_low_abs - 720)
                hi_30_f = float(np.max(log_hist[lo_30_f : idx_low_abs + 1]))
                trough_lp_f = float(log_hist[idx_low_abs])
                dd30_f = hi_30_f - trough_lp_f
                drop_ref_f = max(best_f_drop, 0.55 * dd30_f)
                recov_done_f = max(0.0, float(log_hist[-1]) - trough_lp_f)
                recov_frac_f = recov_done_f / max(0.05, drop_ref_f)
                # Fresh sharp selloff where hidden discrete cascade state is genuinely uncertain:
                # either climax bottomed (-> Phase-2 A-B-C rebound), waterfall continues (-> next leg), or chop.
                if best_f_drop >= 0.15 and dd30_f >= 0.20 and recov_frac_f < 0.35:
                    exh = min(1.0, max(0.0, (dd30_f - 0.20) / 0.30))
                    stab = min(1.0, age_f / 12.0) * min(1.0, recov_frac_f / 0.12)
                    p_reb = (0.30 + 0.15 * exh + 0.08 * stab) * (
                        1.0 - min(1.0, max(0.0, (recov_frac_f - 0.15) / 0.25))
                    )
                    p_con = min(0.42, max(0.15, 0.38 - 0.12 * exh - 0.10 * stab))
                    p_idl = max(0.15, 1.0 - p_reb - p_con)
                    norm_p = p_reb + p_con + p_idl
                    fresh_drop_state = {
                        "p_rebound": float(p_reb / norm_p),
                        "p_continue": float(p_con / norm_p),
                        "p_idle": float(p_idl / norm_p),
                        "drop_ref": float(drop_ref_f),
                        "recov_done": float(recov_done_f),
                        "recov_frac": float(recov_frac_f),
                        "trough_lp": float(trough_lp_f),
                        "dd30_at_low": float(dd30_f),
                        "age_low": int(age_f),
                    }
                    seq_high_lp = hi_30_f

            # 2. Post-bounce completed climax floor defense (Phase 0 quiet consolidation ONLY when
            #    a genuine climax already occurred >= 48h ago AND price has clearly lifted off the trough)
            if fresh_drop_state is None:
                scan_c = min(T, max(c.cascade_purge_hours, c.cascade_cooldown_hours))
                sub_lp = log_hist[-(scan_c + 1) :]
                best_drop72 = 0.0
                best_t_low = -1
                for j in range(1, len(sub_lp)):
                    lo_j = max(0, j - 72)
                    d72 = float(np.max(sub_lp[lo_j : j + 1]) - sub_lp[j])
                    if d72 > best_drop72:
                        best_drop72 = d72
                        best_t_low = j
                if best_t_low >= 0:
                    age_low = (len(sub_lp) - 1) - best_t_low
                    lo_30 = max(0, best_t_low - 720)
                    hi_before_low = float(np.max(sub_lp[lo_30 : best_t_low + 1]))
                    trough_lp_c = float(sub_lp[best_t_low])
                    dd30_at_low = hi_before_low - trough_lp_c
                    lifted_above_trough = float(log_hist[-1]) - trough_lp_c
                    is_completed_climax = (
                        ((best_drop72 >= 0.18) or (dd30_at_low >= 0.30 and best_drop72 >= 0.14))
                        and (age_low >= 48)
                        and (lifted_above_trough >= max(0.05, 0.18 * best_drop72))
                    )
                    if is_completed_climax:
                        if c.enable_capitulation_regime and age_low < c.cascade_purge_hours:
                            # Defend the actual historical trough, NEVER placing support_lvl at spot price!
                            max_safe_scale = max(0.0, (float(log_hist[-1]) - 0.03 - trough_lp_c) / 0.30)
                            if max_safe_scale >= 0.05:
                                purge_rem_h = int(c.cascade_purge_hours - age_low)
                                purge_floor_lp = trough_lp_c
                                purge_scale = min(dd30_at_low, max_safe_scale)
                        if age_low < c.cascade_cooldown_hours:
                            casc_cooldown = int(c.cascade_cooldown_hours - age_low)
                        seq_high_lp = hi_before_low

            # Recent upward short-squeeze detection within squeeze_cooldown_hours (1440h)
            scan_s = min(T, c.squeeze_cooldown_hours)
            sub_s = log_hist[-(scan_s + 1) :]
            best_rise72 = 0.0
            best_t_hi = -1
            for j in range(1, len(sub_s)):
                lo_j = max(0, j - 72)
                r72 = float(sub_s[j] - np.min(sub_s[lo_j : j + 1]))
                if r72 > best_rise72:
                    best_rise72 = r72
                    best_t_hi = j
            if best_t_hi >= 0 and best_rise72 >= 0.18:
                age_hi = (len(sub_s) - 1) - best_t_hi
                if age_hi < c.squeeze_cooldown_hours:
                    sqz_cooldown = int(c.squeeze_cooldown_hours - age_hi)

            # Recent E1 dipole impulse detection within e1_dipole_cooldown_hours (168h)
            if c.enable_capitulation_regime and c.enable_e1_dipole_impulses and T >= 6:
                scan_e1 = min(T, c.e1_dipole_cooldown_hours)
                sub_e1 = log_hist[-(scan_e1 + 1) :]
                last_e1_j = -1
                for j in range(6, len(sub_e1)):
                    if abs(float(sub_e1[j] - sub_e1[j - 6])) >= 0.045:
                        last_e1_j = j
                if last_e1_j >= 0:
                    age_e1 = (len(sub_e1) - 1) - last_e1_j
                    if age_e1 < c.e1_dipole_cooldown_hours:
                        e1_cooldown = int(c.e1_dipole_cooldown_hours - age_e1)

        # Diagnostic annualized volatility summary at the splice boundary
        g_long_end = float(sqrt_w16 * z_hat[3] + sqrt_w30 * z_hat[4] + sqrt_w91 * z_hat[5])
        if c.enable_capitulation_regime:
            v_long_end = math.exp(2.0 * sig_long * gcap * math.tanh(g_long_end / gcap)) / mean_v_long
            v_frag_end = math.exp(2.0 * c.fragility_vol_scale * max(-2.2, min(2.2, float(z_hat[6]))) - frag_v_bias)
        else:
            v_long_end = math.exp(2.0 * sig_long * g_long_end - 2.0 * (sig_long ** 2))
            v_frag_end = 1.0
        sig_end_ann = math.sqrt(max(float(base_v_arr[-1] * phase_mult_arr[-1]) * v_long_end * v_frag_end * garch_mult, 1e-10)) * math.sqrt(8766.0)
        sig_ph_end_ann = math.sqrt(max(float(base_v_arr[-1] * phase_mult_arr[-1]), 1e-10)) * math.sqrt(8766.0)
        calm_thr_end = math.log(1.0 + c.squeeze_calm_range_vol * sig_ph_end_ann) if c.enable_capitulation_regime else math.log(1.0 + c.squeeze_calm_range_max)

        # Causal macro oscillator velocity v_osc at splice boundary (when epoch-invariant oscillator is active)
        v_osc_inf = 0.0
        if c.enable_epoch_invariant_oscillator and c.enable_capitulation_regime and T >= 168:
            n_v = min(T, 4380)
            h_v = h_end - np.arange(n_v, -1, -1, dtype=np.float64)
            eq_v, _, ep_v, si_v = self.compute_equilibrium_staircase(
                np.maximum(h_v, 0.0), initial_price=staircase_anchor
            )
            leq_v = np.log(eq_v)
            w0_v = math.pi / c.oscillator_half_period_hours
            w0_v_sq = w0_v * w0_v
            zf_v = -math.log(c.b_offset) / math.sqrt(math.pi ** 2 + (math.log(c.b_offset) ** 2))
            dc_v = 1.0 - c.x_star
            d_v = float(log_hist[-n_v - 1]) - float(leq_v[0])
            vv = 0.0
            for tv in range(n_v):
                dx_v = float(si_v[min(int(ep_v[tv]), len(si_v) - 1)])
                u_v = d_v / max(0.30, dx_v)
                ws_v = w0_v_sq / (1.0 + c.oscillator_norm_kappa * (u_v ** 2))
                ge_v = dc_v * zf_v * math.sqrt(ws_v)
                vv = vv - ws_v * d_v - 2.0 * ge_v * vv
                if int(ep_v[tv + 1]) > int(ep_v[tv]):
                    d_v = d_v + vv - float(leq_v[tv + 1] - leq_v[tv])
                else:
                    d_v = d_v + vv
                obs_d = float(log_hist[-n_v + tv]) - float(leq_v[tv + 1])
                d_v += (1.0 / 720.0) * (obs_d - d_v)
            v_osc_inf = vv

        return {
            "initial_price": float(prices[-1]),
            "start_hours_into_cycle": float(h_end),
            "kalman_mean": z_hat,
            "kalman_cov": P,
            "kalman_chol": kalman_chol,
            "sample_posterior": bool(sample_posterior),
            "eps_last": float(eps_prev),
            "delta_osc": float(log_hist[-1] - log_eq_end),
            "v_osc": float(v_osc_inf),
            "v_price": float(v_osc_inf),
            "garch_mult": float(garch_mult),
            "q_hook": 0.0,
            "prev_u": float(prev_u),
            "prev_u_chop": float(prev_u_chop),
            "x_shelf": float(log_hist[-1]),
            "a_chop": float(a_chop),
            "q_run": float(q_run),
            "last_shock_t": int(last_shock_t - T),
            "hist_tail_lp": hist_tail_lp,
            "seq_high_lp": float(seq_high_lp),
            "purge_rem_h": int(purge_rem_h),
            "purge_floor_lp": float(purge_floor_lp),
            "purge_scale": float(purge_scale),
            "casc_cooldown": int(casc_cooldown),
            "sqz_cooldown": int(sqz_cooldown),
            "e1_cooldown": int(e1_cooldown),
            "fresh_drop_state": fresh_drop_state,
            # Human-readable diagnostics at the splice point:
            "inferred_ann_vol_pct": float(100.0 * sig_end_ann),
            "inferred_g_long": float(g_long_end),
            "inferred_fragility_z": float(z_hat[6]),
            "trailing_30d_dd_pct": float(100.0 * (1.0 - math.exp(-trailing_30d_dd))),
            "trailing_30d_range_pct": float(100.0 * (math.exp(trailing_30d_range) - 1.0)),
            "is_calm_30d": bool((len(hist_tail_lp) - 1 >= 168) and (trailing_30d_range <= calm_thr_end)),
        }

    def generate_continuations(
        self,
        history_prices: Sequence[float],
        n_steps: int,
        n_paths: int = 10,
        history_end_hours: Optional[float] = None,
        history_end_utc: Optional[object] = None,
        base_seed: int = 42,
        enable_secular_vol_decay: bool = True,
        base_price: float = 650.0,
        infer_cooldowns: bool = True,
        sample_posterior: bool = True,
        return_stitched: bool = True,
        initial_state: Optional[Dict[str, object]] = None,
    ) -> Dict[str, object]:
        """
        Generates `n_paths` stochastic F4 continuations conditioned on an observed
        historical hourly price tape `history_prices`.

        Infers the latent 7-rung volatility/fragility state, posterior uncertainty,
        GARCH level, local Cartan shock chamber, and 30d drawdown/calm-compression
        state once via `infer_state_from_history(...)`, then rolls out `n_paths`
        independent continuations (each drawing its own posterior initial latent
        state z_T ~ N(z_hat_T, P_T) when `sample_posterior=True`) so the stitched
        trajectories `[history_prices | continuation]` preserve volatility clustering,
        ACF(|r|), Variance Ratios, and tail/drawdown distributions across the seam.

        Args:
            history_prices: 1D sequence of positive hourly historical prices.
            n_steps: Number of future hourly steps to simulate after history_prices[-1].
            n_paths: Number of continuation paths to generate (default 10).
            history_end_hours: Optional hours since Halving 2 for history_prices[-1].
            history_end_utc: Optional ISO-8601 UTC string or datetime for history_prices[-1].
            base_seed: Base random seed; path k uses seed `base_seed + k`.
            enable_secular_vol_decay: Must match historical conditioning regime.
            base_price: Equilibrium staircase anchor (default 650.0 at Halving 2).
            infer_cooldowns: Passed to `infer_state_from_history(...)`.
            sample_posterior: Passed to `infer_state_from_history(...)`.
            return_stitched: If True, includes `stitched_prices` of shape
                `(n_paths, len(history_prices) + n_steps)`.
            initial_state: Optional precomputed dict from `infer_state_from_history(...)`
                to avoid recomputing the Kalman filter across repeated calls.

        Returns:
            Dictionary containing:
              - `condition_state`: inferred Markov state dict at the splice boundary
              - `continuations`: list of `n_paths` full `generate()` output dicts
              - `continuation_prices`: ndarray of shape `(n_paths, n_steps + 1)`
              - `stitched_prices`: ndarray of shape `(n_paths, len(history) + n_steps)`
                (or None if `return_stitched=False`)
        """
        hist_arr = np.asarray(history_prices, dtype=np.float64)
        if initial_state is None:
            cond = self.infer_state_from_history(
                hist_arr,
                history_end_hours=history_end_hours,
                history_end_utc=history_end_utc,
                enable_secular_vol_decay=enable_secular_vol_decay,
                base_price=base_price,
                infer_cooldowns=infer_cooldowns,
                sample_posterior=sample_posterior,
            )
        else:
            cond = initial_state

        p0 = float(cond["initial_price"])
        h0 = float(cond["start_hours_into_cycle"])

        continuations: List[Dict[str, np.ndarray]] = []
        cont_prices = np.empty((n_paths, n_steps + 1), dtype=np.float64)
        stitched_prices = (
            np.empty((n_paths, len(hist_arr) + n_steps), dtype=np.float64)
            if return_stitched
            else None
        )

        for k in range(n_paths):
            out = self.generate(
                n_steps=n_steps,
                initial_price=p0,
                seed=int(base_seed) + k,
                enable_secular_vol_decay=enable_secular_vol_decay,
                hours_into_cycle=h0,
                base_price=base_price,
                initial_state=cond,
            )
            continuations.append(out)
            cp = out["prices"]
            cont_prices[k] = cp
            if stitched_prices is not None:
                stitched_prices[k, : len(hist_arr)] = hist_arr
                stitched_prices[k, len(hist_arr) :] = cp[1:]

        return {
            "condition_state": cond,
            "continuations": continuations,
            "continuation_prices": cont_prices,
            "stitched_prices": stitched_prices,
        }

    @staticmethod
    def aggregate_candlestick_foam(
        open_p: np.ndarray,
        high_p: np.ndarray,
        low_p: np.ndarray,
        close_p: np.ndarray,
        caliber_hours: int,
    ) -> Dict[str, np.ndarray]:
        """
        Aggregates elementary 1-hour oological bubbles (m=90) into higher-caliber
        candlestick foam bubbles (e.g., 4h [m=92], 1d [m=94], 1w [m=97], 1mo [m=99]),
        computing Open (0D Yolk seed), High/Low Wicks (Albumen frustration membrane),
        Close (Shell crystallization at E^4 = I), and Dual Flows (Phi^+, Phi^-).
        """
        n_bars = len(close_p) // caliber_hours
        o_agg = np.empty(n_bars, dtype=np.float64)
        h_agg = np.empty(n_bars, dtype=np.float64)
        l_agg = np.empty(n_bars, dtype=np.float64)
        c_agg = np.empty(n_bars, dtype=np.float64)

        for i in range(n_bars):
            s = i * caliber_hours
            e = s + caliber_hours
            o_agg[i] = open_p[s]
            h_agg[i] = np.max(high_p[s:e])
            l_agg[i] = np.min(low_p[s:e])
            c_agg[i] = close_p[e - 1]

        log_o = np.log(o_agg)
        log_h = np.log(h_agg)
        log_l = np.log(l_agg)
        log_c = np.log(c_agg)

        body_signed = log_c - log_o
        body_abs = np.abs(body_signed)
        total_range = np.maximum(log_h - log_l, 1e-12)
        wick_up = log_h - np.maximum(log_o, log_c)
        wick_dn = np.minimum(log_o, log_c) - log_l
        phi_p = np.maximum(body_signed, 0.0) + 0.5 * (wick_up + wick_dn)
        phi_m = np.maximum(-body_signed, 0.0) + 0.5 * (wick_up + wick_dn)

        return {
            "open": o_agg,
            "high": h_agg,
            "low": l_agg,
            "close": c_agg,
            "body_abs_log": body_abs,
            "total_range_log": total_range,
            "wick_up_log": wick_up,
            "wick_down_log": wick_dn,
            "body_to_range_ratio": body_abs / total_range,
            "wick_to_range_ratio": (wick_up + wick_dn) / total_range,
            "phi_plus": phi_p,
            "phi_minus": phi_m,
        }

    def compute_complex_aggregator_kernel(self, max_depth: int = 4) -> Dict[str, object]:
        """
        Evaluates the Unified Complex Aggregator Kernel A(n) from 292*.tex (Ch. 16 Eq. 16.19),
        298*.tex (Ch. 60 Eq. 60.19), and 265*.tex (Ch. 61 Eq. 61.22):
            A(n) = sum_{k=1}^n (-1)^{k-1} i^{n-k} gamma^{n - k/d} + b
        with zero-free-parameter dual-flow closure constants:
            2*d = alpha^{-1/2},  gamma = d ≈ 5.853119,  b_agg = 0.5 * gamma^{-1/d} ≈ 0.369711,
        and verifies the Dual-Route Convergence Theorem (Koide K_agg = 2/3 <-> x + 1/x = 4).
        """
        alpha_inv = self.config.alpha_inv
        d_agg = 0.5 * math.sqrt(alpha_inv)
        gamma_agg = d_agg
        b_agg = 0.5 * (gamma_agg ** (-1.0 / d_agg))

        A_vals = {}
        A_obs = {}
        for n in range(1, max_depth + 1):
            re_val = b_agg
            im_val = 0.0
            for k in range(1, n + 1):
                sign = (-1.0) ** (k - 1)
                ph = (n - k) % 4
                scale = gamma_agg ** (n - (k / d_agg))
                if ph == 0:
                    re_val += sign * scale
                elif ph == 1:
                    im_val += sign * scale
                elif ph == 2:
                    re_val -= sign * scale
                elif ph == 3:
                    im_val -= sign * scale
            A_vals[n] = complex(re_val, im_val)
            mod = abs(A_vals[n])
            A_obs[n] = mod if n == 1 else (mod ** 2)

        # Dual-Route Koide invariant across open shells n = 1, 2, 3 (Ch. 60 Listing 60.1):
        # K_agg = (|A(1)| + |A(2)|^2 + |A(3)|^2) / (sqrt(|A(1)|) + |A(2)| + |A(3)|)^2 ≈ 2/3
        s1 = math.sqrt(A_obs[1])
        s2 = math.sqrt(A_obs[2])
        s3 = math.sqrt(A_obs[3])
        k_koide = (A_obs[1] + A_obs[2] + A_obs[3]) / ((s1 + s2 + s3) ** 2)

        return {
            "d_agg": d_agg,
            "gamma_agg": gamma_agg,
            "b_agg": b_agg,
            "b_f4": self.config.b_offset,
            "A_complex": A_vals,
            "A_observable": A_obs,
            "koide_K_agg": k_koide,
            "koide_target_2_3": 2.0 / 3.0,
        }

    def simulate_markov_eversion_aggregator(
        self, n_steps_per_cycle: int = 400, n_cycles: int = 2
    ) -> Dict[str, np.ndarray]:
        """
        Directly simulates the 4x4 Markov-Eversion Phase-Population Matrix N(n+1) = M(n) N(n)
        from 262*.tex (Chapter 134.7.4, Theorem 498, Eqs. 134.45–134.47):
            N_k(n+1) = (1 - p_0) N_k(n) + p_0 N_{(k-1) mod 4}(n),   k in {0, 1, 2, 3},
        and proves numerically that:
          1. The 1st-order Complex Aggregator eigenmode
                 Z(n) = sum_{k=0}^3 i^k N_k(n) = [N_0(n) - N_2(n)] + i [N_1(n) - N_3(n)]
             evolves via Z(n+1) = r(p_0) e^{-i theta(p_0)} Z(n).
          2. Eliminating the imaginary dynamic component Im(Z(n)) = N_1(n) - N_3(n) (the net
             Universe-Antiverse flux Phi^+ - Phi^-) produces the EXACT 2nd-order real oscillator
             recurrence delta_{n+1} - 2*r*cos(theta)*delta_n + r^2*delta_{n-1} = 0 for the
             real static projection delta(n) = Re(Z(n)) = N_0(n) - N_2(n)!
        """
        c = self.config
        # Match one-step transition probability p_0 to the vacuum half-offset damping b per half-cycle:
        # In one half-cycle (phase advance pi = n_half * theta), r(p_0)^{n_half} = b_offset.
        n_half = n_steps_per_cycle * c.b_offset
        theta_step = math.pi / n_half
        p0 = math.tan(theta_step) / (1.0 + math.tan(theta_step))
        # Exact damping modulus per step anchored to b_offset per half-cycle:
        r_step = c.b_offset ** (1.0 / n_half)

        total_steps = n_steps_per_cycle * n_cycles
        phi_axis = np.arange(total_steps + 1, dtype=np.float64) / n_steps_per_cycle

        N_pop = np.zeros((4, total_steps + 1), dtype=np.float64)
        delta_complex_proj = np.zeros(total_steps + 1, dtype=np.float64)
        flux_imag_proj = np.zeros(total_steps + 1, dtype=np.float64)
        delta_2nd_order = np.zeros(total_steps + 1, dtype=np.float64)

        for cyc in range(n_cycles):
            s_idx = cyc * n_steps_per_cycle
            amp_init = 1.0 if cyc == 0 else (c.basel_coherence ** cyc)
            # At halving step (n = 0+), price sits at bottom delta(0+) = -amp_init (Phase k=2 opposition)
            N_vec = np.array([0.25 * (1.0 - amp_init), 0.25, 0.25 * (1.0 + amp_init), 0.25], dtype=np.float64)
            Z_val = complex(-amp_init, 0.0)

            # Initialize 2nd-order real difference recurrence with identical initial state
            d_prev = -amp_init
            d_curr = -amp_init * r_step * math.cos(theta_step)

            for step in range(n_steps_per_cycle + 1):
                g_idx = s_idx + step
                if g_idx > total_steps:
                    break
                # 4-phase populations from Theorem 498 Eq. (134.46)
                N_pop[0, g_idx] = 0.25 * (1.0 + 2.0 * Z_val.real)
                N_pop[1, g_idx] = 0.25 * (1.0 + 2.0 * Z_val.imag)
                N_pop[2, g_idx] = 0.25 * (1.0 - 2.0 * Z_val.real)
                N_pop[3, g_idx] = 0.25 * (1.0 - 2.0 * Z_val.imag)

                delta_complex_proj[g_idx] = N_pop[0, g_idx] - N_pop[2, g_idx]
                flux_imag_proj[g_idx] = N_pop[1, g_idx] - N_pop[3, g_idx]

                if step == 0:
                    delta_2nd_order[g_idx] = d_prev
                elif step == 1:
                    delta_2nd_order[g_idx] = d_curr
                else:
                    d_next = 2.0 * r_step * math.cos(theta_step) * d_curr - (r_step ** 2) * d_prev
                    delta_2nd_order[g_idx] = d_next
                    d_prev, d_curr = d_curr, d_next

                # Advance 1st-order complex 4-phase aggregator Z(n+1) = r * e^{-i*theta} * Z(n)
                Z_val = Z_val * r_step * complex(math.cos(theta_step), -math.sin(theta_step))

        return {
            "phi_axis": phi_axis,
            "N_populations": N_pop,
            "delta_from_4phase_aggregator": delta_complex_proj,
            "flux_from_4phase_aggregator": flux_imag_proj,
            "delta_from_2nd_order_ode": delta_2nd_order,
            "max_equiv_error": float(np.max(np.abs(delta_complex_proj - delta_2nd_order))),
            "p0": p0,
            "r_step": r_step,
            "theta_step": theta_step,
        }

    def simulate_subhourly_fast_cascade(
        self,
        total_move_pct: float = -12.0,
        dt_minutes: float = 1.0,
        pre_minutes: int = 30,
        post_minutes: int = 180,
        seed: int = 42,
    ) -> Dict[str, np.ndarray]:
        """
        Simulates the sub-hourly (1-minute resolution) anatomy of a sharp price change:
          - 3/17 (17.65%) immediate Knight-jump price gap at t = 0 (Prop. 767(iii), Eq. 186.16)
          - 14/17 (82.35%) continuous order-book charge drainage with relaxation time
            tau_drain = h_Cox = 12.0 minutes (completing 95% in 36 min, inside the m=90 1h bar)
          - Rozhdestvensky hook / D1 throwback bounce of fraction R_Rayleigh = 16.89% (Eq. 187.4)
            with relaxation time tau_hook = 1 / x*^2 * dt ≈ 38 minutes.
        """
        rng = np.random.default_rng(seed)
        c = self.config
        t_min = np.arange(-pre_minutes, post_minutes + 1, dt_minutes)
        n_pts = len(t_min)
        idx_zero = int(pre_minutes / dt_minutes)

        total_log_move = math.log(1.0 + total_move_pct / 100.0)

        # Background 1-minute microstructure noise scaled from sigma0_hourly / sqrt(60)
        sig_1m = (c.sigma0_hourly * c.triage_1_minus_b) / math.sqrt(60.0)
        bg_noise = rng.standard_t(c.df_f4, size=n_pts) * (sig_1m / math.sqrt(c.x2_leverage))
        bg_noise[idx_zero] = 0.0

        # 1. Naive Instant Jump Model
        log_p_instant = np.zeros(n_pts)
        for i in range(1, n_pts):
            step = bg_noise[i] + (total_log_move if i == idx_zero else 0.0)
            log_p_instant[i] = log_p_instant[i - 1] + step

        # 2. F4 Fast-Not-Instant Order-Book Drainage + Knight-Gap + Rozhdestvensky Hook Model
        log_p_f4 = np.zeros(n_pts)
        climax_log_move = total_log_move / (1.0 - c.rayleigh_hook_ratio * (1.0 - c.x_star))
        hook_total = total_log_move - climax_log_move

        q_drain = 0.0
        q_hook = 0.0
        # Coxeter drainage time tau_drain = h_Cox = 12.0 minutes; hook time = 12.0 * pi ≈ 37.7 minutes
        tau_drain_min = 12.0
        tau_hook_min = 12.0 * math.pi
        rate_drain = 1.0 - math.exp(-dt_minutes / tau_drain_min)
        rate_hook = 1.0 - math.exp(-dt_minutes / tau_hook_min)

        for i in range(1, n_pts):
            if i == idx_zero:
                knight_gap = c.knight_gap_frac * climax_log_move
                q_drain += c.charge_drain_frac * climax_log_move
                step = knight_gap + bg_noise[i]
            else:
                d_step = rate_drain * q_drain
                q_drain -= d_step
                # Trigger D1 hook when charge drainage reaches (1 - x*) = 73.2% completion (at ~22 min)
                if i == idx_zero + int(round(-tau_drain_min * math.log(c.x_star) / dt_minutes)):
                    q_hook += hook_total
                h_step = rate_hook * q_hook
                q_hook -= h_step
                step = d_step + h_step + bg_noise[i]

            log_p_f4[i] = log_p_f4[i - 1] + step

        return {
            "t_minutes": t_min,
            "pct_instant": (np.exp(log_p_instant) - 1.0) * 100.0,
            "pct_f4_fast": (np.exp(log_p_f4) - 1.0) * 100.0,
        }
