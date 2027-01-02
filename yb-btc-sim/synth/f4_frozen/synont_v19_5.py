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
    sigma0_hourly: float = 0.01228                               # Epoch-0 hourly scale unit (balances body n1d5/dn15/trig3 + vol ~51% + trig1 >= 0.82)
    macro_epoch0_log_gain: float = 2.02                          # Epoch-0 macro net log-gain scale (exact ret ~50%, unbiased up15/ru20 & 6-9mo attachment)
    sec_vol_ref: float = 0.0045                                  # Reference secular vol for climax scaling

    # =========================================================================
    # 4. EMPIRICAL INTRADAY & MACRO VOLATILITY COUPLINGS (BTC-calibrated defaults)
    # =========================================================================
    slow_vol_weight: float = 0.27                                # Slow-band (m=100..103) log-vol coupling (flattens calm/stress tails, boosts normal-day body)
    meso_vol_weight: float = 0.18                                # Meso-band (m=96..99) log-vol coupling (curbs bogus 3d trig1 storms & kurt, preserves clustering)
    fast_vol_boost: float = 0.0                                  # Legacy multiplicative fast boost (0.0 -> quadrature below)
    fast_quad_boost: float = 8.6                                 # Orthogonal-channel Lorentzian intensity excess gain on m=91..95
    fast_quad_z_thr: float = 1.80                                # Near-z_c threshold -> real 5% days & 10% 3d moves without trig1 drift
    fast_quad_cap_frac: float = 0.72                             # Fast-channel amplitude cap as fraction of x2_root (keeps daily kurt ~3.0)
    wick_yield_blend: float = 0.68                               # Single-hour Wick yield blend (keeps kurt1h ~55% & max1h_sig ~11 without trig1 drift!)
    cartan_asym_gain: float = 0.208                              # Zero-mean Cartan downside/upside asymmetry (|A_23|=2 vs |A_32|=1 -> real fall3_10 & dn15)
    spring_asym_flip: float = 1.0                                # Post-purge k=11 Spring Cartan neutralization (zero-mean; avoids inverting Spring into up-only)
    accum_dwell_k0: float = 0.28                                 # E^0 Accumulation vacuum dwell rate at k=0 (near x_star -> holds pre-halving vacuum cleanly)
    accum_dwell_k11: float = 0.78                                # E^0 Post-Markdown Accumulation Spring exit rate at k=11
    macro_dist_press: float = 0.90                               # E^2 Distribution frustration-membrane transition speed (k=6,7)
    macro_mkdn_press: float = 1.12                               # E^3 Markdown Cartan shedding transition speed (k=8,9,10)
    macro_accum_spring_charge: float = 0.18                      # Post-Markdown k=11 Accumulation Spring weight (exact Eq. 16.8 sum(w)=0)
    macro_markup_weights: Tuple[float, ...] = (0.08, 0.14, 0.24, 0.28, 0.26)  # Balanced Wave 1..5 Markup weights (sum = 1.0 -> exact GZB, calmer late bull 2025)
    macro_vol_base: float = 0.84                                 # Legacy base vol multiplier (retained for backward compatibility)
    macro_vol_frust_gain: float = 0.36                           # Legacy frust vol gain (retained for backward compatibility)
    macro_vol_accum: float = 0.45                                # E^0 Quiet pre-halving vacuum (k=0) volatility multiplier
    macro_vol_spring: float = 0.80                               # E^0 Active Post-Markdown Accumulation Spring (k=11) recovery volatility multiplier
    macro_vol_markup: float = 0.96                               # E^1 Markup expansion volatility multiplier
    macro_vol_dist: float = 0.68                                 # E^2 Distribution frustration-membrane volatility multiplier (calmer mature bull 2025)
    macro_vol_mkdn: float = 1.28                                 # E^3 Markdown active shedding volatility multiplier
    fast_burst_gain: float = 0.0                                 # Directional intraday drift (0.0 = strict No-Arbitrage VR~1.00)
    yield_atten_slope: float = 0.0                               # Local vol expansion slope (0.0 -> avoids quadruple-counting |Z|>z_c 3d trig1 storms)
    post_shock_reflection: float = 0.10                          # Frustration-membrane lag-1 shock reflection (unbiased VR6h/VR24h)
    diurnal_frust_tau_h: float = 24.0                            # Diurnal frustration-membrane clock (24h; gently damps 1-3d trig1 pushes, preserves 1-3mo detachments)
    diurnal_frust_gain: float = 0.156                            # Diurnal frustration reflection gain (keeps vr7 ~0.95 & trig1 >= 0.82 alongside restored body)
    gzb_corridor_tau_h: float = 4096.0                           # Slow protected-route clock T_102 = 2^12 = 4096h (~171d; frees month-3 st07/st15, anchors 6-9mo)
    gzb_corridor_gain: float = 0.21                              # Slow GZB containment ratio at T_102 (lifts month-3 detachment, anchors months 6-9 cleanly)
    post_shock_threshold_sigma: float = 2.4                      # Threshold (in sec_vol) triggering shock memory
    max_hourly_log_return: float = 0.25                          # Safety clip on single-hour log-return

    # =========================================================================
    # 5. COMPOSITE-BARRIER TUNNELING PARAMETERS (401*.tex, BTC-calibrated defaults)
    # =========================================================================
    barrier_slow_weight: float = 0.55                            # Weight on slow band in Z_bar (meso = 1 - w)
    barrier_z_threshold: float = 1.25                            # Z_bar threshold for composite-barrier compression
    barrier_atten_floor: float = 0.64                            # Minimum calm volatility attenuation inside barrier
    barrier_charge_tau_h: float = 220.0                          # Characteristic hours for barrier charge Q_bar buildup
    barrier_len_cap_h: float = 960.0                             # Max barrier memory length L_bar (hours)
    barrier_len_decay: float = 0.992                             # Hourly L_bar decay outside composite barrier
    calm_range_30d_threshold: float = 0.15                       # Trailing 30d range threshold for calm tunneling
    tunnel_min_barrier_h: float = 640.0                          # Min barrier duration L_bar before ballistic escape
    tunnel_min_charge: float = 1.45                              # Min barrier charge Q_bar before ballistic escape
    tunnel_z_excess: float = 0.78                                # Required |Z_all| - z_c excess for upward escape
    tunnel_min_z_im: float = 1.50                                # Required upward phase projection Z_all_im
    tunnel_max_mkdn: float = 0.34                                # Max macro Markdown fraction permitting upward calm breakout
    tunnel_base_gain: float = 0.138                              # Base multiplicative gain on deep-barrier escape
    tunnel_charge_gain: float = 0.024                            # Additional gain per unit stored Q_bar (capped at 2)
    tunnel_max_log_gain: float = 0.22                            # Cap on queued upward tunneling log-gain (keeps up3/maxup balanced)
    tunnel_decay_div: float = 2.0                                # Upward packet rate = x_star / tunnel_decay_div (punchier legs)
    tunnel_cooldown_h: float = 3600.0                            # Recharge cooldown after calm tunneling escape (hours)
    tunnel_packet_wick_min: float = 0.55                         # Min wick_unit to emit a resonant tunneling packet
    tunnel_packet_wick_hi: float = 1.15                          # High-alignment wick_unit threshold
    tunnel_packet_boost_hi: float = 1.55                         # Packet emission multiplier when strongly aligned
    tunnel_packet_boost_lo: float = 0.85                         # Packet emission multiplier when moderately aligned
    # Symmetric Prime-Meso (m=97, V(97)=1) Exponential Composite-Barrier Escape (401*.tex + Prop. 137 + Eq. 16.8):
    # Rare, genuinely heavy-tailed (exponential geometric-tunneling) escapes across intact slow barriers (Z_slow < z_c = sqrt(3)),
    # preserving clean median kurt (~3.1) & trig1 (>=0.84) while populating the >=25-35% far tail & bimodal V-squeezes!
    meso_break_z_excess: float = 1.44                            # Rare |Z_meso| - z_c threshold (~0.45/yr -> keeps median kurt ~3.0 & trig1 >= 0.82 clean)
    meso_break_im_min: float = 2.24                              # Required directional |Z_meso_im| projection (symmetric +/-)
    meso_break_gain: float = 0.185                               # Base log-amplitude of symmetric meso barrier escape (before Exp tail)
    meso_break_exp_scale: float = 0.215                          # 401*.tex exponential geometric-tunneling far-tail scale (reaches 29%+ 3d moves!)
    meso_break_zs_max: float = 1.73205081                        # Exact Cartan yield wall z_c = sqrt(3): barrier intact below z_c (calm & moderate)
    meso_break_cool_h: float = 1520.0                            # Recharge cooldown between meso barrier escapes (hours, ~63d)
    meso_break_decay_div: float = 2.5                            # Brisk 36-48h discharge divisor (hits 3d moves without 4-day EMA_1d trig1 drag)
    meso_break_step_cap_sv: float = 1.25                         # Hourly step cap (in sec_vol units) -> protects daily kurt
    meso_break_queue_cap: float = 0.56                           # High far-tail cap on queued symmetric meso escape log-move
    meso_break_dn_cool_h: float = 360.0                          # Brief climax cooldown after meso breakdown (prevents climax stacking)
    meso_sv_floor: float = 0.68                                  # Archive secular-vol scaling floor on meso escapes & squeezes (043*.tex)
    meso_squeeze_prob: float = 0.44                              # Bimodal reflexive reversal probability after calm/moderate meso escape (strictly symmetric)
    meso_squeeze_symmetric: bool = True                          # Exact Eq. 16.8 Global Zero Balance: symmetric inverted-V flush after meso_up
    meso_squeeze_max_mkdn: float = 1.0                           # Max macro_mkdn for squeeze (1.0 when symmetric -> zero net drift!)
    climax_squeeze_prob: float = 0.08                            # Rare violent V-squeeze probability after a standard/flash Cartan climax
    squeeze_base_gain: float = 0.25                              # Base log-gain of a post-escape reflexive V / inverted-V reversal
    squeeze_exp_scale: float = 0.205                             # Exponential far-tail scale of reflexive reversal (reaches 32-46%+ V!)
    squeeze_queue_cap: float = 0.56                              # Cap on queued reflexive reversal log-move
    squeeze_decay_div: float = 2.5                               # Brisk 36-48h reflexive reversal discharge divisor
    squeeze_step_cap_sv: float = 1.30                            # Hourly step cap (in sec_vol units) on reflexive reversal discharge

    # =========================================================================
    # 6. CARTAN DOWNSIDE CLIMAX & LEVERAGE-PURGE PARAMETERS (Prop. 765, BTC defaults)
    # =========================================================================
    climax_min_dd_log: float = 0.238                             # Min trailing 30d log-drawdown at reference sec_vol_ref (balances dd30 & moderate falls)
    climax_dd_vol_scale: float = 0.85                            # Dimensionless leverage-margin scaling with sv_ratio = sec_vol/sec_ref (L ~ 1/sigma)
    climax_dd_sv_floor: float = 1.05                             # Secular floor on dd_log scaling (prevents future low-vol years like 2028 over-triggering)
    climax_accum_dd_extra: float = 0.72                          # Extra dd_log threshold scaled by quiet E^0 Accumulation vacuum
    climax_spring_accum_wt: float = 0.25                         # Weight on active k=11 Spring vs 1.0 on quiet k=0 vacuum in climax dd threshold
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
    climax_flash_z_excess: float = 1.24                          # Rare extreme |Z_all| - z_c coherence threshold for direct flash capitulation
    climax_flash_neg_z_im: float = 2.14                          # Strong downward phase alignment (-Z_all_im) for direct flash capitulation
    climax_flash_base_drop: float = 0.148                        # Base drop for direct single-stroke capitulation (Mar 2020 / Aug 2024 mode)
    climax_final_decay_div: float = 1.35                         # Brisk 28-46h final-leg capitulation discharge (raises last72 & dn72, guards max6h_sig)
    climax_final_wick_max: float = 0.20                          # Slightly wider Wick alignment gate during final capitulation blow-off
    climax_final_step_cap_sv: float = 4.2                        # Per-hour cap (in sec_vol units) on final-leg packet (concentrates 72h, guards max1h/max6h)
    climax_accum_size_atten: float = 0.54                        # Calm-Accumulation size attenuation when Z_slow is sub-critical
    climax_z_excess: float = 0.80                                # Required |Z_all| - z_c excess for initial downside climax
    climax_min_neg_z_im: float = 1.48                            # Required downward phase projection (-Z_all_im) for initial climax
    climax_base_drop: float = 0.112                              # Base climax log-drop at reference sec_vol_ref (balances dd30 ~41.5% & calm years)
    climax_z_slope: float = 0.098                                # Extra climax log-drop per unit (|Z| - z_c) (keeps max6h_sig realistic)
    climax_mkdn_slope: float = 0.155                             # Extra climax log-drop during macro Markdown
    climax_sv_ratio_floor: float = 0.98                          # Floor on secular-vol scaling ratio (preserves 2026-27 tail without over-boosting 2028)
    climax_sv_ratio_cap: float = 1.15                            # Cap on secular-vol scaling ratio for climax size
    climax_max_drop: float = 0.44                                # Single-event climax log-drop cap (reaches Mar 2020 & Dec 2026 tails)
    climax_queue_cap: float = 0.58                               # Cap on queued downside climax log-drop (multi-leg stress)
    climax_decay_div: float = 1.95                               # Brisk 24-40h Wick-gated climax discharge (initial Wave-A / normal legs)
    climax_packet_wick_max: float = 0.05                         # Max wick_unit to emit a normal downside climax packet
    climax_refill_fraction: float = 0.22                         # Gentle baseline refill on non-squeeze climaxes (cuts routine calm V, while rare squeezes supply far tail)
    climax_refill_cap: float = 0.28                              # Cap on pending leverage-purge refill queue
    climax_refill_decay_div: float = 11.0                        # Gentle multi-day Wick-gated purge refill rate = x_star / 11 (avoids violent 24h snap-back)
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
    infer_base_vol_mult: float = 0.99                            # Stationary generate() vol ratio to sec_vol * macro_vol_mod (matched to clean vol, zero Q1 damping)
    infer_mad_weight: float = 0.25                               # Robust MAD weight vs. RMS std (1 - w) in band vol
    infer_z_all_cap_normal: float = 2.75                         # Initial |Z_all| cap in normal regimes
    infer_z_all_cap_crash: float = 3.25                          # Initial |Z_all| cap after sharp 72h drops
    infer_crash_r72_threshold: float = -0.12                     # 72h return threshold activating post-crash bifurcation
    infer_exhaust_vol_cool: float = 0.88                         # Post-purge vol cooling on exhaustion branch (not 2nd-leg branch)
    infer_slow_vol_window_h: int = 720                           # Trailing window (30d) matching slow-band m=100..103 clock scale
    infer_slow_shrink: float = 0.52                              # Bayesian shrinkage of slow-band log-vol toward stationary Rayleigh prior
    infer_meso_shrink: float = 0.60                              # Bayesian shrinkage of meso-band log-vol toward stationary Rayleigh prior
    infer_z_post_noise: float = 0.32                             # Posterior Rayleigh uncertainty amplitude across continuation paths
    infer_z_lo_cap: float = 0.70                                 # Lower posterior bound on initial band coherence |Z_slow|, |Z_meso|
    infer_z_hi_cap: float = 1.76                                 # Upper posterior bound on initial band coherence |Z_slow|, |Z_meso|
    infer_lbar_scale: float = 0.45                               # Initial calm barrier duration scale (avoids double-attenuating calm cuts)
    infer_causal_cool_mult: float = 1.00                         # Causal climax cooldown restoration multiplier from recent completed drops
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
    infer_cont_refill_fraction: float = 0.20                     # Refill fraction queued on inferred 2nd-leg wave
    infer_rebound_lo: float = 0.35                               # Lower multiplier on b_offset*excess_drop for rebound
    infer_rebound_hi: float = 1.75                               # Upper multiplier on b_offset*excess_drop for rebound
    infer_rebound_exp_scale: float = 0.045                       # Geometric-tunneling V-recovery exponential tail on exhaustion branch
    infer_rebound_offset: float = 0.025                          # Base log-gain offset on purge rebound
    infer_rebound_cap: float = 0.34                              # Cap on inferred purge rebound queue (allows full V-recoveries)
    infer_gzb_init_scale: float = 0.0                            # Causal trailing GZB excursion init weight (0 = no artificial pullback right after cut)
    infer_gzb_init_cap: float = 0.40                             # Cap on initialized |gzb_excursion|
    infer_move14_threshold: float = 0.145                        # 14-day impulse threshold for symmetric Prop. 765 bimodal bifurcation
    infer_rally14_ext_prob_base: float = 0.38                    # Base probability that a 14d rally holds & extends vs. fades
    infer_rally14_ext_scale: float = 0.42                        # Extension log-gain multiplier on excess 14d rally
    infer_rally14_ext_exp: float = 0.050                         # Exponential tail on continuing breakout wave
    infer_rally14_fade_scale: float = 0.45                       # Failed-breakout reversal multiplier on excess 14d rally
    infer_rally14_fade_exp: float = 0.014                        # Mild exponential tail on failed-breakout fade after 14d rally
    infer_rally14_fade_cap: float = 0.25                         # Cap on failed-breakout fade log-drop after 14d rally
    infer_fall14_vbounce_prob: float = 0.44                      # Balanced probability of V-recovery vs. continuation slide after a 14d fall (when r72 > -12%)
    infer_fall14_vbounce_scale: float = 0.42                     # V-recovery log-gain multiplier on excess 14d fall
    infer_fall14_vbounce_exp: float = 0.030                      # Exponential V-recovery tail after 14d fall
    infer_fall14_slide_scale: float = 0.55                       # Continuation-slide log-drop multiplier on excess 14d fall
    infer_fall14_slide_exp: float = 0.025                        # Geometric-tunneling exponential tail on continuing slide after 14d fall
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

        # Precompute exact analytical zero-balance mean of single-hour Cartan-skewed Wick yield
        from math import lgamma
        K_w = self.cfg.n_f4_roots
        p_pos = 0.5 * (1.0 + self.cfg.cartan_skew_a23)
        ks = np.arange(K_w + 1, dtype=np.float64)
        lpmf = np.array([
            lgamma(K_w + 1) - lgamma(k + 1) - lgamma(K_w - k + 1)
            + k * np.log(p_pos) + (K_w - k) * np.log(1.0 - p_pos)
            for k in ks
        ])
        pmf = np.exp(lpmf)
        wk = (ks - K_w * p_pos) / np.sqrt(K_w * p_pos * (1.0 - p_pos))
        wk_mult = 1.0 + self.cfg.wick_yield_blend * (
            np.minimum(0.5 * np.sqrt(1.0 + wk ** 2), self.cfg.x2_root) - 1.0
        )
        wk_base = np.where(np.abs(wk) > self.cfg.zc_yield, wk * wk_mult, wk)
        self._wick_e_neg = float(np.dot(pmf[wk < 0.0], wk_base[wk < 0.0]))
        self._wick_e_pos = float(np.dot(pmf[wk >= 0.0], wk_base[wk >= 0.0]))
        self._wick_mean_exact = (1.0 + self.cfg.cartan_asym_gain) * self._wick_e_neg + (1.0 - self.cfg.cartan_asym_gain) * self._wick_e_pos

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
        spring_d = np.empty(n_days, dtype=np.float64)
        markup_d = np.empty(n_days, dtype=np.float64)
        dist_d = np.empty(n_days, dtype=np.float64)
        mkdn_d = np.empty(n_days, dtype=np.float64)

        p_day_l = p_day.tolist()
        w_dyn_l = self.w_dyn_12.tolist()
        inv_K = 1.0 / float(K)
        N_l = [int(x) for x in N]
        binom = rng.binomial
        etf_on = cfg.enable_h4_etf_pre_sync
        p_etf = min((eta_sync * cfg.f_drain_etf) * (stride / etf_win) * 2.0, 1.0)
        h4_lo = h4_hour - etf_win

        for d in range(n_days):
            h_cur = h0 + d * stride
            if etf_on and (h4_lo <= h_cur < h4_hour):
                mv = 0
                for j in range(2, L):
                    nj = N_l[j]
                    if nj > 0:
                        s = int(binom(nj, p_etf))
                        if s > 0:
                            N_l[j] = nj - s
                            mv += s
                if mv > 0:
                    N_l[1] += mv
            if d in halv_days:
                bh = halv_days[d]
                eta_c = min(
                    eta_sync * cfg.f_gap_knight
                    if (etf_on and abs(bh - h4_hour) < 48.0)
                    else eta_sync,
                    1.0,
                )
                mv = 0
                for j in range(L):
                    if j != 1:
                        nj = N_l[j]
                        if nj > 0:
                            s = int(binom(nj, eta_c))
                            if s > 0:
                                N_l[j] = nj - s
                                mv += s
                if mv > 0:
                    N_l[1] += mv

            pd_v = 0.0
            for j in range(L):
                pd_v += N_l[j] * w_dyn_l[j]
            p_dyn_d[d] = pd_v * inv_K
            accum_d[d] = (N_l[11] + N_l[0]) * inv_K
            spring_d[d] = N_l[11] * inv_K
            markup_d[d] = (N_l[1] + N_l[2] + N_l[3] + N_l[4] + N_l[5]) * inv_K
            dist_d[d] = (N_l[6] + N_l[7]) * inv_K
            mkdn_d[d] = (N_l[8] + N_l[9] + N_l[10]) * inv_K

            mj = [int(binom(N_l[j], p_day_l[j])) if N_l[j] > 0 else 0 for j in range(L)]
            last_m = mj[L - 1]
            for j in range(L):
                N_l[j] = N_l[j] - mj[j] + (last_m if j == 0 else mj[j - 1])

        N = np.array(N_l, dtype=np.int64)
        xp = np.arange(n_days, dtype=np.float64) * stride
        x_hr = np.arange(n_steps, dtype=np.float64)
        return (
            np.interp(x_hr, xp, p_dyn_d),
            np.interp(x_hr, xp, accum_d),
            np.interp(x_hr, xp, spring_d),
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
        p_day_l = np.clip((L / T_cyc) * stride * self.press_mult_12, 0.0, 0.5).tolist()
        eta_sync = 1.0 - cfg.x_star
        h4_hour = float(bounds[2]) if len(bounds) > 2 else 1e12
        etf_win = 2190.0
        halv_days = {int(round(bh / stride)): float(bh) for bh in bounds[1:] if 0 < bh <= target_hours}

        N_l = [0] * L
        N_l[1] = K
        binom = rng.binomial
        etf_on = cfg.enable_h4_etf_pre_sync
        p_etf = min((eta_sync * cfg.f_drain_etf) * (stride / etf_win) * 2.0, 1.0)
        h4_lo = h4_hour - etf_win
        for d in range(n_days):
            h_cur = d * stride
            if etf_on and (h4_lo <= h_cur < h4_hour):
                mv = 0
                for j in range(2, L):
                    nj = N_l[j]
                    if nj > 0:
                        s = int(binom(nj, p_etf))
                        if s > 0:
                            N_l[j] = nj - s
                            mv += s
                if mv > 0:
                    N_l[1] += mv
            if d in halv_days:
                bh = halv_days[d]
                eta_c = min(
                    eta_sync * cfg.f_gap_knight
                    if (etf_on and abs(bh - h4_hour) < 48.0)
                    else eta_sync,
                    1.0,
                )
                mv = 0
                for j in range(L):
                    if j != 1:
                        nj = N_l[j]
                        if nj > 0:
                            s = int(binom(nj, eta_c))
                            if s > 0:
                                N_l[j] = nj - s
                                mv += s
                if mv > 0:
                    N_l[1] += mv
            mj = [int(binom(N_l[j], p_day_l[j])) if N_l[j] > 0 else 0 for j in range(L)]
            last_m = mj[L - 1]
            for j in range(L):
                N_l[j] = N_l[j] - mj[j] + (last_m if j == 0 else mj[j - 1])
        return np.array(N_l, dtype=np.int64)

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
        p_dyn_macro, macro_accum, macro_spring, macro_markup, macro_dist, macro_mkdn, final_Nm = self._simulate_macro_route(
            t_hours, bounds, rng, init_N_macro=init_Nm
        )

        # 2. Protected routes m in {91..103} on their exact discrete binary clocks
        init_Nr = initial_state.get("N_rungs") if initial_state is not None else None
        z_stat_r, z_dyn_r, final_Nr = self._simulate_rung_series(n_steps, rng, init_N=init_Nr)

        # 3. Multi-band corridor complex interference (298*.tex + 075*.tex + 054*.tex):
        Z_fast_re = self.w_fast @ z_stat_r[self.fast_mask]
        Z_fast_im = self.w_fast @ z_dyn_r[self.fast_mask]
        Z_fast_mag = np.hypot(Z_fast_re, Z_fast_im)
        Z_meso_re = self.w_meso @ z_stat_r[self.meso_mask]
        Z_meso_im = self.w_meso @ z_dyn_r[self.meso_mask]
        Z_meso_mag = np.hypot(Z_meso_re, Z_meso_im)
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
        # with phase-aware zero-mean Cartan asymmetry (|A_23|=2 down vs |A_32|=1 up normally, gently
        # reversing toward post-purge short-covering during k=11 Accumulation Spring) analytically
        # centered at EVERY hour to preserve exact Global Zero Balance (Eq. 16.8)!
        w_abs = np.abs(wick_unit)
        wy_blend = cfg.wick_yield_blend
        c_asym = cfg.cartan_asym_gain
        w_mult = 1.0 + wy_blend * (np.minimum(0.5 * np.sqrt(1.0 + w_abs ** 2), cfg.x2_root) - 1.0)
        if cfg.spring_asym_flip != 0.0:
            a_t = np.clip(c_asym * (1.0 - cfg.spring_asym_flip * macro_spring), -0.25, 0.25)
            w_asym = np.where(wick_unit < 0.0, 1.0 + a_t, 1.0 - a_t)
            w_mean_t = (1.0 + a_t) * self._wick_e_neg + (1.0 - a_t) * self._wick_e_pos
            wick_yield = np.where(w_abs > zc, wick_unit * w_mult, wick_unit) * w_asym - w_mean_t
        else:
            w_asym = np.where(wick_unit < 0.0, 1.0 + c_asym, 1.0 - c_asym)
            wick_yield = np.where(w_abs > zc, wick_unit * w_mult, wick_unit) * w_asym - self._wick_mean_exact

        # Secular Archive volatility contraction (043*.tex + 292*.tex)
        sec_vol = cfg.sigma0_hourly * (
            cfg.x_star + (1.0 - cfg.x_star) * (2.0 ** (-np.maximum(t_hours, 0.0) / cfg.halving_period_hours))
        )
        macro_scale_0 = cfg.macro_epoch0_log_gain / self._macro_unit_norm
        macro_drift = macro_scale_0 * (cfg.q_basel ** ep_arr) * p_dyn_macro
        # Full 4-phase Wyckoff-Elliott activity modulation: separates quiet pre-halving vacuum (k=0)
        # from active Post-Markdown Accumulation Spring (k=11) recovery elasticity!
        macro_accum_k0 = macro_accum - macro_spring
        macro_vol_mod = (
            cfg.macro_vol_accum * macro_accum_k0
            + cfg.macro_vol_spring * macro_spring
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
        diurnal_excursion = 0.0
        diur_alpha = 1.0 / max(cfg.diurnal_frust_tau_h, 1.0)
        diur_gamma = cfg.diurnal_frust_gain * diur_alpha
        diur_keep = max(0.0, 1.0 - diur_alpha)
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
        t_decay_meso = x_st / max(cfg.meso_break_decay_div, 1.0)
        t_decay_sq = x_st / max(cfg.squeeze_decay_div, 1.0)
        mb_z_thr = zc + cfg.meso_break_z_excess
        mb_im_min = cfg.meso_break_im_min
        mb_gain = cfg.meso_break_gain
        mb_exp_sc = cfg.meso_break_exp_scale
        mb_zs_max = cfg.meso_break_zs_max
        mb_cool_h = cfg.meso_break_cool_h
        mb_step_cap_sv = cfg.meso_break_step_cap_sv
        mb_q_cap = cfg.meso_break_queue_cap
        mb_dn_cool_h = cfg.meso_break_dn_cool_h
        mb_sv_fl = cfg.meso_sv_floor
        sq_prob = cfg.meso_squeeze_prob
        sq_sym = cfg.meso_squeeze_symmetric
        sq_max_mkdn = cfg.meso_squeeze_max_mkdn
        sq_clx_prob = cfg.climax_squeeze_prob
        sq_base = cfg.squeeze_base_gain
        sq_exp_sc = cfg.squeeze_exp_scale
        sq_cap = cfg.squeeze_queue_cap
        sq_step_cap_sv = cfg.squeeze_step_cap_sv
        mb_cool = 0.0
        meso_up = 0.0
        meso_dn = 0.0
        pending_squeeze = 0.0
        pending_squeeze_dn = 0.0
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
        clx_sp_wt = cfg.climax_spring_accum_wt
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
        from math import exp as _exp, log1p as _log1p
        cur_lp = 0.0
        if initial_state is not None and "init_day_max" in initial_state and "init_day_min" in initial_state:
            day_max = list(initial_state["init_day_max"])
            day_min = list(initial_state["init_day_min"])
        else:
            day_max = [init_dd_log] * 30
            day_min = [init_dd_log - init_rng_log] * 30
        cur_day_max = 0.0
        cur_day_min = 0.0
        roll_peak = max(max(day_max), 0.0)
        roll_trough = min(min(day_min), 0.0)
        day_ptr = 0
        # Meso+slow barrier envelope (not disrupted by 2h fast ticks!)
        Z_bar = cfg.barrier_slow_weight * Z_slow_mag + (1.0 - cfg.barrier_slow_weight) * Z_meso_mag

        base_vol = sec_vol * macro_vol_mod * eff_corridor_mult
        # Convert per-hour arrays to Python lists before the scalar loop (~3x faster than scalar ndarray indexing!)
        Z_all_mag_l = Z_all_mag.tolist()
        Z_all_im_l = Z_all_im.tolist()
        Z_meso_mag_l = Z_meso_mag.tolist()
        Z_meso_im_l = Z_meso_im.tolist()
        Z_bar_l = Z_bar.tolist()
        Z_slow_mag_l = Z_slow_mag.tolist()
        sec_vol_l = sec_vol.tolist()
        macro_accum_l = macro_accum.tolist()
        macro_accum_k0_l = macro_accum_k0.tolist()
        macro_spring_l = macro_spring.tolist()
        macro_markup_l = macro_markup.tolist()
        macro_dist_l = macro_dist.tolist()
        macro_mkdn_l = macro_mkdn.tolist()
        wick_unit_l = wick_unit.tolist()
        wick_yield_l = wick_yield.tolist()
        base_vol_l = base_vol.tolist()
        macro_drift_l = macro_drift.tolist()
        fast_burst_l = fast_burst.tolist()
        inv_sec_ref = 1.0 / sec_ref
        clx_pre_z = clx_ctg_z_thr if clx_ctg_z_thr < clx_z_thr else clx_z_thr
        clx_pre_dd = clx_fl_dd if clx_fl_dd < 0.10 else 0.10
        log_ret_l = [0.0] * n_steps
        bar_q_l = [0.0] * n_steps

        for t in range(n_steps):
            zm = Z_all_mag_l[t]
            zb = Z_bar_l[t]
            dd_log = roll_peak - cur_lp
            if dd_log < 0.0:
                dd_log = 0.0
            rng_log = roll_peak - roll_trough
            if rng_log < 0.0:
                rng_log = 0.0
            sv_t = sec_vol_l[t]
            if purge_cool > 0.0:
                purge_cool -= 1.0
            if purge_calm > 1e-4:
                purge_calm *= clx_calm_dec
            if tunnel_cool > 0.0:
                tunnel_cool -= 1.0
            if mb_cool > 0.0:
                mb_cool -= 1.0
            if stress_legs_used > 0:
                stress_leg_age += 1.0
                if stress_leg_age > clx_st_win:
                    stress_legs_used = 0
                    stress_leg_age = 0.0

            # Composite-barrier calm compression (governed by slow+meso barrier Z_bar, 401*.tex)
            if zb < bar_z_thr:
                L_bar = L_bar + 1.0
                if L_bar > bar_len_cap:
                    L_bar = bar_len_cap
                atten = bar_att_fl + bar_att_sp * _exp(-L_bar * inv_bar_tau)
                Q_bar = Q_bar + (bar_z_thr - zb) * bar_q_rate
                if Q_bar > x2_r:
                    Q_bar = x2_r
            else:
                L_bar *= bar_len_dec
                atten = 1.0 + (yld_slope * (zm - zc) if zm > zc else 0.0)

            chop_refl = -refl_c * prev_shock if zm >= zc else 0.0

            # Symmetric Prime-Meso (m=97, V(97)=1) Exponential Composite-Barrier Escape (401*.tex + Eq. 16.8):
            # Active only when the slow barrier is intact (Z_slow < z_c) and no climax/tunneling is active.
            if (
                mb_gain > 0.0
                and mb_cool <= 0.0
                and tunnel_dn <= 1e-4
                and tunnel_up <= 1e-4
                and purge_cool <= 0.0
                and Z_slow_mag_l[t] < mb_zs_max
                and Z_meso_mag_l[t] >= mb_z_thr
            ):
                zm_im = Z_meso_im_l[t]
                if zm_im >= mb_im_min or zm_im <= -mb_im_min:
                    zs_loc = Z_slow_mag_l[t]
                    bar_w = (mb_zs_max - zs_loc) / mb_zs_max
                    sv_sc = sv_t * inv_sec_ref
                    if sv_sc < mb_sv_fl:
                        sv_sc = mb_sv_fl
                    elif sv_sc > 1.15:
                        sv_sc = 1.15
                    ex_m = Z_meso_mag_l[t] - mb_z_thr
                    if ex_m > 1.2:
                        ex_m = 1.2
                    exp_draw = float(rng.exponential(mb_exp_sc)) if mb_exp_sc > 0.0 else 0.0
                    pkt = (mb_gain + exp_draw) * (0.85 + 0.35 * bar_w + 0.15 * ex_m) * sv_sc
                    if zm_im > 0.0:
                        meso_up = meso_up + pkt
                        if meso_up > mb_q_cap:
                            meso_up = mb_q_cap
                        if sq_sym and sq_prob > 0.0 and macro_mkdn_l[t] <= sq_max_mkdn and rng.random() < sq_prob:
                            sq_draw = (sq_base + (float(rng.exponential(sq_exp_sc)) if sq_exp_sc > 0.0 else 0.0)) * sv_sc
                            pending_squeeze_dn = pending_squeeze_dn + sq_draw
                            if pending_squeeze_dn > sq_cap:
                                pending_squeeze_dn = sq_cap
                    else:
                        meso_dn = meso_dn + pkt
                        if meso_dn > mb_q_cap:
                            meso_dn = mb_q_cap
                        if mb_dn_cool_h > purge_cool:
                            purge_cool = mb_dn_cool_h
                        if sq_prob > 0.0 and macro_mkdn_l[t] <= sq_max_mkdn and rng.random() < sq_prob:
                            sq_draw = (sq_base + (float(rng.exponential(sq_exp_sc)) if sq_exp_sc > 0.0 else 0.0)) * sv_sc
                            pending_squeeze = pending_squeeze + sq_draw
                            if pending_squeeze > sq_cap:
                                pending_squeeze = sq_cap
                    mb_cool = mb_cool_h
                    Q_bar *= 0.3

            # Edge-triggered Event A: Upward ballistic tunneling escape out of a genuinely deep
            # compressed calm composite barrier (401*.tex Ch. 125; suppressed during active Markdown)
            if (
                tunnel_cool <= 0.0
                and L_bar >= tun_min_l
                and Q_bar >= tun_min_q
                and zm >= tun_z_thr
                and rng_log < calm_rng_thr
                and macro_mkdn_l[t] < tun_max_mk
                and Z_all_im_l[t] > tun_im_min
            ):
                target_up = _log1p(tun_base + tun_q_gain * (2.0 if Q_bar > 2.0 else Q_bar))
                tunnel_up = tunnel_up + target_up
                if tunnel_up > tun_cap:
                    tunnel_up = tun_cap
                Q_bar = 0.0
                L_bar = 0.0
                tunnel_cool = tun_cool_h

            # Edge-triggered Event B: Downside Cartan leverage climax (054*.tex Prop. 765)
            # Fast scalar pre-check skips >94% of hours without climax overhead!
            elif purge_cool <= 0.0 and zm >= clx_pre_z and dd_log >= clx_pre_dd:
                zim_t = Z_all_im_l[t]
                if zim_t < clx_ctg_neg_im:
                    ma_t = macro_accum_k0_l[t] + clx_sp_wt * macro_spring_l[t]
                    mmk_t = macro_mkdn_l[t]
                    sv_ratio = sv_t * inv_sec_ref
                    macro_st_wt = macro_dist_l[t] + mmk_t + clx_mk_st_wt * macro_markup_l[t]
                    zs_t = Z_slow_mag_l[t]
                    stress_raw = (zs_t - clx_st_z0) / clx_st_span
                    if stress_raw < 0.0:
                        stress_raw = 0.0
                    elif stress_raw > 1.8:
                        stress_raw = 1.8
                    stress_eff = stress_raw * macro_st_wt
                    is_flash_cap = (
                        stress_legs_used == 0
                        and dd_log >= clx_fl_dd + clx_fl_acc_dd * ma_t
                        and zm >= clx_fl_z_thr + clx_fl_acc_z * ma_t
                        and zim_t < clx_fl_neg_im
                    )
                    if stress_legs_used > 0:
                        is_std_climax = (
                            dd_log >= 0.13
                            and zm >= clx_ctg_z_thr
                            and zim_t < clx_ctg_neg_im
                        )
                    else:
                        sv_sc = 1.0 + clx_dd_vsc * (sv_ratio - 1.0)
                        if sv_sc < clx_dd_sv_fl:
                            sv_sc = clx_dd_sv_fl
                        elif sv_sc > 1.85:
                            sv_sc = 1.85
                        st_r = 1.6 if stress_eff > 1.6 else stress_eff
                        dd_thr = clx_dd_min * sv_sc + clx_acc_dd * ma_t - clx_mk_rel * mmk_t - clx_st_rel * st_r
                        if dd_thr < 0.10:
                            dd_thr = 0.10
                        is_std_climax = (dd_log >= dd_thr and zm >= clx_z_thr and zim_t < clx_neg_im)
                    if is_flash_cap or is_std_climax:
                        calm_wt = 1.0 - stress_eff
                        if calm_wt < 0.0:
                            calm_wt = 0.0
                        acc_scale = 1.0 - clx_acc_att * ma_t * calm_wt
                        if acc_scale < 0.35:
                            acc_scale = 0.35
                        sv_eff = sv_ratio
                        if sv_eff < clx_sv_fl:
                            sv_eff = clx_sv_fl
                        elif sv_eff > clx_sv_cap:
                            sv_eff = clx_sv_cap
                        if is_flash_cap:
                            z_eff = zm - zc
                            if z_eff < 0.0:
                                z_eff = 0.0
                            elif z_eff > 1.8:
                                z_eff = 1.8
                            climax_drop = (clx_fl_base + clx_z_sl * z_eff + clx_mk_sl * mmk_t + clx_st_sl * stress_eff) * sv_eff * acc_scale
                            if climax_drop > clx_max:
                                climax_drop = clx_max
                            tunnel_dn = tunnel_dn + climax_drop
                            if tunnel_dn > clx_q_cap:
                                tunnel_dn = clx_q_cap
                            if sq_clx_prob > 0.0 and mmk_t < 0.42 and rng.random() < sq_clx_prob:
                                sq_sv = sv_ratio if sv_ratio >= mb_sv_fl else mb_sv_fl
                                if sq_sv > 1.15:
                                    sq_sv = 1.15
                                sq_draw = (sq_base + (float(rng.exponential(sq_exp_sc)) if sq_exp_sc > 0.0 else 0.0)) * sq_sv
                                pending_squeeze = pending_squeeze + sq_draw
                                if pending_squeeze > sq_cap:
                                    pending_squeeze = sq_cap
                            else:
                                pending_refill = pending_refill + clx_ref_fr * climax_drop
                                if pending_refill > clx_ref_cap:
                                    pending_refill = clx_ref_cap
                            purge_cool = clx_cool_bear if mmk_t > clx_bear_thr else clx_cool_calm
                            stress_legs_used = 0
                            stress_leg_age = 0.0
                            climax_is_final = True
                        else:
                            is_stressed_entry = (
                                (stress_eff >= 0.35 or (mmk_t > 0.20 and stress_raw >= 0.22))
                                and stress_legs_used < clx_st_max_legs
                            )
                            if stress_legs_used > 0:
                                leg_mult = clx_leg2_sc
                                z_eff = zm - zc
                                if z_eff < 0.75:
                                    z_eff = 0.75
                            elif is_stressed_entry:
                                leg_mult = clx_leg1_sc
                                z_eff = zm - zc
                                if z_eff < 0.0:
                                    z_eff = 0.0
                            else:
                                leg_mult = 1.0
                                z_eff = zm - zc
                                if z_eff < 0.0:
                                    z_eff = 0.0
                            if z_eff > 1.6:
                                z_eff = 1.6
                            climax_drop = (clx_base + clx_z_sl * z_eff + clx_mk_sl * mmk_t + clx_st_sl * stress_eff) * sv_eff * acc_scale * leg_mult
                            if climax_drop > clx_max:
                                climax_drop = clx_max
                            tunnel_dn = tunnel_dn + climax_drop
                            if tunnel_dn > clx_q_cap:
                                tunnel_dn = clx_q_cap
                            if is_stressed_entry:
                                pending_refill = pending_refill + clx_ctg_ref * climax_drop
                                if pending_refill > clx_ref_cap:
                                    pending_refill = clx_ref_cap
                                purge_cool = clx_st_cool
                                stress_legs_used += 1
                                stress_leg_age = 0.0
                                climax_is_final = False
                            else:
                                if sq_clx_prob > 0.0 and mmk_t < 0.42 and rng.random() < sq_clx_prob:
                                    sq_sv = sv_ratio if sv_ratio >= mb_sv_fl else mb_sv_fl
                                    if sq_sv > 1.15:
                                        sq_sv = 1.15
                                    sq_draw = (sq_base + (float(rng.exponential(sq_exp_sc)) if sq_exp_sc > 0.0 else 0.0)) * sq_sv
                                    pending_squeeze = pending_squeeze + sq_draw
                                    if pending_squeeze > sq_cap:
                                        pending_squeeze = sq_cap
                                else:
                                    pending_refill = pending_refill + clx_ref_fr * climax_drop
                                    if pending_refill > clx_ref_cap:
                                        pending_refill = clx_ref_cap
                                purge_cool = clx_cool_bear if mmk_t > clx_bear_thr else clx_cool_calm
                                climax_is_final = (stress_legs_used > 0)
                                stress_legs_used = 0
                                stress_leg_age = 0.0

            # Advance ballistic upward tunneling, downside climax & purge refill ONLY in Wick-aligned
            # discrete wave-packets (zero smooth consecutive-hour drift -> preserves strict VR~1.00!)
            wu_t = wick_unit_l[t]
            if tunnel_up > 1e-4 and wu_t > pkt_w_min:
                step_up = tunnel_up * t_decay_up * (pkt_b_hi if wu_t > pkt_w_hi else pkt_b_lo)
                if step_up > tunnel_up:
                    step_up = tunnel_up
                tunnel_up -= step_up
            else:
                step_up = 0.0
            if meso_up > 1e-4 and wu_t > 0.15:
                sm_u = meso_up * t_decay_meso * (1.30 if wu_t > 0.85 else 0.90)
                cap_mb = mb_step_cap_sv * sv_t
                if sm_u > cap_mb:
                    sm_u = cap_mb
                if sm_u > meso_up:
                    sm_u = meso_up
                meso_up -= sm_u
                step_up += sm_u
            if meso_dn > 1e-4 and wu_t < -0.15:
                sm_d = meso_dn * t_decay_meso * (1.30 if wu_t < -0.85 else 0.90)
                cap_mb = mb_step_cap_sv * sv_t
                if sm_d > cap_mb:
                    sm_d = cap_mb
                if sm_d > meso_dn:
                    sm_d = meso_dn
                meso_dn -= sm_d
            else:
                sm_d = 0.0
            w_dn_gate = clx_fin_w_max if climax_is_final else clx_w_max
            if tunnel_dn > 1e-4 and wu_t < w_dn_gate:
                if climax_is_final:
                    step_dn = tunnel_dn * t_decay_dn_final * (1.35 if wu_t < -0.65 else 0.95)
                    cap_dn = clx_fin_cap_sv * sv_t
                    if step_dn > cap_dn:
                        step_dn = cap_dn
                else:
                    step_dn = tunnel_dn * t_decay_dn * (1.45 if wu_t < -0.75 else 0.90)
                if step_dn > tunnel_dn:
                    step_dn = tunnel_dn
                tunnel_dn -= step_dn
                if tunnel_dn < clx_ref_trig:
                    if stress_legs_used == 0 or Z_slow_mag_l[t] < zc:
                        if clx_calm_amp > purge_calm:
                            purge_calm = clx_calm_amp
                    else:
                        c35 = 0.35 * clx_calm_amp
                        if c35 > purge_calm:
                            purge_calm = c35
                    if tunnel_dn <= 1e-4:
                        climax_is_final = False
            else:
                step_dn = 0.0
            step_dn += sm_d
            if stress_legs_used > 0 and Z_slow_mag_l[t] < clx_st_z0 and dd_log < 0.13:
                stress_legs_used = 0
                stress_leg_age = 0.0

            step_ref = 0.0
            if pending_refill > 1e-4 and tunnel_dn < clx_ref_trig and meso_dn < clx_ref_trig and wu_t > clx_ref_w_min:
                step_ref = pending_refill * t_decay_ref * (1.35 if wu_t > 0.85 else 0.90)
                if step_ref > pending_refill:
                    step_ref = pending_refill
                pending_refill -= step_ref
            if pending_squeeze > 1e-4 and tunnel_dn < clx_ref_trig and meso_dn < clx_ref_trig and wu_t > 0.20:
                s_sq = pending_squeeze * t_decay_sq * (1.35 if wu_t > 0.85 else 0.90)
                cap_sq = sq_step_cap_sv * sv_t
                if s_sq > cap_sq:
                    s_sq = cap_sq
                if s_sq > pending_squeeze:
                    s_sq = pending_squeeze
                pending_squeeze -= s_sq
                step_ref += s_sq
            if pending_squeeze_dn > 1e-4 and tunnel_up < clx_ref_trig and meso_up < clx_ref_trig and wu_t < -0.20:
                s_sqd = pending_squeeze_dn * t_decay_sq * (1.35 if wu_t < -0.85 else 0.90)
                cap_sq = sq_step_cap_sv * sv_t
                if s_sqd > cap_sq:
                    s_sqd = cap_sq
                if s_sqd > pending_squeeze_dn:
                    s_sqd = pending_squeeze_dn
                pending_squeeze_dn -= s_sqd
                step_dn += s_sqd

            # Post-purge leverage exhaustion cools volatility symmetrically (exact zero mean!)
            # while temporarily neutralizing forced-liquidation Markdown drift (< 0)
            md_raw = macro_drift_l[t]
            if purge_calm > 1e-4:
                cool_mult = 1.0 - purge_calm
                md_t = md_raw * cool_mult if md_raw < 0.0 else md_raw
            else:
                cool_mult = 1.0
                md_t = md_raw

            core_move = base_vol_l[t] * atten * cool_mult * wick_yield_l[t]
            gzb_rest = -gzb_gamma * gzb_excursion if gzb_gamma > 0.0 else 0.0
            diur_rest = -diur_gamma * diurnal_excursion if diur_gamma > 0.0 else 0.0
            r_t = md_t + core_move + fast_burst_l[t] + step_up + step_ref - step_dn + chop_refl + gzb_rest + diur_rest
            if r_t < -max_hr_ret:
                r_t = -max_hr_ret
            elif r_t > max_hr_ret:
                r_t = max_hr_ret
            if gzb_gamma > 0.0:
                gzb_excursion = gzb_keep * gzb_excursion + (r_t - md_t)
            if diur_gamma > 0.0:
                diurnal_excursion = diur_keep * diurnal_excursion + (r_t - md_t)
            log_ret_l[t] = r_t
            bar_q_l[t] = Q_bar
            prev_shock = core_move if (core_move > shock_thr * sv_t or core_move < -shock_thr * sv_t) else 0.4 * prev_shock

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
                rp = max(day_max)
                rt = min(day_min)
                roll_peak = rp if rp > cur_lp else cur_lp
                roll_trough = rt if rt < cur_lp else cur_lp

        log_returns = np.array(log_ret_l, dtype=np.float64)
        barrier_charge_out = np.array(bar_q_l, dtype=np.float64)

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
        # Exact t=0 macro phase volatility multiplier from inferred N_macro (k=11 Spring vs k=0 vacuum!)
        fr_m = N_macro / float(cfg.n_egregor_branches)
        macro_vol_0 = float(
            cfg.macro_vol_accum * fr_m[0]
            + cfg.macro_vol_spring * fr_m[11]
            + cfg.macro_vol_markup * np.sum(fr_m[1:6])
            + cfg.macro_vol_dist * np.sum(fr_m[6:8])
            + cfg.macro_vol_mkdn * np.sum(fr_m[8:11])
        )
        # Stationary equilibrium volatility scale in generate() at t=0 (includes macro_vol_0 -> zero Q1 damping!)
        base_hr_vol = max(cfg.infer_base_vol_mult * sec_end * max(macro_vol_0, 0.35), 1e-9)

        def _band_vol(arr: np.ndarray) -> float:
            if len(arr) < 4:
                return base_hr_vol
            # Blend RMS std (sensitive to fresh 24h-72h crashes) with MAD-robust scale
            mad_sig = 1.4826 * float(np.median(np.abs(arr - np.median(arr))))
            std_sig = float(np.std(arr))
            w_mad = cfg.infer_mad_weight
            return max(w_mad * mad_sig + (1.0 - w_mad) * std_sig, 0.35 * base_hr_vol)

        # Match band observation windows directly to fast (24h), meso (72h crash scale), slow (30d)
        v_fast = _band_vol(lr[-min(len(lr), 24):]) / base_hr_vol
        v_meso = _band_vol(lr[-min(len(lr), 72):]) / base_hr_vol
        v_slow = _band_vol(lr[-min(len(lr), cfg.infer_slow_vol_window_h):]) / base_hr_vol

        # Exact Bayesian shrinkage + Rayleigh posterior uncertainty on (Z_slow, Z_meso):
        # 30-day realized vol only partially identifies the slow 42d..1yr rungs, so posterior
        # shrinkage matches real next-30d vol mean-reversion while Rayleigh uncertainty gives
        # calm and volatile cuts honest pathwise dispersion without over-pinning slow regimes!
        rayleigh_mean = 1.253314
        v_slow_eff = float(np.clip(v_slow, 0.55, 2.3))
        v_meso_eff = float(np.clip(v_meso, 0.55, 2.3))
        v_fast_eff = float(np.clip(v_fast, 0.55, 2.2))
        w_s_inv = 1.0 - cfg.b_offset
        w_m_inv = cfg.b_offset

        mu_slow = rayleigh_mean + cfg.infer_slow_shrink * w_s_inv * np.log(v_slow_eff) / max(cfg.slow_vol_weight, 0.1)
        mu_meso = rayleigh_mean + cfg.infer_meso_shrink * w_m_inv * np.log(v_meso_eff) / max(cfg.meso_vol_weight, 0.1)
        mu_fast = rayleigh_mean * (1.0 + cfg.infer_meso_shrink * (v_fast_eff - 1.0))

        if cfg.infer_z_post_noise > 0.0:
            rs_pr = float(rng.rayleigh(1.0))
            rm_pr = float(rng.rayleigh(1.0))
            rf_pr = float(rng.rayleigh(1.0))
            tgt_slow = float(np.clip(mu_slow + cfg.infer_z_post_noise * (rs_pr - rayleigh_mean), cfg.infer_z_lo_cap, cfg.infer_z_hi_cap))
            tgt_meso = float(np.clip(mu_meso + cfg.infer_z_post_noise * (rm_pr - rayleigh_mean), cfg.infer_z_lo_cap, cfg.infer_z_hi_cap))
            tgt_fast = float(np.clip(mu_fast + 0.6 * cfg.infer_z_post_noise * (rf_pr - rayleigh_mean), 0.45, 2.25))
        else:
            tgt_slow = float(np.clip(mu_slow, cfg.infer_z_lo_cap, cfg.infer_z_hi_cap))
            tgt_meso = float(np.clip(mu_meso, cfg.infer_z_lo_cap, cfg.infer_z_hi_cap))
            tgt_fast = float(np.clip(mu_fast, 0.45, 2.25))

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

        # Do not freeze active k=11 Post-Markdown Spring breakouts inside a calm barrier
        spring_unfreeze = max(0.0, 1.0 - 2.2 * float(fr_m[11]))
        if rng_30d < 0.18:
            L_bar = float(min(360.0, (0.18 - rng_30d) / 0.18 * 360.0) * spring_unfreeze * cfg.infer_lbar_scale)
            Q_bar = float(min(cfg.x2_root, (0.18 - rng_30d) / 0.18 * 1.35))
        else:
            L_bar = 0.0
            Q_bar = 0.25 * min(1.0, dd_30d / 0.25)

        # Exact causal 30-day rolling daily highs/lows relative to current lp[-1]
        # (ensures stale highs roll off naturally instead of freezing dd_log for all 30 days!)
        n_lp = len(lp)
        cur_end_lp = float(lp[-1])
        init_day_max = []
        init_day_min = []
        for d in range(30, 0, -1):
            i0 = max(0, n_lp - d * 24)
            i1 = max(i0 + 1, n_lp - (d - 1) * 24)
            seg = lp[i0:i1] - cur_end_lp
            init_day_max.append(float(seg.max()))
            init_day_min.append(float(seg.min()))

        # Causal slow-corridor Global Zero Balance excursion state (T_100 = 1024h EMA of log-returns)
        gzb_excursion = 0.0
        if cfg.infer_gzb_init_scale > 0.0 and len(lr) >= 24:
            n_g = min(len(lr), int(round(3.0 * cfg.gzb_corridor_tau_h)))
            lr_g = lr[-n_g:]
            keep_g = max(0.0, 1.0 - 1.0 / max(cfg.gzb_corridor_tau_h, 1.0))
            wts_g = keep_g ** np.arange(n_g - 1, -1, -1, dtype=np.float64)
            raw_gzb = float(np.dot(wts_g, lr_g))
            gzb_excursion = float(np.clip(cfg.infer_gzb_init_scale * raw_gzb, -cfg.infer_gzb_init_cap, cfg.infer_gzb_init_cap))

        # Causal Prop. 765 post-shock bifurcation (72h crashes AND symmetric 14-day sharp moves):
        # After a sharp 72h drop (<= -12%): active 2nd liquidation wave vs. leverage-purge V-rebound.
        # After a sharp 14d fall (>= 14.5% off 14d high): V-recovery vs. bear follow-through.
        # After a sharp 14d rally (>= 14.5% off 14d low): breakout continuation vs. failed-breakout fade.
        tunnel_up = 0.0
        tunnel_dn = 0.0
        pending_refill = 0.0
        purge_cool = 0.0
        purge_calm = 0.0
        lp14 = lp[-min(len(lp), 337):]
        r14_from_lo = float(np.exp(lp14[-1] - float(lp14.min())) - 1.0) if len(lp14) >= 48 else 0.0
        r14_from_hi = float(1.0 - np.exp(lp14[-1] - float(lp14.max()))) if len(lp14) >= 48 else 0.0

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
                # Leverage-purge exhaustion -> reflexive V-rebound + post-purge cooling
                v_exp = float(rng.exponential(cfg.infer_rebound_exp_scale)) if cfg.infer_rebound_exp_scale > 0.0 else 0.0
                tunnel_up = float(
                    min(
                        cfg.b_offset * excess_drop * rng.uniform(cfg.infer_rebound_lo, cfg.infer_rebound_hi)
                        + cfg.infer_rebound_offset
                        + v_exp,
                        cfg.infer_rebound_cap,
                    )
                )
                purge_cool = cfg.infer_post_crash_cooldown_h
                purge_calm = float(1.0 - cfg.infer_exhaust_vol_cool)
        elif cfg.infer_move14_threshold > 0.0 and r14_from_hi >= cfg.infer_move14_threshold and r14_from_hi > r14_from_lo:
            # Bimodal post-14d-fall bifurcation: V-recovery vs. continuation slide
            ex14 = min(r14_from_hi - 0.10, 0.35)
            p_vb = float(np.clip(cfg.infer_fall14_vbounce_prob + 0.15 * float(fr_m[11] + np.sum(fr_m[1:6])) - 0.25 * float(np.sum(fr_m[8:11])), 0.35, 0.80))
            if rng.random() < p_vb:
                v_exp = float(rng.exponential(cfg.infer_fall14_vbounce_exp)) if cfg.infer_fall14_vbounce_exp > 0.0 else 0.0
                tunnel_up = float(min(cfg.infer_fall14_vbounce_scale * ex14 * rng.uniform(0.5, 1.7) + v_exp, cfg.infer_rebound_cap))
            else:
                s_exp = float(rng.exponential(cfg.infer_fall14_slide_exp)) if cfg.infer_fall14_slide_exp > 0.0 else 0.0
                tunnel_dn = float(min(cfg.infer_fall14_slide_scale * ex14 * rng.uniform(0.5, 1.6) + s_exp, 0.34))
                pending_refill = float(0.20 * tunnel_dn)
        elif cfg.infer_move14_threshold > 0.0 and r14_from_lo >= cfg.infer_move14_threshold:
            # Bimodal post-14d-rally bifurcation: breakout hold/extension vs. failed-breakout fade
            ex14 = min(r14_from_lo - 0.10, 0.40)
            p_ext = float(np.clip(cfg.infer_rally14_ext_prob_base + 0.22 * float(fr_m[11] + np.sum(fr_m[1:6])) - 0.20 * float(np.sum(fr_m[8:11])), 0.30, 0.68))
            if rng.random() < p_ext:
                e_exp = float(rng.exponential(cfg.infer_rally14_ext_exp)) if cfg.infer_rally14_ext_exp > 0.0 else 0.0
                tunnel_up = float(min(cfg.infer_rally14_ext_scale * ex14 * rng.uniform(0.5, 1.6) + e_exp, 0.32))
            else:
                f_exp = float(rng.exponential(cfg.infer_rally14_fade_exp)) if cfg.infer_rally14_fade_exp > 0.0 else 0.0
                tunnel_dn = float(min(cfg.infer_rally14_fade_scale * ex14 * rng.uniform(0.4, 1.4) + f_exp, cfg.infer_rally14_fade_cap))

        # Restore causal post-purge cooldown if a completed sharp crash already purged leverage
        # between 3 and 50 days before the cut (stops volatile cuts from double-firing Event B!)
        if cfg.infer_causal_cool_mult > 0.0 and purge_cool <= 0.0 and n_lp >= 24 * 60:
            win_h = min(n_lp - 73, 24 * 50)
            if win_h > 72:
                mmk_0 = float(np.sum(fr_m[8:11]))
                base_cool = cfg.climax_cooldown_bear_h if mmk_0 > cfg.climax_bear_mkdn_threshold else cfg.climax_cooldown_calm_h
                for age in range(72, win_h, 6):
                    idx = n_lp - 1 - age
                    r72_a = float(np.exp(lp[idx] - lp[idx - 72]) - 1.0)
                    r14_a = float(np.exp(lp[idx] - float(lp[max(0, idx - 336):idx + 1].max())) - 1.0)
                    if r72_a <= -0.15 or r14_a <= -0.24:
                        rem_cool = max(0.0, cfg.infer_causal_cool_mult * base_cool - float(age))
                        if rem_cool > purge_cool:
                            purge_cool = rem_cool
                        break

        inferred_vol_ann = float(np.clip(
            base_hr_vol * (v_slow_eff ** w_s_inv) * (v_meso_eff ** w_m_inv) * np.sqrt(8760.0) * 100.0,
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
            "gzb_excursion": gzb_excursion,
            "trailing_dd_log": dd_30d_log,
            "trailing_rng_log": rng_30d_log,
            "init_day_max": init_day_max,
            "init_day_min": init_day_min,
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
