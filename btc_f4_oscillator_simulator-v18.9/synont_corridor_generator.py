"""
Strict SYNONT Discrete Protected-Route Corridor Generator for Bitcoin (Prototype v3)
====================================================================================
Non-phenomenological reconstruction strictly following the author's 3-step blueprint
from *The Living Tree of the Zero Universe* (treatise.txt):

  1. Root Aggregators (`298*.tex` Ch. 60, `043*.tex` Ch. 15, `292*.tex` Ch. 16):
     - Dimensionless invariants derived from alpha^-1 = 137 + 4*ln(2)/77:
       x* = 0.267785, b = (1 - x*)/2 = 0.366107, x_2 = 2 + sqrt(3),
       x_1 = 2 - sqrt(3), z_c = sqrt(3) (T_rel = 1/4 = 1/rank(F4)),
       h_Cox = 12 = ord(E) * dim = 4 * 3, q_Basel = 6 / pi^2, skew = 1/13.
     - Exact Global Zero Balance (`292*.tex` Eq. 16.8):
       (a) Macro 12-step Wyckoff-Elliott weights sum strictly to 0;
       (b) Cartan downside leverage skew (|A_23|=2 vs |A_32|=1) is strictly
           zero-balanced via Binomial(K, (1 + 1/13)/2) centered at its exact mean.
     - Zero damped-harmonic-oscillator ODEs, zero postulated S2F dollar equilibrium
       staircase, zero equilibrium tether.

  2. Corridor Assembly from Protected Routes (`205*.tex`, `394*.tex`, `054*.tex`):
     - Binary proton-Compton depth ladder m in {91 .. 103} (binary period
       T_m = 2^(m-90) h, from 2h at m=91 to ~1yr at m=103) plus the hourly
       m = 90 Wick-execution route and the Bitcoin 210,000-block halving route
       at m = 105 = 3*5*7 (Eq. 186.57, g_max(105) = 2 > 1).
     - Exact primality / composite-barrier visibility (Prop. 137, `054*.tex` p.4262):
       prime rungs m in {97, 101, 103} -> V(m) = 1.0 (open resonant channels);
       composite rungs -> V(m) = exp(-omega(m) * beta_bar) (V(105) = 51.69%).
     - Bitcoin halvings enter STRICTLY as discrete 1-bit (Delta C = ln 2)
       phase re-synchronization cuts on the composite m = 105 route.

  3. Emergent Waves, No-Arbitrage Wick Transitions & Geometric Tunneling
     (`262*.tex` Ch. 134, `401*.tex` Ch. 125, `038*.tex` Ch. 136, `054*.tex` §186.1):
     - Macro waves emerge from the 12-step (h_Cox=12) discrete Markov-eversion
       branch ensemble (Thm. 498 + Prop. 765(ii) 5+3 Wyckoff-Elliott sub-waves).
     - By the Topological No-Arbitrage Theorem (`054*.tex` §186.1, Thm. 763),
       persistent multi-rung corridor interference |Z_corridor(t)| governs local
       Lorentzian susceptibility (volatility clustering across 4h..3mo) and
       composite-barrier charge accumulation Q_bar, whereas each hour's price
       change is a zero-mean discrete Wick-rotation branch transition at m = 90
       (plus coherent resonant tunneling discharge when |Z_corridor| >= z_c).
     - Zero GARCH, zero Inverse-Gamma, zero Gaussian log-vol AR(1), zero bolted-on
       cascade/squeeze/impulse modules.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, Optional, Sequence, Tuple, Union

import numpy as np

# Exact mainnet Bitcoin halving timestamps (UTC)
HALVING2_UTC = datetime(2016, 7, 9, 16, 46, 13, tzinfo=timezone.utc)
HALVING3_UTC = datetime(2020, 5, 11, 19, 23, 43, tzinfo=timezone.utc)
HALVING4_UTC = datetime(2024, 4, 20, 0, 9, 27, tzinfo=timezone.utc)
HALVING_MAINNET_UTC = (HALVING2_UTC, HALVING3_UTC, HALVING4_UTC)


def _distinct_prime_factors(n: int) -> int:
    if n < 2:
        return 0
    cnt, d, x = 0, 2, n
    while d * d <= x:
        if x % d == 0:
            cnt += 1
            while x % d == 0:
                x //= d
        d += 1
    if x > 1:
        cnt += 1
    return cnt


def _is_prime(n: int) -> bool:
    if n < 2:
        return False
    d = 2
    while d * d <= n:
        if n % d == 0:
            return False
        d += 1
    return True


@dataclass(frozen=True)
class SynontCorridorConfig:
    # =========================================================================
    # 1. PURE TREATISE INVARIANTS (hard mathematical constants from SYNONT)
    # =========================================================================
    alpha_inv: float = 137.0 + 4.0 * np.log(2.0) / 77.0
    x_star: float = 0.26778532                                    # x* = alpha^(x*)
    b_offset: float = 0.5 * (1.0 - 0.26778532)                   # 0.36610734
    x2_root: float = 2.0 + np.sqrt(3.0)                          # 3.73205081
    x1_root: float = 2.0 - np.sqrt(3.0)                          # 0.26794919
    zc_yield: float = np.sqrt(3.0)                               # 1.73205081 (T_rel = 1/4)
    h_cox: int = 12                                              # ord(E) * dim = 4 * 3
    cartan_skew_a23: float = 1.0 / 13.0                          # (|A_23|-|A_32|)/(h_Cox+1)
    q_basel: float = 6.0 / (np.pi ** 2)                          # 0.60792710 = 1/zeta(2)
    beta_bar: float = 0.22                                       # Prop. 137 composite visibility rate
    n_egregor_branches: int = 95                                 # Dunbar/egregor optimum N_opt ~ 95
    n_f4_roots: int = 48                                         # |Phi(F4)| = 48 branches per route
    f_drain_etf: float = 14.0 / 17.0                             # Eq. 186.16 continuous charge drainage
    f_gap_knight: float = 3.0 / 17.0                             # Eq. 186.16 Knight-jump gap

    # =========================================================================
    # 2. BINARY PROTON-COMPTON LADDER & PROTOCOL CLOCK BOUNDARIES
    # =========================================================================
    m_min: int = 91
    m_max: int = 103
    halving_period_hours: float = 35064.0
    future_halving_period_hours: float = 35000.0
    use_real_halving_times: bool = True
    enable_h4_etf_pre_sync: bool = True

    # =========================================================================
    # 3. DIMENSIONAL SCALE ANCHORS (asset-specific boundary conditions, BTC defaults)
    # =========================================================================
    initial_price: float = 650.0                                 # USD at H2 (2016-07-09)
    sigma0_hourly: float = 0.01065                               # Epoch-0 hourly scale unit
    macro_epoch0_log_gain: float = 2.44                          # Epoch-0 macro net log-gain scale (~$18.1k Ep0 peak, $7.5k end, ~$196k asymp)
    sec_vol_ref: float = 0.0045                                  # Reference secular vol for climax scaling

    # =========================================================================
    # 4. EMPIRICAL INTRADAY & MACRO VOLATILITY COUPLINGS (BTC-calibrated defaults)
    # =========================================================================
    slow_vol_weight: float = 0.40                                # Slow-band (m=100..103) log-vol coupling (controls calm-vs-stress contrast)
    meso_vol_weight: float = 0.35                                # Meso-band (m=96..99) log-vol coupling
    fast_vol_boost: float = 0.0                                  # Legacy multiplicative fast boost (0.0 -> quadrature below)
    fast_quad_boost: float = 19.0                                # Orthogonal-channel Lorentzian intensity excess gain on m=91..95
    fast_quad_z_thr: float = 2.20                                # Rare sharp |Z_fast| threshold (~9% of hrs -> isolated 4-6h bursts)
    fast_quad_cap_frac: float = 0.90                             # Fast-channel amplitude cap as fraction of x2_root (keeps max6h_sig exact)
    wick_yield_blend: float = 0.52                               # Single-hour Wick yield blend (keeps kurt1h & max1h_sig unbiased)
    cartan_asym_gain: float = 0.095                              # Zero-mean Cartan downside/upside asymmetry (|A_23|=2 vs |A_32|=1)
    accum_dwell_k0: float = 0.36610734                           # E^0 Accumulation vacuum dwell rate at k=0 (Treatise b_offset)
    accum_dwell_k11: float = 0.78                                # E^0 Post-Markdown Accumulation Spring exit rate at k=11
    macro_dist_press: float = 0.90                               # E^2 Distribution frustration-membrane transition speed (k=6,7)
    macro_mkdn_press: float = 1.12                               # E^3 Markdown Cartan shedding transition speed (k=8,9,10)
    macro_accum_spring_charge: float = 0.14                      # Post-Markdown k=11 Accumulation Spring weight (exact Eq. 16.8 sum(w)=0)
    macro_markup_weights: Tuple[float, ...] = (0.04, 0.08, 0.22, 0.32, 0.34)  # Accelerating Elliott Wave 1..5 Markup weights (sum = 1.0 -> exact GZB)
    macro_vol_base: float = 0.84                                 # Legacy base vol multiplier (retained for backward compatibility)
    macro_vol_frust_gain: float = 0.36                           # Legacy frust vol gain (retained for backward compatibility)
    macro_vol_accum: float = 0.36610734                          # E^0 Accumulation ground-state volatility multiplier (Treatise b_offset)
    macro_vol_markup: float = 1.12                               # E^1 Markup active expansion volatility multiplier
    macro_vol_dist: float = 1.06                                 # E^2 Distribution frustration-membrane volatility multiplier
    macro_vol_mkdn: float = 1.28                                 # E^3 Markdown active shedding volatility multiplier
    fast_burst_gain: float = 0.0                                 # Directional intraday drift (0.0 = strict No-Arbitrage VR~1.00)
    yield_atten_slope: float = 0.14                              # Super-critical |Z|>z_c local vol expansion slope
    post_shock_reflection: float = 0.10                          # Frustration-membrane lag-1 shock reflection (unbiased VR6h/VR24h)
    gzb_corridor_tau_h: float = 1024.0                           # Slow protected-route corridor memory clock T_100 = 2^10 = 1024h (~42.7d)
    gzb_corridor_gain: float = 0.36610734                        # Global Zero Balance slow-excursion restoring ratio (Treatise b_offset; 0=off)
    post_shock_threshold_sigma: float = 2.4                      # Threshold (in sec_vol) triggering shock memory
    max_hourly_log_return: float = 0.25                          # Safety clip on single-hour log-return

    # =========================================================================
    # 5. COMPOSITE-BARRIER TUNNELING PARAMETERS (401*.tex, BTC-calibrated defaults)
    # =========================================================================
    barrier_slow_weight: float = 0.55                            # Weight on slow band in Z_bar (meso = 1 - w)
    barrier_z_threshold: float = 1.25                            # Z_bar threshold for composite-barrier compression
    barrier_atten_floor: float = 0.60                            # Minimum calm volatility attenuation inside barrier
    barrier_charge_tau_h: float = 220.0                          # Characteristic hours for barrier charge Q_bar buildup
    barrier_len_cap_h: float = 960.0                             # Max barrier memory length L_bar (hours)
    barrier_len_decay: float = 0.992                             # Hourly L_bar decay outside composite barrier
    calm_range_30d_threshold: float = 0.15                       # Trailing 30d range threshold for calm tunneling
    tunnel_min_barrier_h: float = 640.0                          # Min barrier duration L_bar before ballistic escape
    tunnel_min_charge: float = 1.45                              # Min barrier charge Q_bar before ballistic escape
    tunnel_z_excess: float = 0.78                                # Required |Z_all| - z_c excess for upward escape
    tunnel_min_z_im: float = 1.50                                # Required upward phase projection Z_all_im
    tunnel_max_mkdn: float = 0.34                                # Max macro Markdown fraction permitting upward calm breakout
    tunnel_base_gain: float = 0.150                              # Base multiplicative gain on deep-barrier escape
    tunnel_charge_gain: float = 0.028                            # Additional gain per unit stored Q_bar (capped at 2)
    tunnel_max_log_gain: float = 0.25                            # Cap on queued upward tunneling log-gain
    tunnel_decay_div: float = 2.0                                # Upward packet rate = x_star / tunnel_decay_div (punchier legs)
    tunnel_cooldown_h: float = 3600.0                            # Recharge cooldown after calm tunneling escape (hours)
    tunnel_packet_wick_min: float = 0.55                         # Min wick_unit to emit a resonant tunneling packet
    tunnel_packet_wick_hi: float = 1.15                          # High-alignment wick_unit threshold
    tunnel_packet_boost_hi: float = 1.55                         # Packet emission multiplier when strongly aligned
    tunnel_packet_boost_lo: float = 0.85                         # Packet emission multiplier when moderately aligned

    # =========================================================================
    # 6. CARTAN DOWNSIDE CLIMAX & LEVERAGE-PURGE PARAMETERS (Prop. 765, BTC defaults)
    # =========================================================================
    climax_min_dd_log: float = 0.250                             # Min trailing 30d log-drawdown at reference sec_vol_ref (calmer calm years)
    climax_dd_vol_scale: float = 0.85                            # Dimensionless leverage-margin scaling with sv_ratio = sec_vol/sec_ref (L ~ 1/sigma)
    climax_dd_sv_floor: float = 1.05                             # Secular floor on dd_log scaling (prevents future low-vol years like 2028 over-triggering)
    climax_accum_dd_extra: float = 0.68                          # Extra dd_log threshold scaled by E^0 Accumulation (calmer calm years 2019/2023)
    climax_mkdn_dd_relief: float = 0.22                          # Reduced dd_log threshold scaled by E^3 Markdown (trapped underwater leverage)
    climax_stress_z_base: float = 1.32                           # Slow-corridor |Z_slow| onset of multi-leg systemic stress (m=100..103)
    climax_stress_dd_relief: float = 0.085                       # Threshold relief per unit systemic slow-corridor stress (super-critical Z_slow >= z_c)
    climax_markup_stress_wt: float = 0.56                        # Multi-leg contagion weight during E^1 Markup (1.0 in E^2/E^3, 0.0 in E^0 Accumulation)
    climax_stress_size_slope: float = 0.062                      # Per-leg size boost under slow stress (compounded across multi-leg cascades)
    climax_stress_cooldown_h: float = 192.0                      # Inter-leg Wave A -> Wave C spacing (~8d, >120h merge window)
    climax_stress_window_h: float = 480.0                        # Max meso-corridor window (T_99 ~ 20d) for Wave-C to follow Wave-A in same episode
    climax_stress_max_legs: int = 1                              # 1 Wave-A breakdown -> 1 larger Wave-C capitulation leg inside 30d window
    climax_contagion_z_excess: float = 0.08                      # Lower |Z_all| - z_c trigger for Wave-C capitulation leg during fractured stress
    climax_contagion_neg_z_im: float = 0.55                      # Lower downward projection (-Z_all_im) for Wave-C capitulation leg
    climax_contagion_refill_frac: float = 0.22                   # Weak Wave-B dead-cat bounce between Wave A and Wave C (full refill at bottom!)
    climax_leg1_scale: float = 0.74                              # Moderate Wave-A breakdown leg multiplier (leaves bulk of fall for final Wave-C)
    climax_leg2_scale: float = 1.52                              # Escalating Wave-C final capitulation multiplier (concentrated bottom blow-off)
    climax_flash_min_dd_log: float = 0.080                       # Shallow base drawdown for direct super-critical single-stroke capitulation (Mode 1)
    climax_flash_accum_dd_extra: float = 0.28                    # Extra flash drawdown threshold during calm post-purge E^0 Accumulation
    climax_flash_accum_z_extra: float = 0.36                     # Extra flash coherence wall during calm post-purge E^0 Accumulation
    climax_flash_z_excess: float = 1.22                          # Rare extreme |Z_all| - z_c coherence threshold for direct flash capitulation
    climax_flash_neg_z_im: float = 2.14                          # Strong downward phase alignment (-Z_all_im) for direct flash capitulation
    climax_flash_base_drop: float = 0.148                        # Base drop for direct single-stroke capitulation (Mar 2020 / Aug 2024 mode)
    climax_final_decay_div: float = 1.38                         # Brisk 28-46h final-leg capitulation discharge (raises last72 & dn72, guards max6h_sig)
    climax_final_wick_max: float = 0.20                          # Slightly wider Wick alignment gate during final capitulation blow-off
    climax_final_step_cap_sv: float = 4.2                        # Per-hour cap (in sec_vol units) on final-leg packet (concentrates 72h, guards max1h/max6h)
    climax_accum_size_atten: float = 0.54                        # Calm-Accumulation size attenuation when Z_slow is sub-critical
    climax_z_excess: float = 0.78                                # Required |Z_all| - z_c excess for initial downside climax
    climax_min_neg_z_im: float = 1.48                            # Required downward phase projection (-Z_all_im) for initial climax
    climax_base_drop: float = 0.105                              # Base climax log-drop at reference sec_vol_ref (shallower calm dips)
    climax_z_slope: float = 0.098                                # Extra climax log-drop per unit (|Z| - z_c) (keeps max6h_sig realistic)
    climax_mkdn_slope: float = 0.155                             # Extra climax log-drop during macro Markdown
    climax_sv_ratio_floor: float = 0.98                          # Floor on secular-vol scaling ratio (preserves 2026-27 tail without over-boosting 2028)
    climax_sv_ratio_cap: float = 1.15                            # Cap on secular-vol scaling ratio for climax size
    climax_max_drop: float = 0.44                                # Single-event climax log-drop cap (reaches Mar 2020 & Dec 2026 tails)
    climax_queue_cap: float = 0.58                               # Cap on queued downside climax log-drop (multi-leg stress)
    climax_decay_div: float = 1.95                               # Brisk 24-40h Wick-gated climax discharge (initial Wave-A / normal legs)
    climax_packet_wick_max: float = 0.05                         # Max wick_unit to emit a normal downside climax packet
    climax_refill_fraction: float = 0.84                         # Fraction of final capitulation refilled after purge (GZB, raises rebound, lowers lower30)
    climax_refill_cap: float = 0.32                              # Cap on pending leverage-purge refill queue
    climax_refill_decay_div: float = 3.8                         # Wick-gated purge refill rate = x_star / climax_refill_decay_div
    climax_refill_wick_min: float = 0.20                         # Min wick_unit (positive-only!) to emit purge refill packet
    climax_refill_trigger_dn: float = 0.030                      # Start refill once active tunnel_dn falls below this
    climax_purge_calm_amp: float = 0.48                          # Post-purge leverage-exhaustion volatility cooling amplitude
    climax_purge_calm_tau_h: float = 620.0                       # Recovery time constant (hours, ~26d) for post-purge cooling (cuts lower30)
    climax_cooldown_bear_h: float = 1200.0                       # Leverage-rebuild cooldown in Markdown bear (hours)
    climax_cooldown_calm_h: float = 2400.0                       # Leverage-rebuild cooldown outside bear (hours)
    climax_bear_mkdn_threshold: float = 0.24                     # Macro Markdown fraction separating bear/calm cooldown

    # =========================================================================
    # 7. CAUSAL STATE-INFERENCE & POST-CRASH BIFURCATION PARAMETERS (BTC defaults)
    # =========================================================================
    infer_base_vol_mult: float = 1.15                            # Stationary generate() vol ratio to sec_vol
    infer_mad_weight: float = 0.25                               # Robust MAD weight vs. RMS std (1 - w) in band vol
    infer_z_all_cap_normal: float = 2.75                         # Initial |Z_all| cap in normal regimes
    infer_z_all_cap_crash: float = 3.25                          # Initial |Z_all| cap after sharp 72h drops
    infer_crash_r72_threshold: float = -0.12                     # 72h return threshold activating post-crash bifurcation
    infer_exhaust_vol_cool: float = 0.86                         # Post-purge vol cooling on exhaustion branch (not 2nd-leg branch)
    infer_slow_vol_window_h: int = 720                           # Trailing window (30d) matching slow-band m=100..103 clock scale
    infer_cont_prob_base: float = 0.22                           # Base probability of active 2nd liquidation wave
    infer_cont_prob_r24_slope: float = 1.50                      # Extra 2nd-leg probability per -r24 acceleration
    infer_cont_prob_min: float = 0.20                            # Min 2nd-leg continuation probability
    infer_cont_prob_max: float = 0.46                            # Max 2nd-leg continuation probability
    infer_cont_dn_lo: float = 0.35                               # Lower multiplier on excess drop for 2nd-leg wave
    infer_cont_dn_hi: float = 1.25                               # Upper base multiplier on excess drop for 2nd-leg wave
    infer_cont_dn_exp_scale: float = 0.095                       # Geometric-tunneling exponential tail on active 2nd liquidation wave (-25%+ tail)
    infer_cont_dn_offset: float = 0.020                          # Base log-drop offset on active 2nd-leg wave
    infer_cont_dn_cap: float = 0.62                              # Cap on inferred 2nd-leg downside queue
    infer_cont_cooldown_h: float = 168.0                         # Short 7d inter-leg cooldown on active 2nd-leg branch (allows 3rd leg in 7d)
    infer_cont_refill_fraction: float = 0.40                     # Refill fraction queued on inferred 2nd-leg wave
    infer_rebound_lo: float = 0.35                               # Lower multiplier on b_offset*excess_drop for rebound
    infer_rebound_hi: float = 1.75                               # Upper multiplier on b_offset*excess_drop for rebound
    infer_rebound_offset: float = 0.025                          # Base log-gain offset on purge rebound
    infer_rebound_cap: float = 0.26                              # Cap on inferred purge rebound queue
    infer_post_crash_cooldown_h: float = 720.0                   # Post-crash climax cooldown on exhaustion branch (hours)
    infer_bear_window_h: int = 12960                             # Causal 18-month (540d) cycle-high lookback for Bayesian N_macro conditioning
    infer_bear_dd_min: float = 0.35                              # Wide smooth drawdown onset (35% -> 75%) for post-Markdown Bayesian posterior
    infer_bear_dd_span: float = 0.40                             # Wide drawdown ramp width to full posterior weight (at dd >= 75%)
    infer_bear_days_min: float = 180.0                           # Wide smooth duration onset (180d -> 370d) since cycle high
    infer_bear_days_span: float = 190.0                          # Wide maturity ramp width to full posterior weight (at >= 370d)
    infer_bear_min_ep_months: float = 0.0                        # Optional halving-epoch floor (0.0 = disabled; pure price/duration Bayesian gate)
    infer_bear_smooth_power: float = 2.0                         # Smooth quadratic joint Bayesian evidence exponent (eliminates hard cliffs)
    infer_bear_clear_max: float = 0.90                           # Max posterior collapse probability of lagging k=6..10 branches into k=11
    infer_bear_settle_dd_max: float = 0.28                       # Max 30d drawdown for settled post-purge Accumulation (0 during active crash)
    infer_bear_settle_dd_span: float = 0.14                      # Smooth ramp width to full settled weight at dd_30d <= 14%
    infer_bear_settle_r72_min: float = -0.10                     # Min 72h return required before bear crash is considered settled


class SynontCorridorGenerator:
    """
    Strict discrete SYNONT protected-route corridor generator (v3).
    """

    def __init__(
        self,
        config: Optional[SynontCorridorConfig] = None,
        future_halving_times_utc: Optional[Sequence[Union[str, datetime]]] = None,
    ):
        self.cfg = config or SynontCorridorConfig()
        self.future_halving_times_utc = future_halving_times_utc

        # Binary ladder m in {91 .. 103} (2h .. 8192h ~ 1yr)
        self.m_rungs = np.arange(self.cfg.m_min, self.cfg.m_max + 1, dtype=np.int64)
        self.n_rungs = len(self.m_rungs)
        self.T_rungs = (2.0 ** (self.m_rungs - 90)).astype(np.float64)
        self.is_prime = np.array([_is_prime(int(m)) for m in self.m_rungs], dtype=bool)
        self.omega = np.array([_distinct_prime_factors(int(m)) for m in self.m_rungs], dtype=np.int64)
        # Exact Prop. 137 fringe visibility: 1.0 on prime depths (97, 101, 103), exp(-omega*beta_bar) on composite
        self.visibility = np.where(self.is_prime, 1.0, np.exp(-self.omega * self.cfg.beta_bar))

        # Exact binary clock stride per rung: each rung m advances by 1 discrete Thm. 498
        # quarter-turn tick (p_0 = 1 - b = 0.6339 -> 60 deg step, 6 ticks = 1 cycle) every
        # stride_m = max(2, T_m / 4) hours! (Fast: ~1s per 10.5-year path!)
        self.rung_strides = np.array(
            [max(2, int(round(T / 4.0))) for T in self.T_rungs], dtype=np.int64
        )
        p0_th498 = 1.0 - self.cfg.b_offset  # 0.633893 -> exact pi/3 angle
        self.p_rung_tick = np.full(self.n_rungs, p0_th498, dtype=np.float64)
        # m=91 (T=2h) at stride=2 has T=stride -> slightly faster turnover; m=92 (T=4h, stride=2) -> half
        self.p_rung_tick[0] = min(0.85, p0_th498 * 1.25)  # m=91 (2h)
        self.p_rung_tick[1] = p0_th498                    # m=92 (4h)

        # Split corridor into three Treatise bands:
        #   - Intraday / Short band (m = 91..95: 2h .. 32h)
        #   - Meso / Weekly band    (m = 96..99: 64h .. 512h, containing prime m=97 ~ 5.3d!)
        #   - Macro / Seasonal band (m = 100..103: 1024h .. 8192h, containing primes m=101, 103!)
        self.fast_mask = self.m_rungs <= 95
        self.meso_mask = (self.m_rungs >= 96) & (self.m_rungs <= 99)
        self.slow_mask = self.m_rungs >= 100
        w_all = self.visibility.copy()
        self.w_fast = w_all[self.fast_mask] / np.sqrt(np.sum(w_all[self.fast_mask] ** 2))
        self.w_meso = w_all[self.meso_mask] / np.sqrt(np.sum(w_all[self.meso_mask] ** 2))
        self.w_slow = w_all[self.slow_mask] / np.sqrt(np.sum(w_all[self.slow_mask] ** 2))
        self.w_all = w_all / np.sqrt(np.sum(w_all ** 2))

        # Exact Global-Zero-Balance 12-step Wyckoff-Elliott flow vector
        # (Prop. 765(ii) + 292*.tex Eq. 16.8):
        #   - 5 Markup sub-waves (k=1..5) sum strictly to +1.0
        #   - Post-Markdown Accumulation Spring (k=11) carries reflexive refill +w_spring
        #   - 3 Markdown sub-waves (k=8..10) carry -(1 + w_spring)/3 each -> sum(w_dyn_12) == 0 exactly!
        mw = np.asarray(self.cfg.macro_markup_weights, dtype=np.float64)
        mw = mw / np.sum(mw)
        w_sp = float(self.cfg.macro_accum_spring_charge)
        self.w_dyn_12 = np.array(
            [0.0, mw[0], mw[1], mw[2], mw[3], mw[4], 0.0, 0.0, -(1.0 + w_sp) / 3.0, -(1.0 + w_sp) / 3.0, -(1.0 + w_sp) / 3.0, w_sp],
            dtype=np.float64,
        )
        self.press_mult_12 = np.array(
            [
                self.cfg.accum_dwell_k0,
                1.0, 1.0, 1.0, 1.0, 1.0,
                self.cfg.macro_dist_press, self.cfg.macro_dist_press,
                self.cfg.macro_mkdn_press, self.cfg.macro_mkdn_press, self.cfg.macro_mkdn_press,
                self.cfg.accum_dwell_k11,
            ],
            dtype=np.float64,
        )
        self._macro_unit_norm = self._compute_macro_unit_integral()

    def _compute_macro_unit_integral(self) -> float:
        cfg = self.cfg
        H = int(round(cfg.halving_period_hours))
        T_cyc = (1.0 - cfg.x_star) * cfg.halving_period_hours
        lam = (cfg.h_cox / T_cyc) * self.press_mult_12
        N = np.zeros(cfg.h_cox, dtype=np.float64)
        # m = 105 = 4*26 + 1 -> exact phase residue Delta_s(105) = 1 (Markup onset, Eq. 186.57)
        N[1] = 1.0
        acc = 0.0
        for _ in range(H):
            acc += float(np.dot(N, self.w_dyn_12))
            out = lam * N
            N = N - out + np.roll(out, 1)
        return max(acc, 1e-9)

    def get_halving_boundaries_hours(self, min_end_hour: float) -> np.ndarray:
        cfg = self.cfg
        if not cfg.use_real_halving_times:
            n_ep = max(4, int(np.ceil(min_end_hour / cfg.halving_period_hours)) + 2)
            return np.arange(n_ep, dtype=np.float64) * cfg.halving_period_hours

        bounds = [(dt - HALVING2_UTC).total_seconds() / 3600.0 for dt in HALVING_MAINNET_UTC]
        if self.future_halving_times_utc:
            for item in self.future_halving_times_utc:
                dt = (
                    datetime.fromisoformat(item.replace("Z", "+00:00")).astimezone(timezone.utc)
                    if isinstance(item, str)
                    else item.astimezone(timezone.utc)
                )
                h = (dt - HALVING2_UTC).total_seconds() / 3600.0
                if h > bounds[-1] + 1.0:
                    bounds.append(h)
        while bounds[-1] < min_end_hour + cfg.future_halving_period_hours:
            bounds.append(bounds[-1] + cfg.future_halving_period_hours)
        return np.array(bounds, dtype=np.float64)

    def _simulate_rung_series(
        self,
        n_steps: int,
        rng: np.random.Generator,
        init_N: Optional[np.ndarray] = None,
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        K = self.cfg.n_f4_roots  # 48 branches per route
        rms = 1.0 / np.sqrt(2.0 * K)
        n_r = self.n_rungs
        z_stat = np.empty((n_r, n_steps), dtype=np.float64)
        z_dyn = np.empty((n_r, n_steps), dtype=np.float64)
        final_N = np.empty((n_r, 4), dtype=np.int64)
        x_hr = np.arange(n_steps, dtype=np.float64)

        for r in range(n_r):
            stride = int(self.rung_strides[r])
            p_tick = float(self.p_rung_tick[r])
            n_ticks = (n_steps + stride - 1) // stride + 1

            if init_N is not None:
                N0, N1, N2, N3 = int(init_N[r, 0]), int(init_N[r, 1]), int(init_N[r, 2]), int(init_N[r, 3])
            else:
                N0 = N1 = N2 = N3 = K // 4
                for _ in range(12):
                    j0, j1, j2, j3 = rng.binomial([N0, N1, N2, N3], p_tick)
                    N0 = N0 - j0 + j3
                    N1 = N1 - j1 + j0
                    N2 = N2 - j2 + j1
                    N3 = N3 - j3 + j2

            zs_t = np.empty(n_ticks, dtype=np.float64)
            zd_t = np.empty(n_ticks, dtype=np.float64)
            inv_norm = 1.0 / (K * rms)
            # Fast batch-free scalar binomial loop (no np.roll allocation per tick)
            binom = rng.binomial
            for k in range(n_ticks):
                zs_t[k] = (N0 - N2) * inv_norm
                zd_t[k] = (N1 - N3) * inv_norm
                j0 = binom(N0, p_tick)
                j1 = binom(N1, p_tick)
                j2 = binom(N2, p_tick)
                j3 = binom(N3, p_tick)
                N0 = N0 - j0 + j3
                N1 = N1 - j1 + j0
                N2 = N2 - j2 + j1
                N3 = N3 - j3 + j2

            final_N[r] = (N0, N1, N2, N3)
            xp = np.arange(n_ticks, dtype=np.float64) * stride
            z_stat[r] = np.interp(x_hr, xp, zs_t)
            z_dyn[r] = np.interp(x_hr, xp, zd_t)

        return z_stat, z_dyn, final_N

    def _simulate_macro_route(
        self,
        t_hours: np.ndarray,
        bounds: np.ndarray,
        rng: np.random.Generator,
        init_N_macro: Optional[np.ndarray] = None,
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        cfg = self.cfg
        L = cfg.h_cox
        K = cfg.n_egregor_branches
        n_steps = len(t_hours)
        h0 = float(t_hours[0])
        stride = 24
        n_days = (n_steps + stride - 1) // stride + 1

        T_cyc = (1.0 - cfg.x_star) * cfg.halving_period_hours
        p_day = np.clip((L / T_cyc) * stride * self.press_mult_12, 0.0, 0.5)
        eta_sync = 1.0 - cfg.x_star
        h4_hour = float(bounds[2]) if len(bounds) > 2 else 1e12
        etf_win = 2190.0

        if init_N_macro is not None:
            N = np.array(init_N_macro, dtype=np.int64).copy()
        else:
            N = np.zeros(L, dtype=np.int64)
            # Delta_s(105) = 105 mod 4 = 1 (Forward Markup onset at halving cut, Eq. 186.57)
            N[1] = K
            if h0 > 0.0:
                N = self._evolve_macro_burnin(h0, bounds, rng)

        halv_days = {}
        for bh in bounds[1:]:
            if h0 < bh <= h0 + n_steps:
                d_idx = int(round((bh - h0) / stride))
                if 0 <= d_idx < n_days:
                    halv_days[d_idx] = float(bh)

        p_dyn_d = np.empty(n_days, dtype=np.float64)
        accum_d = np.empty(n_days, dtype=np.float64)
        markup_d = np.empty(n_days, dtype=np.float64)
        dist_d = np.empty(n_days, dtype=np.float64)
        mkdn_d = np.empty(n_days, dtype=np.float64)

        for d in range(n_days):
            h_cur = h0 + d * stride
            if cfg.enable_h4_etf_pre_sync and (h4_hour - etf_win <= h_cur < h4_hour):
                p_e = (eta_sync * cfg.f_drain_etf) * (stride / etf_win)
                sm = rng.binomial(N[2:], min(p_e * 2.0, 1.0))
                mv = int(np.sum(sm))
                if mv > 0:
                    N[2:] -= sm
                    N[1] += mv
            if d in halv_days:
                bh = halv_days[d]
                eta_c = (
                    eta_sync * cfg.f_gap_knight
                    if (cfg.enable_h4_etf_pre_sync and abs(bh - h4_hour) < 48.0)
                    else eta_sync
                )
                # Halving cut at m=105 (Delta_s = 1) synchronizes branches into k=1 (Markup onset)
                other_idx = [j for j in range(L) if j != 1]
                sm = rng.binomial(N[other_idx], min(eta_c, 1.0))
                mv = int(np.sum(sm))
                if mv > 0:
                    N[other_idx] -= sm
                    N[1] += mv

            frac = N / float(K)
            p_dyn_d[d] = float(np.dot(frac, self.w_dyn_12))
            accum_d[d] = float(frac[11] + frac[0])
            markup_d[d] = float(np.sum(frac[1:6]))
            dist_d[d] = float(np.sum(frac[6:8]))
            mkdn_d[d] = float(np.sum(frac[8:11]))

            mj = rng.binomial(N, p_day)
            N = N - mj + np.roll(mj, 1)

        xp = np.arange(n_days, dtype=np.float64) * stride
        x_hr = np.arange(n_steps, dtype=np.float64)
        return (
            np.interp(x_hr, xp, p_dyn_d),
            np.interp(x_hr, xp, accum_d),
            np.interp(x_hr, xp, markup_d),
            np.interp(x_hr, xp, dist_d),
            np.interp(x_hr, xp, mkdn_d),
            N,
        )

    def _evolve_macro_burnin(self, target_hours: float, bounds: np.ndarray, rng: np.random.Generator) -> np.ndarray:
        cfg = self.cfg
        L = cfg.h_cox
        K = cfg.n_egregor_branches
        stride = 24
        n_days = max(0, int(round(target_hours / stride)))
        T_cyc = (1.0 - cfg.x_star) * cfg.halving_period_hours
        p_day = np.clip((L / T_cyc) * stride * self.press_mult_12, 0.0, 0.5)
        eta_sync = 1.0 - cfg.x_star
        h4_hour = float(bounds[2]) if len(bounds) > 2 else 1e12
        etf_win = 2190.0
        halv_days = {int(round(bh / stride)): float(bh) for bh in bounds[1:] if 0 < bh <= target_hours}

        N = np.zeros(L, dtype=np.int64)
        N[1] = K
        for d in range(n_days):
            h_cur = d * stride
            if cfg.enable_h4_etf_pre_sync and (h4_hour - etf_win <= h_cur < h4_hour):
                p_e = (eta_sync * cfg.f_drain_etf) * (stride / etf_win)
                sm = rng.binomial(N[2:], min(p_e * 2.0, 1.0))
                mv = int(np.sum(sm))
                if mv > 0:
                    N[2:] -= sm
                    N[1] += mv
            if d in halv_days:
                bh = halv_days[d]
                eta_c = (
                    eta_sync * cfg.f_gap_knight
                    if (cfg.enable_h4_etf_pre_sync and abs(bh - h4_hour) < 48.0)
                    else eta_sync
                )
                # Halving cut at m=105 (Delta_s = 1) synchronizes branches into k=1 (Markup onset)
                other_idx = [j for j in range(L) if j != 1]
                sm = rng.binomial(N[other_idx], min(eta_c, 1.0))
                mv = int(np.sum(sm))
                if mv > 0:
                    N[other_idx] -= sm
                    N[1] += mv
            mj = rng.binomial(N, p_day)
            N = N - mj + np.roll(mj, 1)
        return N

    def generate(
        self,
        n_steps: int = 87600,
        initial_price: Optional[float] = None,
        seed: Optional[int] = 42,
        hours_into_cycle: float = 0.0,
        initial_state: Optional[Dict] = None,
    ) -> Dict[str, np.ndarray]:
        cfg = self.cfg
        rng = np.random.default_rng(seed)
        p0 = float(cfg.initial_price if initial_price is None else initial_price)

        t_hours = hours_into_cycle + np.arange(n_steps, dtype=np.float64)
        bounds = self.get_halving_boundaries_hours(min_end_hour=float(t_hours[-1]) + 100.0)
        ep_arr = np.clip(np.searchsorted(bounds, t_hours, side="right") - 1, 0, len(bounds) - 2)

        # 1. Macro m=105 discrete 12-step Wyckoff-Elliott route
        init_Nm = initial_state.get("N_macro") if initial_state is not None else None
        p_dyn_macro, macro_accum, macro_markup, macro_dist, macro_mkdn, final_Nm = self._simulate_macro_route(
            t_hours, bounds, rng, init_N_macro=init_Nm
        )

        # 2. Protected routes m in {91..103} on their exact discrete binary clocks
        init_Nr = initial_state.get("N_rungs") if initial_state is not None else None
        z_stat_r, z_dyn_r, final_Nr = self._simulate_rung_series(n_steps, rng, init_N=init_Nr)

        # 3. Multi-band corridor complex interference (298*.tex + 075*.tex + 054*.tex):
        Z_fast_re = self.w_fast @ z_stat_r[self.fast_mask]
        Z_fast_im = self.w_fast @ z_dyn_r[self.fast_mask]
        Z_fast_mag = np.hypot(Z_fast_re, Z_fast_im)
        Z_meso_mag = np.hypot(self.w_meso @ z_stat_r[self.meso_mask], self.w_meso @ z_dyn_r[self.meso_mask])
        Z_slow_mag = np.hypot(self.w_slow @ z_stat_r[self.slow_mask], self.w_slow @ z_dyn_r[self.slow_mask])

        Z_all_re = self.w_all @ z_stat_r
        Z_all_im = self.w_all @ z_dyn_r
        Z_all_mag = np.hypot(Z_all_re, Z_all_im)

        # 4. Purely discrete hourly m=90 Wick-rotation transitions (Topological No-Arbitrage):
        #    Exact zero-mean, unit-variance Binomial(48, (1+1/13)/2) -> native negative Cartan skew!
        K_wick = cfg.n_f4_roots
        p_pos_b = 0.5 * (1.0 + cfg.cartan_skew_a23)
        b_up = rng.binomial(K_wick, p_pos_b, size=n_steps).astype(np.float64)
        wick_unit = (b_up - K_wick * p_pos_b) / np.sqrt(K_wick * p_pos_b * (1.0 - p_pos_b))

        # 5. Unified F4 Lorentzian Corridor Susceptibility (054*.tex Thm. 766, 770 & 774):
        #    - Slow prime-anchored band (m=100..103: ~1mo..1yr, primes m=101, 103) carries
        #      complementary triage weight (1 - b = 0.634) -> weekly clustering ACF(|r|, 1w).
        #    - Meso band (m=96..99: 3d..21d, prime m=97) carries vacuum offset b = 0.366 ->
        #      multi-day clustering ACF(|r|, 24h).
        #    - Universal Cartan chamber yield law across BOTH intraday (m=91..95) AND corridor
        #      coherence |Z_all| when |Z| >= z_c = sqrt(3) (T_rel = 1/(1+z^2) <= 1/4 = 1/rank(F4)).
        zc = cfg.zc_yield
        rayleigh_mean = 1.253314  # sqrt(pi/2)
        slow_z_c = np.clip(Z_slow_mag - rayleigh_mean, -1.25, zc)
        meso_z_c = np.clip(Z_meso_mag - rayleigh_mean, -1.25, zc)
        slow_env = np.exp(cfg.slow_vol_weight * slow_z_c)
        meso_env = np.exp(cfg.meso_vol_weight * meso_z_c)

        # Universal Lorentzian AMPLITUDE susceptibility: T_rel(z) = 1/(1+z^2) is intensity/variance
        # retention (Eq. 186.44), so amplitude scales as 1/sqrt(4*T_rel) = sqrt((1 + z^2)/4) above z_c = sqrt(3)!
        # Orthogonal binary-clock protected routes (m=91..95 fast vs m=96..103 meso/slow) superpose in
        # variance/energy quadrature (054*.tex / 394*.tex) -> isolated 4-6% 6h moves in calm regimes with
        # zero VR drift and zero quadratic 6-sigma blowup in hot regimes!
        lorentz_fast = np.where(
            Z_fast_mag > zc,
            np.minimum(0.5 * np.sqrt(1.0 + Z_fast_mag ** 2) * (1.0 + cfg.fast_vol_boost * (Z_fast_mag - zc)), cfg.x2_root),
            1.0,
        )
        lorentz_corr = np.where(Z_all_mag > zc, np.minimum(0.5 * np.sqrt(1.0 + Z_all_mag ** 2), cfg.x2_root), 1.0)
        regime_env = meso_env * slow_env * np.minimum(lorentz_fast * lorentz_corr if cfg.fast_vol_boost > 0.0 else lorentz_corr, cfg.x2_root)
        # Exact Treatise Lorentzian intensity excess above z_c = sqrt(3): Delta_I = (|Z_fast|^2 - z_thr^2) / 4
        # Added in variance/energy quadrature so calm weeks get isolated 4-6% 6h moves with zero VR drift
        # and hot weeks never explode quadratically!
        fast_var_ex = np.maximum((Z_fast_mag ** 2 - cfg.fast_quad_z_thr ** 2) * 0.25, 0.0)
        fast_var = np.minimum(cfg.fast_quad_boost * fast_var_ex, (cfg.fast_quad_cap_frac * cfg.x2_root) ** 2)
        eff_corridor_mult = np.minimum(np.sqrt(regime_env * regime_env + fast_var), cfg.x2_root * 1.45)

        # Single-hour discrete Wick Cartan yield: exact same amplitude law sqrt((1 + w^2)/4) above z_c,
        # with zero-mean Cartan downside/upside asymmetry (|A_23|=2 vs |A_32|=1) analytically centered
        # over Binomial(K_wick, p_pos_b) to preserve exact Global Zero Balance (Eq. 16.8)!
        w_abs = np.abs(wick_unit)
        wy_blend = cfg.wick_yield_blend
        c_asym = cfg.cartan_asym_gain
        w_mult = 1.0 + wy_blend * (np.minimum(0.5 * np.sqrt(1.0 + w_abs ** 2), cfg.x2_root) - 1.0)
        w_asym = np.where(wick_unit < 0.0, 1.0 + c_asym, 1.0 - c_asym)
        wick_raw = np.where(w_abs > zc, wick_unit * w_mult, wick_unit) * w_asym
        ks = np.arange(K_wick + 1, dtype=np.float64)
        from math import lgamma
        lpmf = np.array([lgamma(K_wick + 1) - lgamma(k + 1) - lgamma(K_wick - k + 1)
                         + k * np.log(p_pos_b) + (K_wick - k) * np.log(1.0 - p_pos_b) for k in ks])
        pmf = np.exp(lpmf)
        wk = (ks - K_wick * p_pos_b) / np.sqrt(K_wick * p_pos_b * (1.0 - p_pos_b))
        wk_mult = 1.0 + wy_blend * (np.minimum(0.5 * np.sqrt(1.0 + wk ** 2), cfg.x2_root) - 1.0)
        wk_asym = np.where(wk < 0.0, 1.0 + c_asym, 1.0 - c_asym)
        wk_y = np.where(np.abs(wk) > zc, wk * wk_mult, wk) * wk_asym
        wick_mean_exact = float(np.dot(pmf, wk_y))
        wick_yield = wick_raw - wick_mean_exact

        # Secular Archive volatility contraction (043*.tex + 292*.tex)
        sec_vol = cfg.sigma0_hourly * (
            cfg.x_star + (1.0 - cfg.x_star) * (2.0 ** (-np.maximum(t_hours, 0.0) / cfg.halving_period_hours))
        )
        macro_scale_0 = cfg.macro_epoch0_log_gain / self._macro_unit_norm
        macro_drift = macro_scale_0 * (cfg.q_basel ** ep_arr) * p_dyn_macro
        # Full 4-phase Wyckoff-Elliott activity modulation (E^0 calm ground state -> E^1/E^2/E^3 active)
        macro_vol_mod = (
            cfg.macro_vol_accum * macro_accum
            + cfg.macro_vol_markup * macro_markup
            + cfg.macro_vol_dist * macro_dist
            + cfg.macro_vol_mkdn * macro_mkdn
        )

        # Coherent intraday 4h-8h Cartan yield escape when |Z_fast| > z_c (054*.tex Thm. 774):
        # strictly zero-mean & symmetric unconditionally (Global Zero Balance Eq. 16.8)!
        ex_fast = np.maximum(Z_fast_mag - zc, 0.0)
        fast_dir = np.where(Z_fast_mag > 1e-6, Z_fast_im / np.maximum(Z_fast_mag, 1e-6), 0.0)
        fast_burst = cfg.fast_burst_gain * sec_vol * np.minimum(ex_fast, cfg.x2_root - zc) * fast_dir

        # 6. Composite-Barrier Geometric Tunneling & Edge-Triggered Cartan Leverage Climax
        #    (401*.tex Eq. 125.1 + 038*.tex Eq. 136.31 + 054*.tex Prop. 765 + 292*.tex Eq. 16.8)
        Q_bar = float(initial_state.get("Q_bar", 0.0)) if initial_state is not None else 0.0
        L_bar = float(initial_state.get("L_bar", 0.0)) if initial_state is not None else 0.0
        tunnel_up = float(initial_state.get("tunnel_up", 0.0)) if initial_state is not None else 0.0
        tunnel_dn = float(initial_state.get("tunnel_dn", 0.0)) if initial_state is not None else 0.0
        if initial_state is not None and "tunnel_flux" in initial_state and tunnel_up == 0.0 and tunnel_dn == 0.0:
            tf0 = float(initial_state["tunnel_flux"]) * sec_vol[0] * cfg.x2_root
            if tf0 >= 0.0:
                tunnel_up = tf0
            else:
                tunnel_dn = -tf0
        purge_cool = float(initial_state.get("purge_cool", 0.0)) if initial_state is not None else 0.0
        purge_calm = float(initial_state.get("purge_calm", 0.0)) if initial_state is not None else 0.0
        tunnel_cool = float(initial_state.get("tunnel_cool", 0.0)) if initial_state is not None else 0.0
        pending_refill = float(initial_state.get("pending_refill", 0.0)) if initial_state is not None else 0.0
        init_dd_log = float(initial_state.get("trailing_dd_log", 0.0)) if initial_state is not None else 0.0
        init_rng_log = float(initial_state.get("trailing_rng_log", 0.25)) if initial_state is not None else 0.25
        gzb_excursion = float(initial_state.get("gzb_excursion", 0.0)) if initial_state is not None else 0.0
        gzb_alpha = 1.0 / max(cfg.gzb_corridor_tau_h, 1.0)
        gzb_gamma = cfg.gzb_corridor_gain * gzb_alpha
        gzb_keep = max(0.0, 1.0 - gzb_alpha)
        prev_shock = 0.0

        log_returns = np.empty(n_steps, dtype=np.float64)
        barrier_charge_out = np.empty(n_steps, dtype=np.float64)
        b_off = cfg.b_offset
        x_st = cfg.x_star
        x2_r = cfg.x2_root
        inv_bar_tau = 1.0 / (24.0 * cfg.h_cox)
        t_decay_up = x_st / cfg.tunnel_decay_div
        t_decay_dn = x_st / cfg.climax_decay_div
        t_decay_dn_final = x_st / cfg.climax_final_decay_div
        t_decay_ref = x_st / cfg.climax_refill_decay_div
        sec_ref = cfg.sec_vol_ref
        calm_rng_thr = float(np.log1p(cfg.calm_range_30d_threshold))
        bar_z_thr = cfg.barrier_z_threshold
        bar_att_fl = cfg.barrier_atten_floor
        bar_att_sp = 1.0 - bar_att_fl
        bar_q_rate = b_off / cfg.barrier_charge_tau_h
        bar_len_cap = cfg.barrier_len_cap_h
        bar_len_dec = cfg.barrier_len_decay
        yld_slope = cfg.yield_atten_slope
        refl_c = cfg.post_shock_reflection
        shock_thr = cfg.post_shock_threshold_sigma
        max_hr_ret = cfg.max_hourly_log_return
        tun_min_l = cfg.tunnel_min_barrier_h
        tun_min_q = cfg.tunnel_min_charge
        tun_z_thr = zc + cfg.tunnel_z_excess
        tun_im_min = cfg.tunnel_min_z_im
        tun_max_mk = cfg.tunnel_max_mkdn
        tun_base = cfg.tunnel_base_gain
        tun_q_gain = cfg.tunnel_charge_gain
        tun_cap = cfg.tunnel_max_log_gain
        tun_cool_h = cfg.tunnel_cooldown_h
        pkt_w_min = cfg.tunnel_packet_wick_min
        pkt_w_hi = cfg.tunnel_packet_wick_hi
        pkt_b_hi = cfg.tunnel_packet_boost_hi
        pkt_b_lo = cfg.tunnel_packet_boost_lo
        clx_dd_min = cfg.climax_min_dd_log
        clx_dd_vsc = cfg.climax_dd_vol_scale
        clx_dd_sv_fl = cfg.climax_dd_sv_floor
        clx_acc_dd = cfg.climax_accum_dd_extra
        clx_mk_rel = cfg.climax_mkdn_dd_relief
        clx_st_z0 = cfg.climax_stress_z_base
        clx_st_span = max(zc - clx_st_z0, 0.10)
        clx_st_rel = cfg.climax_stress_dd_relief
        clx_mk_st_wt = cfg.climax_markup_stress_wt
        clx_st_sl = cfg.climax_stress_size_slope
        clx_st_cool = cfg.climax_stress_cooldown_h
        clx_st_win = cfg.climax_stress_window_h
        clx_st_max_legs = cfg.climax_stress_max_legs
        clx_ctg_z_thr = zc + cfg.climax_contagion_z_excess
        clx_ctg_neg_im = -cfg.climax_contagion_neg_z_im
        clx_ctg_ref = cfg.climax_contagion_refill_frac
        clx_leg1_sc = cfg.climax_leg1_scale
        clx_leg2_sc = cfg.climax_leg2_scale
        clx_fl_dd = cfg.climax_flash_min_dd_log
        clx_fl_acc_dd = cfg.climax_flash_accum_dd_extra
        clx_fl_acc_z = cfg.climax_flash_accum_z_extra
        clx_fl_z_thr = zc + cfg.climax_flash_z_excess
        clx_fl_neg_im = -cfg.climax_flash_neg_z_im
        clx_fl_base = cfg.climax_flash_base_drop
        clx_fin_w_max = cfg.climax_final_wick_max
        clx_fin_cap_sv = cfg.climax_final_step_cap_sv
        clx_acc_att = cfg.climax_accum_size_atten
        stress_legs_used = 0
        stress_leg_age = 0.0
        climax_is_final = False
        clx_z_thr = zc + cfg.climax_z_excess
        clx_neg_im = -cfg.climax_min_neg_z_im
        clx_base = cfg.climax_base_drop
        clx_z_sl = cfg.climax_z_slope
        clx_mk_sl = cfg.climax_mkdn_slope
        clx_sv_fl = cfg.climax_sv_ratio_floor
        clx_sv_cap = cfg.climax_sv_ratio_cap
        clx_max = cfg.climax_max_drop
        clx_q_cap = cfg.climax_queue_cap
        clx_ref_fr = cfg.climax_refill_fraction
        clx_ref_cap = cfg.climax_refill_cap
        clx_ref_trig = cfg.climax_refill_trigger_dn
        clx_ref_w_min = cfg.climax_refill_wick_min
        clx_calm_amp = cfg.climax_purge_calm_amp
        clx_calm_dec = float(np.exp(-1.0 / max(cfg.climax_purge_calm_tau_h, 1.0)))
        clx_cool_bear = cfg.climax_cooldown_bear_h
        clx_cool_calm = cfg.climax_cooldown_calm_h
        clx_bear_thr = cfg.climax_bear_mkdn_threshold
        clx_w_max = cfg.climax_packet_wick_max

        # Causal 30-day rolling log-price peak & trough (30 daily buckets -> O(1) per hour!)
        cur_lp = 0.0
        day_max = np.full(30, init_dd_log, dtype=np.float64)
        day_min = np.full(30, init_dd_log - init_rng_log, dtype=np.float64)
        cur_day_max = 0.0
        cur_day_min = 0.0
        roll_peak = init_dd_log
        roll_trough = init_dd_log - init_rng_log
        day_ptr = 0
        # Meso+slow barrier envelope (not disrupted by 2h fast ticks!)
        Z_bar = cfg.barrier_slow_weight * Z_slow_mag + (1.0 - cfg.barrier_slow_weight) * Z_meso_mag

        base_vol = sec_vol * macro_vol_mod * eff_corridor_mult
        for t in range(n_steps):
            zm = Z_all_mag[t]
            zb = Z_bar[t]
            dd_log = max(0.0, roll_peak - cur_lp)
            rng_log = max(0.0, roll_peak - roll_trough)
            sv_ratio = sec_vol[t] / sec_ref
            if purge_cool > 0.0:
                purge_cool -= 1.0
            if purge_calm > 1e-4:
                purge_calm *= clx_calm_dec
            if tunnel_cool > 0.0:
                tunnel_cool -= 1.0

            # Composite-barrier calm compression (governed by slow+meso barrier Z_bar, 401*.tex)
            if zb < bar_z_thr:
                L_bar = min(L_bar + 1.0, bar_len_cap)
                atten = bar_att_fl + bar_att_sp * np.exp(-L_bar * inv_bar_tau)
                Q_bar = min(Q_bar + (bar_z_thr - zb) * bar_q_rate, x2_r)
            else:
                L_bar *= bar_len_dec
                atten = 1.0 + (yld_slope * (zm - zc) if zm > zc else 0.0)

            chop_refl = -refl_c * prev_shock if zm >= zc else 0.0

            # Edge-triggered Event A: Upward ballistic tunneling escape out of a genuinely deep
            # compressed calm composite barrier (401*.tex Ch. 125; suppressed during active Markdown)
            if (
                tunnel_cool <= 0.0
                and macro_mkdn[t] < tun_max_mk
                and rng_log < calm_rng_thr
                and L_bar >= tun_min_l
                and Q_bar >= tun_min_q
                and zm >= tun_z_thr
                and Z_all_im[t] > tun_im_min
            ):
                target_up = float(np.log1p(tun_base + tun_q_gain * min(Q_bar, 2.0)))
                tunnel_up = min(tunnel_up + target_up, tun_cap)
                Q_bar = 0.0
                L_bar = 0.0
                tunnel_cool = tun_cool_h

            # Edge-triggered Event B: Downside Cartan leverage climax (054*.tex Prop. 765)
            # Two physical capitulation modes from the same Cartan yield chamber:
            #   Mode 1 (Direct Super-Critical Flash): extreme corridor phase-locking (|Z_all| >= clx_fl_z_thr)
            #     breaks directly from a shallow drawdown -> single-stroke 24-48h capitulation (high last72).
            #   Mode 2 (Multi-Leg Stressed Wave-A -> Wave-B -> Wave-C): slow-corridor stress weighted by
            #     E^2/E^3 leverage overhang (macro_dist + macro_mkdn + clx_mk_st_wt * macro_markup) creates a
            #     moderate Wave-A breakdown followed inside the meso window (~8-20d) by a concentrated Wave-C blow-off.
            elif purge_cool <= 0.0:
                if stress_legs_used > 0:
                    stress_leg_age += 1.0
                    if stress_leg_age > clx_st_win:
                        stress_legs_used = 0
                        stress_leg_age = 0.0
                macro_st_wt = macro_dist[t] + macro_mkdn[t] + clx_mk_st_wt * macro_markup[t]
                stress_raw = min(max((Z_slow_mag[t] - clx_st_z0) / clx_st_span, 0.0), 1.8)
                stress_eff = stress_raw * macro_st_wt
                is_flash_cap = (
                    stress_legs_used == 0
                    and dd_log >= clx_fl_dd + clx_fl_acc_dd * macro_accum[t]
                    and zm >= clx_fl_z_thr + clx_fl_acc_z * macro_accum[t]
                    and Z_all_im[t] < clx_fl_neg_im
                )
                is_std_climax = (
                    dd_log >= (
                        0.13
                        if stress_legs_used > 0
                        else max(
                            0.10,
                            clx_dd_min * min(max(1.0 + clx_dd_vsc * (sv_ratio - 1.0), clx_dd_sv_fl), 1.85)
                            + clx_acc_dd * macro_accum[t]
                            - clx_mk_rel * macro_mkdn[t]
                            - clx_st_rel * min(stress_eff, 1.6),
                        )
                    )
                    and zm >= (clx_ctg_z_thr if stress_legs_used > 0 else clx_z_thr)
                    and Z_all_im[t] < (clx_ctg_neg_im if stress_legs_used > 0 else clx_neg_im)
                )
                if is_flash_cap or is_std_climax:
                    calm_wt = max(0.0, 1.0 - stress_eff)
                    acc_scale = max(0.35, 1.0 - clx_acc_att * macro_accum[t] * calm_wt)
                    sv_eff = min(max(sv_ratio, clx_sv_fl), clx_sv_cap)
                    if is_flash_cap:
                        # Mode 1: Direct single-stroke super-critical capitulation (concentrated in 24-48h!)
                        z_eff = min(max(zm - zc, 0.0), 1.8)
                        climax_drop = min(
                            (
                                clx_fl_base
                                + clx_z_sl * z_eff
                                + clx_mk_sl * macro_mkdn[t]
                                + clx_st_sl * stress_eff
                            ) * sv_eff * acc_scale,
                            clx_max,
                        )
                        tunnel_dn = min(tunnel_dn + climax_drop, clx_q_cap)
                        pending_refill = min(pending_refill + clx_ref_fr * climax_drop, clx_ref_cap)
                        purge_cool = clx_cool_bear if macro_mkdn[t] > clx_bear_thr else clx_cool_calm
                        stress_legs_used = 0
                        stress_leg_age = 0.0
                        climax_is_final = True
                    else:
                        is_stressed_entry = (
                            (stress_eff >= 0.35 or (macro_mkdn[t] > 0.20 and stress_raw >= 0.22))
                            and stress_legs_used < clx_st_max_legs
                        )
                        if stress_legs_used > 0:
                            # Escalating Wave-C final capitulation blow-off (concentrated in 24-48h!)
                            leg_mult = clx_leg2_sc
                            z_eff = max(zm - zc, 0.75)
                        elif is_stressed_entry:
                            # Initial Wave-A breakdown leg (moderate, followed 8-20d later by Wave-C)
                            leg_mult = clx_leg1_sc
                            z_eff = min(max(zm - zc, 0.0), 1.6)
                        else:
                            leg_mult = 1.0
                            z_eff = min(max(zm - zc, 0.0), 1.6)
                        climax_drop = min(
                            (
                                clx_base
                                + clx_z_sl * min(z_eff, 1.6)
                                + clx_mk_sl * macro_mkdn[t]
                                + clx_st_sl * stress_eff
                            ) * sv_eff * acc_scale * leg_mult,
                            clx_max,
                        )
                        tunnel_dn = min(tunnel_dn + climax_drop, clx_q_cap)
                        if is_stressed_entry:
                            pending_refill = min(pending_refill + clx_ctg_ref * climax_drop, clx_ref_cap)
                            purge_cool = clx_st_cool
                            stress_legs_used += 1
                            stress_leg_age = 0.0
                            climax_is_final = False
                        else:
                            pending_refill = min(pending_refill + clx_ref_fr * climax_drop, clx_ref_cap)
                            purge_cool = clx_cool_bear if macro_mkdn[t] > clx_bear_thr else clx_cool_calm
                            climax_is_final = (stress_legs_used > 0)
                            stress_legs_used = 0
                            stress_leg_age = 0.0
            elif stress_legs_used > 0:
                stress_leg_age += 1.0
                if stress_leg_age > clx_st_win:
                    stress_legs_used = 0
                    stress_leg_age = 0.0

            # Advance ballistic upward tunneling, downside climax & purge refill ONLY in Wick-aligned
            # discrete wave-packets (zero smooth consecutive-hour drift -> preserves strict VR~1.00!)
            if tunnel_up > 1e-4 and wick_unit[t] > pkt_w_min:
                step_up = min(tunnel_up, tunnel_up * t_decay_up * (pkt_b_hi if wick_unit[t] > pkt_w_hi else pkt_b_lo))
                tunnel_up = max(0.0, tunnel_up - step_up)
            else:
                step_up = 0.0
            w_dn_gate = clx_fin_w_max if climax_is_final else clx_w_max
            if tunnel_dn > 1e-4 and wick_unit[t] < w_dn_gate:
                if climax_is_final:
                    raw_dn = tunnel_dn * t_decay_dn_final * (1.35 if wick_unit[t] < -0.65 else 0.95)
                    step_dn = min(tunnel_dn, raw_dn, clx_fin_cap_sv * sec_vol[t])
                else:
                    step_dn = min(tunnel_dn, tunnel_dn * t_decay_dn * (1.45 if wick_unit[t] < -0.75 else 0.90))
                tunnel_dn = max(0.0, tunnel_dn - step_dn)
                if tunnel_dn < clx_ref_trig:
                    # Full post-purge cooling once stressed multi-leg or flash capitulation finishes
                    if stress_legs_used == 0 or Z_slow_mag[t] < zc:
                        purge_calm = max(purge_calm, clx_calm_amp)
                    else:
                        purge_calm = max(purge_calm, 0.35 * clx_calm_amp)
                    if tunnel_dn <= 1e-4:
                        climax_is_final = False
            else:
                step_dn = 0.0
            if stress_legs_used > 0 and Z_slow_mag[t] < clx_st_z0 and dd_log < 0.13:
                stress_legs_used = 0
                stress_leg_age = 0.0

            step_ref = 0.0
            if pending_refill > 1e-4 and tunnel_dn < clx_ref_trig and wick_unit[t] > clx_ref_w_min:
                step_ref = min(pending_refill, pending_refill * t_decay_ref * (1.35 if wick_unit[t] > 0.85 else 0.90))
                pending_refill = max(0.0, pending_refill - step_ref)

            # Post-purge leverage exhaustion cools volatility symmetrically (exact zero mean!)
            # while temporarily neutralizing forced-liquidation Markdown drift (< 0)
            wy_t = wick_yield[t]
            if purge_calm > 1e-4:
                cool_mult = 1.0 - purge_calm
                md_t = macro_drift[t] * (1.0 - purge_calm) if macro_drift[t] < 0.0 else macro_drift[t]
            else:
                cool_mult = 1.0
                md_t = macro_drift[t]

            core_move = base_vol[t] * atten * cool_mult * wy_t
            gzb_rest = -gzb_gamma * gzb_excursion if gzb_gamma > 0.0 else 0.0
            stoch_t = core_move + fast_burst[t] + step_up + step_ref - step_dn + chop_refl + gzb_rest
            r_t = md_t + stoch_t
            if r_t < -max_hr_ret:
                r_t = -max_hr_ret
            elif r_t > max_hr_ret:
                r_t = max_hr_ret
            if gzb_gamma > 0.0:
                gzb_excursion = gzb_keep * gzb_excursion + (r_t - md_t)
            log_returns[t] = r_t
            barrier_charge_out[t] = Q_bar
            prev_shock = core_move if abs(core_move) > shock_thr * sec_vol[t] else 0.4 * prev_shock

            # Update causal 30-day rolling log-price peak & trough
            cur_lp += r_t
            if cur_lp > cur_day_max:
                cur_day_max = cur_lp
            if cur_lp < cur_day_min:
                cur_day_min = cur_lp
            if cur_lp > roll_peak:
                roll_peak = cur_lp
            if cur_lp < roll_trough:
                roll_trough = cur_lp
            if (t + 1) % 24 == 0:
                day_max[day_ptr] = cur_day_max
                day_min[day_ptr] = cur_day_min
                day_ptr = (day_ptr + 1) % 30
                cur_day_max = cur_lp
                cur_day_min = cur_lp
                roll_peak = max(float(day_max.max()), cur_lp)
                roll_trough = min(float(day_min.min()), cur_lp)

        prices = np.empty(n_steps + 1, dtype=np.float64)
        prices[0] = p0
        prices[1:] = p0 * np.exp(np.cumsum(log_returns))

        return {
            "prices": prices,
            "log_returns": log_returns,
            "macro_flow": p_dyn_macro,
            "corridor_coherence": Z_all_mag,
            "meso_coherence": Z_meso_mag,
            "slow_coherence": Z_slow_mag,
            "barrier_charge": barrier_charge_out,
            "final_state": {
                "N_macro": final_Nm.copy(),
                "N_rungs": final_Nr.copy(),
                "Q_bar": Q_bar,
                "L_bar": L_bar,
                "tunnel_up": tunnel_up,
                "tunnel_dn": tunnel_dn,
                "pending_refill": pending_refill,
                "purge_cool": purge_cool,
                "purge_calm": purge_calm,
                "tunnel_cool": tunnel_cool,
                "trailing_dd_log": max(0.0, roll_peak - cur_lp),
                "trailing_rng_log": max(0.0, roll_peak - roll_trough),
                "gzb_excursion": gzb_excursion,
                "end_hours_into_cycle": float(hours_into_cycle + n_steps),
                "final_price": float(prices[-1]),
            },
        }

    def infer_state_from_history(
        self,
        history_prices: Sequence[float],
        history_end_utc: Union[str, datetime],
        seed: int = 0,
    ) -> Dict:
        """
        Causally infers the discrete SYNONT corridor state (macro 12-step phase
        ensemble + band-normalized 13-rung ensembles + barrier charge Q_bar +
        post-cascade reflexive tunnel_flux) strictly from past hourly prices.

        Band-normalized posterior initialization ensures |Z_fast|, |Z_meso|,
        |Z_slow|, and |Z_all| match the actual trailing realized volatility in
        each band (avoiding sqrt(N_rungs) coherent phase-alignment blowup right
        after sharp crashes).
        """
        cfg = self.cfg
        p = np.asarray(history_prices, dtype=np.float64)
        dt_end = (
            datetime.fromisoformat(history_end_utc.replace("Z", "+00:00")).astimezone(timezone.utc)
            if isinstance(history_end_utc, str)
            else history_end_utc.astimezone(timezone.utc)
        )
        h_end = (dt_end - HALVING2_UTC).total_seconds() / 3600.0
        bounds = self.get_halving_boundaries_hours(min_end_hour=h_end + 100.0)
        rng = np.random.default_rng(seed)

        N_macro = self._evolve_macro_burnin(max(0.0, h_end), bounds, rng)

        lp = np.log(np.maximum(p, 1e-12))
        lr = np.diff(lp)
        tail_30d = p[-min(len(p), 720):]
        rng_30d = float(tail_30d.max() / max(tail_30d.min(), 1e-12) - 1.0)
        rng_30d_log = float(max(0.0, np.log(max(tail_30d.max(), 1e-12) / max(tail_30d.min(), 1e-12))))
        dd_30d = float(1.0 - p[-1] / max(tail_30d.max(), 1e-12))
        dd_30d_log = float(max(0.0, np.log(max(tail_30d.max(), 1e-12) / max(p[-1], 1e-12))))
        r72_now = float(np.exp(lp[-1] - lp[-73]) - 1.0) if len(lp) >= 73 else 0.0
        r24_now = float(np.exp(lp[-1] - lp[-25]) - 1.0) if len(lp) >= 25 else 0.0

        # Strictly causal Bayesian conditioning of macro phase ensemble N_macro on the realized
        # causal Archive (188*.tex): if the observed tape has already completed a deep, mature
        # bear drawdown (dd_cyc >= 45% over >= 240d since trailing 18m high, past month 25 of
        # the halving epoch) AND active 30d liquidation shedding has settled (not mid-crash!),
        # collapse lagging Distribution/Markdown branches (k=6..10) forward into k=11. Zero lookahead!
        if cfg.infer_bear_clear_max > 0.0 and len(p) >= 24 * 180 and r72_now > cfg.infer_bear_settle_r72_min:
            w_settle = float(
                np.clip(
                    (cfg.infer_bear_settle_dd_max - dd_30d) / max(cfg.infer_bear_settle_dd_span, 1e-6),
                    0.0,
                    1.0,
                )
            )
            if w_settle > 0.0:
                win_cyc = p[-min(len(p), cfg.infer_bear_window_h):]
                hi_idx = int(np.argmax(win_cyc))
                hi_px = float(win_cyc[hi_idx])
                dd_cyc = 1.0 - float(p[-1]) / max(hi_px, 1e-12)
                days_since_hi = (len(win_cyc) - 1 - hi_idx) / 24.0
                ep_now = int(np.clip(np.searchsorted(bounds, max(0.0, h_end), side="right") - 1, 0, len(bounds) - 2))
                mo_ep = (max(0.0, h_end) - float(bounds[ep_now])) / (24.0 * 30.4375)
                if (
                    dd_cyc > cfg.infer_bear_dd_min
                    and days_since_hi > cfg.infer_bear_days_min
                    and (cfg.infer_bear_min_ep_months <= 0.0 or mo_ep >= cfg.infer_bear_min_ep_months)
                ):
                    w_dd = float(np.clip((dd_cyc - cfg.infer_bear_dd_min) / max(cfg.infer_bear_dd_span, 1e-6), 0.0, 1.0))
                    w_dt = float(np.clip((days_since_hi - cfg.infer_bear_days_min) / max(cfg.infer_bear_days_span, 1e-6), 0.0, 1.0))
                    pwr = max(float(cfg.infer_bear_smooth_power), 0.5)
                    p_clear = cfg.infer_bear_clear_max * ((w_dd * w_dt) ** pwr) * w_settle
                    if p_clear > 0.0:
                        mv = rng.binomial(N_macro[6:11], min(p_clear, 1.0))
                        tot_mv = int(np.sum(mv))
                        if tot_mv > 0:
                            N_macro[6:11] -= mv
                            N_macro[11] += tot_mv

        sec_end = cfg.sigma0_hourly * (
            cfg.x_star + (1.0 - cfg.x_star) * (2.0 ** (-max(h_end, 0.0) / cfg.halving_period_hours))
        )
        # Stationary equilibrium volatility scale in generate()
        base_hr_vol = max(cfg.infer_base_vol_mult * sec_end, 1e-9)

        def _band_vol(arr: np.ndarray) -> float:
            if len(arr) < 4:
                return base_hr_vol
            # Blend RMS std (sensitive to fresh 24h-72h crashes) with MAD-robust scale
            mad_sig = 1.4826 * float(np.median(np.abs(arr - np.median(arr))))
            std_sig = float(np.std(arr))
            w_mad = cfg.infer_mad_weight
            return max(w_mad * mad_sig + (1.0 - w_mad) * std_sig, 0.30 * base_hr_vol)

        # Match band observation windows directly to fast (24h), meso (72h crash scale), slow (30d)
        v_fast = _band_vol(lr[-min(len(lr), 24):]) / base_hr_vol
        v_meso = _band_vol(lr[-min(len(lr), 72):]) / base_hr_vol
        v_slow = _band_vol(lr[-min(len(lr), cfg.infer_slow_vol_window_h):]) / base_hr_vol

        # Exact un-damped inverse of generate()'s slow_env / meso_env / lorentz_fast calibration
        rayleigh_mean = 1.253314
        v_slow_eff = float(np.clip(v_slow, 0.50, 2.8))
        v_meso_eff = float(np.clip(v_meso, 0.50, 2.8))
        v_fast_eff = float(np.clip(v_fast, 0.55, 2.6))

        tgt_slow = float(np.clip(rayleigh_mean + np.log(v_slow_eff) / max(cfg.slow_vol_weight, 0.1), 0.35, 2.85))
        tgt_meso = float(np.clip(rayleigh_mean + np.log(v_meso_eff) / max(cfg.meso_vol_weight, 0.1), 0.35, 2.85))
        tgt_fast = float(np.clip(rayleigh_mean * v_fast_eff, 0.40, 2.65))

        K_rung = cfg.n_f4_roots
        rms = 1.0 / np.sqrt(2.0 * K_rung)
        z_stat_init = np.zeros(self.n_rungs, dtype=np.float64)
        z_dyn_init = np.zeros(self.n_rungs, dtype=np.float64)

        # Sample independent random phases per rung within each band, then normalize exact
        # band vector norm |w_B @ z_B| to target_Z_B (zero sqrt(N_rungs) over-alignment!)
        for mask, weights, tgt in [
            (self.fast_mask, self.w_fast, tgt_fast),
            (self.meso_mask, self.w_meso, tgt_meso),
            (self.slow_mask, self.w_slow, tgt_slow),
        ]:
            idxs = np.where(mask)[0]
            re = rng.normal(0.0, 1.0, size=len(idxs))
            im = rng.normal(0.0, 1.0, size=len(idxs))
            cur_mag = float(np.hypot(weights @ re, weights @ im))
            scale = tgt / max(cur_mag, 1e-6)
            z_stat_init[idxs] = np.clip(re * scale, -3.2, 3.2)
            z_dyn_init[idxs] = np.clip(im * scale, -3.2, 3.2)

        # Guard combined corridor coherence |Z_all| at physical post-crash bound
        z_all_cap = cfg.infer_z_all_cap_crash if r72_now <= cfg.infer_crash_r72_threshold else cfg.infer_z_all_cap_normal
        z_all_mag0 = float(np.hypot(self.w_all @ z_stat_init, self.w_all @ z_dyn_init))
        if z_all_mag0 > z_all_cap:
            shrink = z_all_cap / z_all_mag0
            z_stat_init *= shrink
            z_dyn_init *= shrink

        N_rungs = np.full((self.n_rungs, 4), K_rung // 4, dtype=np.int64)
        for i in range(self.n_rungs):
            d_dyn = int(round(np.clip(z_dyn_init[i] * rms * K_rung, -K_rung // 2 + 2, K_rung // 2 - 2)))
            d_stat = int(round(np.clip(z_stat_init[i] * rms * K_rung, -K_rung // 2 + 2, K_rung // 2 - 2)))
            n0 = max(1, K_rung // 4 + d_stat // 2)
            n2 = max(1, K_rung // 4 - d_stat // 2)
            n1 = max(1, K_rung // 4 + d_dyn // 2)
            n3 = max(1, K_rung - (n0 + n1 + n2))
            N_rungs[i] = [n0, n1, n2, n3]

        if rng_30d < 0.18:
            L_bar = float(min(720.0, (0.18 - rng_30d) / 0.18 * 480.0))
            Q_bar = float(min(cfg.x2_root, (0.18 - rng_30d) / 0.18 * 1.35))
        else:
            L_bar = 0.0
            Q_bar = 0.25 * min(1.0, dd_30d / 0.25)

        # Causal post-crash Prop. 765 bifurcation:
        # After a sharp 72h drop (<= -12%), either (a) a second downward liquidation leg hits
        # within 48h (higher probability if 24h momentum is still sharply negative), OR
        # (b) leverage has purged (Q -> 0) and induces an upward reflexive A-B-C refill flux.
        tunnel_up = 0.0
        tunnel_dn = 0.0
        pending_refill = 0.0
        purge_cool = 0.0
        purge_calm = 0.0
        if r72_now <= cfg.infer_crash_r72_threshold:
            excess_drop = min(-r72_now - 0.10, 0.40)
            p_cont = float(
                np.clip(
                    cfg.infer_cont_prob_base + cfg.infer_cont_prob_r24_slope * max(-r24_now - 0.04, 0.0),
                    cfg.infer_cont_prob_min,
                    cfg.infer_cont_prob_max,
                )
            )
            if rng.random() < p_cont:
                # Active second liquidation wave (climax continuation with geometric-tunneling exponential tail)
                exp_tail = float(rng.exponential(cfg.infer_cont_dn_exp_scale)) if cfg.infer_cont_dn_exp_scale > 0.0 else 0.0
                tunnel_dn = float(
                    min(
                        excess_drop * rng.uniform(cfg.infer_cont_dn_lo, cfg.infer_cont_dn_hi)
                        + cfg.infer_cont_dn_offset
                        + exp_tail,
                        cfg.infer_cont_dn_cap,
                    )
                )
                pending_refill = float(cfg.infer_cont_refill_fraction * tunnel_dn)
                purge_cool = cfg.infer_cont_cooldown_h
            else:
                # Leverage-purge exhaustion -> reflexive rebound + post-purge cooling
                tunnel_up = float(
                    min(
                        cfg.b_offset * excess_drop * rng.uniform(cfg.infer_rebound_lo, cfg.infer_rebound_hi)
                        + cfg.infer_rebound_offset,
                        cfg.infer_rebound_cap,
                    )
                )
                purge_cool = cfg.infer_post_crash_cooldown_h
                purge_calm = float(1.0 - cfg.infer_exhaust_vol_cool)

        inferred_vol_ann = float(np.clip(
            base_hr_vol * (0.45 * v_meso_eff + 0.35 * v_slow_eff + 0.20 * v_fast_eff) * np.sqrt(8760.0) * 100.0,
            15.0, 260.0
        ))

        return {
            "initial_price": float(p[-1]),
            "start_hours_into_cycle": float(h_end),
            "N_macro": N_macro,
            "N_rungs": N_rungs,
            "Q_bar": Q_bar,
            "L_bar": L_bar,
            "tunnel_up": tunnel_up,
            "tunnel_dn": tunnel_dn,
            "pending_refill": pending_refill,
            "purge_cool": purge_cool,
            "purge_calm": purge_calm,
            "trailing_dd_log": dd_30d_log,
            "trailing_rng_log": rng_30d_log,
            "trailing_30d_range_pct": 100.0 * rng_30d,
            "trailing_30d_dd_pct": 100.0 * dd_30d,
            "inferred_ann_vol_pct": inferred_vol_ann,
            "purge_rem_h": int(round(purge_cool)),
        }

    def generate_continuations(
        self,
        history_prices: Sequence[float],
        n_steps: int,
        n_paths: int = 100,
        history_end_utc: Optional[Union[str, datetime]] = None,
        base_seed: int = 1,
        initial_state: Optional[Dict] = None,
        return_stitched: bool = False,
    ) -> Dict[str, np.ndarray]:
        """
        Generate N history-conditioned causal continuations with independent posterior
        state draws (band phases + Prop. 765 post-crash bifurcation) per path.
        """
        p_hist = np.asarray(history_prices, dtype=np.float64)
        p0 = float(p_hist[-1])
        end_utc = history_end_utc or datetime.now(timezone.utc)
        cont = np.empty((n_paths, n_steps + 1), dtype=np.float64)
        for k in range(n_paths):
            sd = int(base_seed + k)
            st_k = self.infer_state_from_history(p_hist, history_end_utc=end_utc, seed=sd * 10007 + 13)
            out = self.generate(
                n_steps=n_steps,
                initial_price=p0,
                seed=sd,
                hours_into_cycle=st_k["start_hours_into_cycle"],
                initial_state=st_k,
            )
            cont[k] = out["prices"]
        res = {"continuation_prices": cont}
        if return_stitched:
            hist_rep = np.broadcast_to(p_hist[None, :-1], (n_paths, len(p_hist) - 1))
            res["stitched_prices"] = np.concatenate([hist_rep, cont], axis=1)
        return res
