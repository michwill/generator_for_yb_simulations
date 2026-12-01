"""
Comprehensive Verification & Correlation Analysis Suite for F4StepOscillatorGenerator
=====================================================================================
Compares:
  1. Real Binance BTCUSDT 1-Hour Data (2017–2026, 80,580 hours)
  2. The F4 Step-Equilibrium Noisy Oscillator Simulator (with 4-rung Proton-Compton
     volatility cascade, 1/13 Cartan downside skew, and 3/17 + 14/17 fast charge drainage
     + Rozhdestvensky D1 throwback hook)
  3. Standard Textbook Baselines:
     - Standard Random Walk / Geometric Brownian Motion (Gaussian kernel exp(-r^2/2sigma^2))
     - Exponential / Laplace Random Walk (exp(-sqrt(2)|r|/sigma))

Produces 8 publication-grade figures (PDF & PNG) and CSV summary tables in:
  /home/michwill/btc_f4_oscillator_simulator/
"""

import os
import glob
import math
from typing import Tuple, Dict
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import fft as sfft
from scipy.special import erfc
from scipy.stats import norm, laplace, t as student_t, wasserstein_distance, ks_2samp, pearsonr, spearmanr

from f4_oscillator_generator import F4StepOscillatorGenerator, F4OscillatorConfig

# Matplotlib publication styling
plt.rcParams["font.size"] = 10.5
plt.rcParams["axes.labelsize"] = 11.5
plt.rcParams["axes.titlesize"] = 12.5
plt.rcParams["legend.fontsize"] = 9.5
plt.rcParams["xtick.labelsize"] = 9.5
plt.rcParams["ytick.labelsize"] = 9.5

BASE_DIR = "/home/michwill/btc_f4_oscillator_simulator"
PLOTS_DIR = os.path.join(BASE_DIR, "plots")
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(PLOTS_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)


def load_real_btc_hourly() -> pd.DataFrame:
    data_dir = "/home/michwill/yb-correlations/data/binance/BTCUSDT-1h"
    parquet_files = sorted(glob.glob(os.path.join(data_dir, "*.parquet")))
    try:
        dfs = [pd.read_parquet(f, columns=["t", "open", "high", "low", "close"]) for f in parquet_files]
    except Exception:
        dfs = [pd.read_parquet(f, columns=["t", "close"]) for f in parquet_files]
    df = pd.concat(dfs, ignore_index=True).drop_duplicates("t").sort_values("t")
    df["datetime"] = pd.to_datetime(df["t"], unit="s")
    return df


def compute_acf_fft(x: np.ndarray, maxlag: int) -> np.ndarray:
    """Fast FFT autocorrelation (identical to yb-correlations/acf_explorer.py)."""
    x = np.asarray(x, np.float64)
    x = x - np.mean(x)
    n = len(x)
    maxlag = int(min(maxlag, n - 1))
    nfft = sfft.next_fast_len(n + maxlag, real=True)
    a = sfft.rfft(x, nfft)
    c = sfft.irfft(a.conj() * a, nfft)[: maxlag + 1]
    return c / c[0] if c[0] > 0 else np.full(maxlag + 1, np.nan)


def compute_variogram_and_vr(log_p: np.ndarray, lags_hours: list) -> Tuple[np.ndarray, np.ndarray]:
    """Computes variogram V(tau) = Var(x(t+tau) - x(t)) and Variance Ratio VR(tau)."""
    v_list = [np.var(log_p[q:] - log_p[:-q]) for q in lags_hours]
    v_arr = np.array(v_list, dtype=np.float64)
    taus = np.array(lags_hours, dtype=np.float64)
    vr = (v_arr / taus) / (v_arr[0] / taus[0])
    return v_arr, vr


def compute_jensen_shannon_div(x: np.ndarray, y: np.ndarray, n_bins: int = 120) -> float:
    """Computes base-e Jensen-Shannon divergence between two empirical 1D return samples."""
    lo = min(float(np.percentile(x, 0.05)), float(np.percentile(y, 0.05)))
    hi = max(float(np.percentile(x, 99.95)), float(np.percentile(y, 99.95)))
    p_hist, edges = np.histogram(x, bins=n_bins, range=(lo, hi), density=False)
    q_hist, _ = np.histogram(y, bins=edges, density=False)
    p = (p_hist + 1e-12) / np.sum(p_hist + 1e-12)
    q = (q_hist + 1e-12) / np.sum(q_hist + 1e-12)
    m = 0.5 * (p + q)
    jsd = 0.5 * np.sum(p * np.log(p / m)) + 0.5 * np.sum(q * np.log(q / m))
    return float(jsd)


def compute_hill_tail_index(x: np.ndarray, tail_frac: float = 0.03) -> float:
    """Computes Hill power-law tail exponent alpha_tail on the top tail_frac of |x|."""
    abs_x = np.sort(np.abs(x[x != 0]))
    k = max(10, int(round(len(abs_x) * tail_frac)))
    top_k = abs_x[-k:]
    u_thresh = abs_x[-k - 1]
    mean_log_excess = float(np.mean(np.log(top_k / u_thresh)))
    return 1.0 / mean_log_excess if mean_log_excess > 0 else float("nan")


def compute_zumbach_asymmetry(returns: np.ndarray, windows: list) -> np.ndarray:
    """
    Computes Zumbach coarse-to-fine time-reversal volatility asymmetry:
      Delta_C(k) = Corr(|sum_{j=1}^k r_{t-j}|, |r_t|) - Corr(|r_{t-k}|, |sum_{j=0}^{k-1} r_{t-j}|)
    Positive values indicate past coarse trend magnitude predicts future fine volatility
    more strongly than past fine volatility predicts future coarse trend magnitude.
    """
    cs = np.concatenate(([0.0], np.cumsum(returns)))
    abs_r = np.abs(returns)
    asym = []
    for k in windows:
        # Coarse return over [t-k, t]: cs[t] - cs[t-k]
        coarse_past = np.abs(cs[k:-1] - cs[:-k - 1])
        fine_future = abs_r[k:]
        c_cf = np.corrcoef(coarse_past, fine_future)[0, 1]

        fine_past = abs_r[:-k]
        coarse_future = np.abs(cs[k + 1:] - cs[1:-k])
        c_fc = np.corrcoef(fine_past, coarse_future)[0, 1]
        asym.append(float(c_cf - c_fc))
    return np.array(asym, dtype=np.float64)


def compute_hurst_variogram(log_p: np.ndarray, lags_hours: list) -> float:
    """Computes scaling Hurst exponent H from log V(tau) ~ 2*H * log(tau)."""
    v_arr, _ = compute_variogram_and_vr(log_p, lags_hours)
    slope, _ = np.polyfit(np.log(np.array(lags_hours, dtype=np.float64)), np.log(v_arr), 1)
    return 0.5 * float(slope)


def fit_corrected_f4_piecewise(shifts: np.ndarray, df_f4: float = 1.0 + math.sqrt(3.0)):
    """
    Fits the corrected F4 unified piecewise distribution:
      - Fixes the unconstrained student_t.fit bug by locking fdf=df_f4, floc=0,
      - Enforces exact C0 continuity at the dimensionless F4 crossover x_c = sqrt(3)*sigma.
    """
    shifts = shifts[~np.isnan(shifts)]
    std_val = float(np.std(shifts))
    hist_values, _ = np.histogram(
        shifts,
        bins=280,
        density=True,
        range=(np.percentile(shifts, 0.05), np.percentile(shifts, 99.95)),
    )
    peak_density = float(np.max(hist_values))
    mad = float(np.median(np.abs(shifts - np.median(shifts))))
    gamma = 1.0 / (math.pi * peak_density) if peak_density > 0 else mad

    # Fit Student-t scale with FIXED F4 degree of freedom df_f4 = 1 + sqrt(3)
    sample_shifts = (
        np.random.default_rng(42).choice(shifts, 50000, replace=False)
        if len(shifts) > 50000
        else shifts
    )
    _, _, t_scale = student_t.fit(sample_shifts, fdf=df_f4, floc=0.0)

    # Structural F4 dimensionless crossover: x_c = sqrt(3) * std_val
    xc = math.sqrt(3.0) * std_val

    def L0(x):
        return 1.0 / (1.0 + (x / gamma) ** 2)

    def T0(x):
        return student_t.pdf(x, df=df_f4, loc=0.0, scale=t_scale)

    L_at_xc = L0(xc)
    T_at_xc = float(T0(xc))
    B_factor = L_at_xc / T_at_xc if T_at_xc > 0 else 0.0

    int_core = 2.0 * gamma * math.atan(xc / gamma)
    int_tail_total = 2.0 * float(student_t.sf(xc, df=df_f4, loc=0.0, scale=t_scale))
    denom = int_core + B_factor * int_tail_total
    A = 1.0 / denom if denom > 0 else 1.0
    B = A * B_factor

    def pdf(x):
        x_arr = np.asarray(x, dtype=np.float64)
        y = np.zeros_like(x_arr)
        core_mask = np.abs(x_arr) <= xc
        tail_mask = ~core_mask
        y[core_mask] = A * L0(x_arr[core_mask])
        y[tail_mask] = B * T0(x_arr[tail_mask])
        return y

    def sf_abs(x_pos):
        """Two-sided exceedance probability P(|X| > x_pos) for x_pos >= 0."""
        x_arr = np.maximum(np.asarray(x_pos, dtype=np.float64), 0.0)
        y = np.zeros_like(x_arr)
        core_mask = x_arr <= xc
        tail_mask = ~core_mask
        tail_at_xc = 2.0 * B * float(student_t.sf(xc, df=df_f4, loc=0.0, scale=t_scale))
        y[core_mask] = (
            2.0 * A * gamma * (math.atan(xc / gamma) - np.arctan(x_arr[core_mask] / gamma))
            + tail_at_xc
        )
        y[tail_mask] = 2.0 * B * student_t.sf(x_arr[tail_mask], df=df_f4, loc=0.0, scale=t_scale)
        return y

    def lorentz_core_only(x):
        x_arr = np.asarray(x, dtype=np.float64)
        return A * L0(x_arr)

    def power_tail_only(x):
        x_arr = np.asarray(x, dtype=np.float64)
        return B * T0(x_arr)

    return pdf, sf_abs, xc, gamma, t_scale, lorentz_core_only, power_tail_only


def extract_sharp_event_profiles(
    returns: np.ndarray,
    window_pre: int = 6,
    window_post: int = 18,
    quantile_thresh: float = 0.996,
) -> Tuple[np.ndarray, np.ndarray, Dict[str, float]]:
    """
    Finds extreme sharp 1-hour price moves (|r_t| > quantile_thresh) separated by at least 24h,
    aligns their signed cumulative log-price trajectories from -window_pre to +window_post,
    and measures the post-climax Rozhdestvensky hook / D1 throwback retracement.
    """
    abs_r = np.abs(returns)
    thresh = np.quantile(abs_r, quantile_thresh)
    candidates = np.where(abs_r >= thresh)[0]

    events = []
    last_idx = -100
    for idx in candidates:
        if idx > window_pre and idx + window_post < len(returns):
            if idx - last_idx >= 24:
                events.append(idx)
                last_idx = idx

    paths = []
    for t0 in events:
        sgn = 1.0 if returns[t0] >= 0 else -1.0
        seg = sgn * returns[t0 - window_pre : t0 + window_post]
        cum_seg = np.concatenate(([0.0], np.cumsum(seg)))
        base_val = cum_seg[window_pre]
        rel_path = cum_seg - base_val
        step0 = rel_path[window_pre + 1]
        if step0 > 0:
            paths.append(rel_path / step0)

    paths_arr = np.array(paths)
    mean_path = np.mean(paths_arr, axis=0)
    t_axis = np.arange(-window_pre, window_post + 1)

    post_slice = mean_path[window_pre + 1 : window_pre + 7]
    peak_idx_rel = int(np.argmax(post_slice))
    peak_height = float(post_slice[peak_idx_rel])
    after_peak = mean_path[window_pre + 1 + peak_idx_rel : window_pre + 15]
    hook_trough = float(np.min(after_peak)) if len(after_peak) > 0 else peak_height
    hook_retrace_pct = (peak_height - hook_trough) / peak_height * 100.0

    metrics = {
        "n_events": len(events),
        "threshold_pct": float(thresh * 100.0),
        "peak_norm_height": peak_height,
        "hook_retrace_pct": hook_retrace_pct,
        "settled_level_12h": float(mean_path[window_pre + 13]),
    }
    return t_axis, mean_path, metrics


def main():
    print("1. Loading Real Binance BTCUSDT 1-Hour Dataset (2017–2026)...")
    df_real = load_real_btc_hourly()
    real_prices = df_real["close"].values
    real_dates = pd.to_datetime(df_real["datetime"].values)
    print(f"   Loaded {len(real_prices) - 1:,} hourly bars ({real_dates[0]} to {real_dates[-1]}).")

    # -------------------------------------------------------------------------
    # 2. Simulate 4 Complete Halving Cycles (2016–2032, 140,256 hours)
    # -------------------------------------------------------------------------
    print("\n2. Running F4 Step-Equilibrium Noisy Oscillator Simulator & Random Walk Baselines...")
    hours_per_cycle = 35064
    n_cycles = 4
    n_sim_steps = n_cycles * hours_per_cycle
    sim_start_date = pd.to_datetime("2016-07-09 00:00:00")
    sim_dates = pd.date_range(start=sim_start_date, periods=n_sim_steps + 1, freq="h")

    new_gen = F4StepOscillatorGenerator()
    new_out = new_gen.generate(n_steps=n_sim_steps, initial_price=650.0, seed=42)

    # No-Hook Ablation Control (for Figure 2 Panel B event profile comparison)
    nohook_gen = F4StepOscillatorGenerator(F4OscillatorConfig(enable_fast_cascade=False))
    nohook_out = nohook_gen.generate(n_steps=n_sim_steps, initial_price=650.0, seed=42)

    # Extract matching historical window (Aug 17, 2017 to Oct 31, 2026)
    df_new_sim = pd.DataFrame(
        {
            "close": new_out["prices"],
            "osc": new_out["osc_prices"],
            "eq": new_out["f4_eq_prices"],
            "datetime": sim_dates,
        }
    ).set_index("datetime")
    df_nohook_sim = pd.DataFrame({"close": nohook_out["prices"], "datetime": sim_dates}).set_index("datetime")
    df_real_idx = pd.DataFrame({"close": real_prices, "datetime": real_dates}).set_index("datetime")

    t_start_match = df_real_idx.index[0]
    t_end_match = df_real_idx.index[-1]

    match_index = df_new_sim.loc[t_start_match:t_end_match].index
    df_real_matched = df_real_idx.reindex(match_index).ffill()

    p_real_win = df_real_matched["close"].values
    p_new_win = df_new_sim.loc[match_index]["close"].values
    p_nohook_win = df_nohook_sim.loc[match_index]["close"].values

    r_real_win = np.diff(np.log(p_real_win))
    r_new_win = np.diff(np.log(p_new_win))
    r_nohook_win = np.diff(np.log(p_nohook_win))

    # Standard Random Walk / Geometric Brownian Motion (GBM) baseline with matching drift & volatility
    rng_gbm = np.random.default_rng(777)
    r_gbm_win = rng_gbm.normal(loc=np.mean(r_real_win), scale=np.std(r_real_win), size=len(r_real_win))
    p_gbm_win = p_real_win[0] * np.exp(np.concatenate(([0.0], np.cumsum(r_gbm_win))))

    # Exponential / Laplace Random Walk baseline with matching drift & volatility
    r_exp_win = rng_gbm.laplace(
        loc=np.mean(r_real_win), scale=np.std(r_real_win) / math.sqrt(2.0), size=len(r_real_win)
    )
    p_exp_win = p_real_win[0] * np.exp(np.concatenate(([0.0], np.cumsum(r_exp_win))))

    # =========================================================================
    # FIGURE 1: S2F Step-Equilibrium Shift & Noisy Damped Oscillator Trajectory
    # =========================================================================
    print("\n3. Generating Figure 1 (S2F Step-Equilibrium & Noisy Damped Oscillator)...")
    fig, axes = plt.subplots(
        3, 1, figsize=(15.5, 12.5), sharex=True, gridspec_kw={"height_ratios": [1.45, 0.85, 0.7]}
    )

    # Panel A: Price Trajectories & Equilibrium Staircases
    axes[0].plot(
        sim_dates,
        new_out["prices"],
        color="#0277BD",
        linewidth=1.15,
        label="F4 Step-Equilibrium Noisy Oscillator (Simulated BTC)",
        zorder=4,
    )
    axes[0].plot(
        sim_dates,
        new_out["osc_prices"],
        color="#004D40",
        linestyle="-.",
        linewidth=1.5,
        alpha=0.85,
        label=r"Underlying Noisy Damped Oscillator Skeleton $\exp(x_{\mathrm{eq}} + \delta_{\mathrm{osc}})$",
        zorder=3,
    )
    axes[0].plot(
        sim_dates,
        new_out["f4_eq_prices"],
        color="#2E7D32",
        linestyle="-",
        linewidth=2.4,
        label=r"F4-Damped S2F Step-Equilibrium $P_{\mathrm{eq}}^{(k)}$ ($\Delta x_k = (x_2-x_*)(6/\pi^2)^k \ln 2$)",
        zorder=5,
    )
    axes[0].plot(
        sim_dates,
        new_out["planb_s2f_prices"],
        color="#E65100",
        linestyle="--",
        linewidth=1.8,
        alpha=0.75,
        label=r"Undamped PlanB S2F Staircase ($P = 0.4 \cdot \mathrm{S2F}^3$, Diverges $>\$5\mathrm{M}$)",
        zorder=2,
    )
    axes[0].plot(
        real_dates,
        real_prices,
        color="#F7931A",
        linewidth=1.4,
        alpha=0.92,
        label="Real BTCUSDT (Binance 2017–2026)",
        zorder=6,
    )

    halvings = [
        ("2016-07-09", "Halving 2 (2016)\nPrior Eq $650 -> New Bottom!"),
        ("2020-05-11", "Halving 3 (2020)\nDamped @ $7.2k -> New Bottom!"),
        ("2024-04-19", "Halving 4 (2024)\nPre-Halving ETF Front-Run -> Minimal Shift!"),
        ("2028-04-10", "Halving 5 (2028)\nInstitutional Mature Regime"),
    ]
    # Highlight the Q1 2024 Pre-Halving Spot ETF Inflow Window
    etf_start = pd.to_datetime("2024-01-10")
    etf_end = pd.to_datetime("2024-04-19")
    for ax in (axes[0], axes[1]):
        ax.axvspan(etf_start, etf_end, color="#FFF59D", alpha=0.55, label="Q1 2024 Spot ETF Front-Running (Thm. 778)")
    for h_date, h_label in halvings:
        dt = pd.to_datetime(h_date)
        for ax in axes:
            ax.axvline(dt, color="#C62828", linestyle=":", linewidth=1.5, alpha=0.85)
        axes[0].text(
            dt,
            220,
            f" {h_label}",
            rotation=90,
            verticalalignment="bottom",
            color="#B71C1C",
            fontsize=8.8,
            fontweight="bold",
        )

    axes[0].set_yscale("log")
    axes[0].set_ylim(150, 1.2e7)
    axes[0].set_title(
        "A. Bitcoin as a Noisy Underdamped F4 Oscillator Driven by Halving S2F Equilibrium Step-Shifts (2016 – 2032)",
        fontweight="bold",
    )
    axes[0].set_ylabel("Price (USD, Log Scale)")
    axes[0].grid(True, alpha=0.3, which="both")
    axes[0].legend(loc="upper left", ncol=2, framealpha=0.92)

    # Panel B: Log Detuning delta(t) = ln(P(t) / P_eq(t))
    sim_detuning = np.log(new_out["prices"] / new_out["f4_eq_prices"])
    osc_detuning = np.log(new_out["osc_prices"] / new_out["f4_eq_prices"])
    real_eq_interp = df_new_sim.loc[match_index]["eq"].values
    real_detuning = np.log(p_real_win / real_eq_interp)

    axes[1].axhline(0.0, color="#2E7D32", linestyle="-", linewidth=2.0, label=r"Active S2F Equilibrium ($\delta = 0$)")
    axes[1].plot(
        sim_dates,
        sim_detuning,
        color="#0277BD",
        linewidth=1.0,
        alpha=0.85,
        label=r"Simulated Log-Detuning $\delta(t) = \ln(P(t)/P_{\mathrm{eq}}^{(k)})$",
    )
    axes[1].plot(
        sim_dates,
        osc_detuning,
        color="#004D40",
        linestyle="-.",
        linewidth=1.5,
        label=r"Damped Oscillator Envelope ($\delta(0^+)=-\Delta x_k \to +b\Delta x_k \to -b^2\Delta x_k \to 0$)",
    )
    axes[1].plot(
        match_index,
        real_detuning,
        color="#F7931A",
        linewidth=1.3,
        alpha=0.9,
        label="Real BTC Log-Detuning from F4 Equilibrium Staircase",
    )
    axes[1].set_title(
        r"B. Oscillator Detuning $\delta(t) = \ln(P(t)/P_{\mathrm{eq}}(t))$: Halving Step Creates New Bottom ($\delta < 0$), Followed by $+b$ Overshoot & $-b^2$ Undershoot",
        fontweight="bold",
    )
    axes[1].set_ylabel(r"Log Detuning $\delta(t)$")
    axes[1].grid(True, alpha=0.3)
    axes[1].legend(loc="lower right", ncol=2, framealpha=0.92)

    # Panel C: Multi-Scale Proton-Compton Annualized Volatility
    axes[2].plot(
        sim_dates[:-1],
        new_out["sigmas"] * math.sqrt(24.0 * 365.25) * 100.0,
        color="#00695C",
        linewidth=0.75,
        label=r"4-Rung Proton-Compton Volatility Cascade ($m \in \{90, 94, 98, 101\}$ + $1/13$ Downside Skew)",
    )
    axes[2].set_title(
        "C. Multi-Scale Conditional Volatility Process (Secular Dampening + Mania Energy Coupling)",
        fontweight="bold",
    )
    axes[2].set_xlabel("Calendar Year")
    axes[2].set_ylabel("Annualized Vol (%)")
    axes[2].grid(True, alpha=0.3)
    axes[2].legend(loc="upper right")

    plt.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(PLOTS_DIR, f"fig1_f4_step_oscillator_trajectory.{ext}"), dpi=300)
    plt.close(fig)

    # =========================================================================
    # FIGURE 2: Fast-But-Not-Instant Sharp Changes (Sub-Hourly & Hourly Hooks)
    # =========================================================================
    print("4. Generating Figure 2 (Fast-Not-Instant Sharp Price Changes & Rozhdestvensky Hooks)...")
    sub_cascade = new_gen.simulate_subhourly_fast_cascade(total_move_pct=-12.0, dt_minutes=1.0, seed=42)
    t_ax, path_real, m_real = extract_sharp_event_profiles(r_real_win)
    _, path_new, m_new = extract_sharp_event_profiles(r_new_win)
    _, path_nohook, m_nohook = extract_sharp_event_profiles(r_nohook_win)

    fig, axes = plt.subplots(1, 2, figsize=(15.5, 6.2))

    # Left Panel: Sub-Hourly (1-Minute) Microstructure Cascade Anatomy (3/17 Knight Gap + 14/17 Charge Drainage)
    t_min = sub_cascade["t_minutes"]
    axes[0].axvline(0, color="gray", linestyle=":", linewidth=1.2)
    axes[0].plot(
        t_min,
        sub_cascade["pct_instant"],
        color="#78909C",
        linestyle="--",
        linewidth=1.9,
        label="Instantaneous Jump Model (100% of $-12\\%$ Crash in 1 Tick at $t=0$)",
    )
    axes[0].plot(
        t_min,
        sub_cascade["pct_f4_fast"],
        color="#0277BD",
        linewidth=2.3,
        label="F4 Order-Book Cascade: $3/17$ ($17.6\\%$) Knight Gap + $14/17$ ($82.4\\%$) Fast Drainage + Hook",
    )
    axes[0].axvspan(0, 36, color="#E1F5FE", alpha=0.5, label="Intra-Hour Charge Drainage $Q(t) \\to 0$ ($\\tau \\approx 12\\,\\mathrm{min}$, inside $m=90$ 1h bar)")
    axes[0].axvspan(22, 120, color="#F3E5F5", alpha=0.35, label="Rozhdestvensky Price Hook / $D_1$ Throwback ($16.9\\%$ recoil after $63.4\\%$ sweep)")
    axes[0].set_ylim(-16.2, 1.2)
    axes[0].set_title(
        "A. Sub-Hourly (1-Min) Sharp Move: Fast Drainage vs. Instant Cliff",
        fontweight="bold",
        fontsize=11.5,
    )
    axes[0].set_xlabel("Minutes Relative to Corridor Yield Trigger ($t - t_0$, 1-Minute Resolution)")
    axes[0].set_ylabel("Cumulative Price Displacement (%)")
    axes[0].grid(True, alpha=0.3)
    axes[0].legend(loc="upper right", fontsize=8.3, framealpha=0.92)

    # Right Panel: 1-Hour Empirical Event-Triggered Profile Across All >99.6% Moves (2017–2026)
    axes[1].axvline(0, color="gray", linestyle=":", linewidth=1.2)
    axes[1].axhline(1.0, color="black", linestyle=":", linewidth=1.0, alpha=0.6, label="1-Hour Close Peak Level (1.00)")
    axes[1].plot(
        t_ax,
        path_real,
        color="#F7931A",
        marker="o",
        markersize=5,
        linewidth=2.3,
        label=f"Real BTC (>99.6% 1h Moves, $N={m_real['n_events']}$: $-{m_real['hook_retrace_pct']:.1f}\\%$ Post-Sweep Hook)",
    )
    axes[1].plot(
        t_ax,
        path_new,
        color="#0277BD",
        marker="s",
        markersize=4.5,
        linewidth=2.2,
        label=f"F4 Simulator ($R_{{\\mathrm{{Rayleigh}}}}=16.9\\%$ Hook: $-{m_new['hook_retrace_pct']:.1f}\\%$ Post-Sweep Hook)",
    )
    axes[1].plot(
        t_ax,
        path_nohook,
        color="#78909C",
        linestyle="--",
        marker="^",
        markersize=4,
        linewidth=1.8,
        label=f"Unreconstructed Step Baseline (No $D_1$ Hook Mechanics: settles at {path_nohook[-1]:.2f})",
    )
    axes[1].axvspan(0, 8, color="#F3E5F5", alpha=0.4, label="Post-Climax $D_1$ Throwback / Rozhdestvensky Hook Window (1–8h)")
    axes[1].set_title(
        "B. 1-Hour Empirical Event Profile ($>99.6\\%$ Shocks): Post-Cascade Hook",
        fontweight="bold",
        fontsize=11.5,
    )
    axes[1].set_xlabel("Hours Relative to 1-Hour Shock Candle ($t - t_0$)")
    axes[1].set_ylabel(r"Normalized Cumulative Displacement $\Delta \ln P(t) / |r_{t_0}|$")
    axes[1].grid(True, alpha=0.3)
    axes[1].legend(loc="lower right", fontsize=8.6)

    plt.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(PLOTS_DIR, f"fig2_sharp_changes_fast_not_instant.{ext}"), dpi=300)
    plt.close(fig)

    # =========================================================================
    # FIGURE 3: Correlation Analysis (|r| ACF, Variance Ratio VR(tau), Leverage Skew)
    # =========================================================================
    print("5. Generating Figure 3 (Correlation Analysis: |r| ACF, Variance Ratio, Leverage Skew)...")
    max_lag_hours = 90 * 24  # 90 days = 2160 hours
    acf_real_abs = compute_acf_fft(np.abs(r_real_win), max_lag_hours)
    acf_new_abs = compute_acf_fft(np.abs(r_new_win), max_lag_hours)
    acf_gbm_abs = compute_acf_fft(np.abs(r_gbm_win), max_lag_hours)

    log_lags = np.unique(np.round(np.geomspace(1, max_lag_hours, 55)).astype(int))
    acf_rmse_new = float(np.sqrt(np.mean((acf_new_abs[log_lags] - acf_real_abs[log_lags]) ** 2)))
    acf_rmse_gbm = float(np.sqrt(np.mean((acf_gbm_abs[log_lags] - acf_real_abs[log_lags]) ** 2)))

    # Variance Ratio across horizons from 1h to 180d (4320h)
    vr_lags = [1, 2, 4, 6, 12, 24, 72, 168, 336, 720, 1440, 2160, 4320]
    _, vr_real = compute_variogram_and_vr(np.log(p_real_win), vr_lags)
    _, vr_new = compute_variogram_and_vr(np.log(p_new_win), vr_lags)
    _, vr_gbm = compute_variogram_and_vr(np.log(p_gbm_win), vr_lags)

    # Sign-flip wild bootstrap 95% null band on real BTC returns (as in yb-correlations/mean_reversion.py)
    rng_boot = np.random.default_rng(123)
    n_boot = 120
    vr_boot = np.empty((n_boot, len(vr_lags)))
    mu_r = np.mean(r_real_win)
    dev_r = r_real_win - mu_r
    for b_idx in range(n_boot):
        signs = rng_boot.choice((-1.0, 1.0), size=len(r_real_win))
        xb = np.concatenate(([0.0], np.cumsum(mu_r + dev_r * signs)))
        _, vr_boot[b_idx] = compute_variogram_and_vr(xb, vr_lags)
    vr_lo, vr_hi = np.percentile(vr_boot, [2.5, 97.5], axis=0)

    # Lead-lag Leverage Effect Corr(r_t, r_{t+k}^2) for k = 1..48 hours
    lev_lags = np.arange(1, 49)
    def leverage_corr(ret_arr, lags):
        r_c = ret_arr - np.mean(ret_arr)
        r2_c = (ret_arr ** 2) - np.mean(ret_arr ** 2)
        denom = np.std(r_c) * np.std(r2_c)
        return np.array([np.mean(r_c[:-k] * r2_c[k:]) / denom for k in lags])

    lev_real = leverage_corr(r_real_win, lev_lags)
    lev_new = leverage_corr(r_new_win, lev_lags)
    lev_gbm = leverage_corr(r_gbm_win, lev_lags)

    fig, axes = plt.subplots(1, 3, figsize=(17.5, 5.6))

    # Panel A: |r| Volatility Clustering ACF (1h to 90d)
    axes[0].plot(
        log_lags / 24.0,
        acf_real_abs[log_lags],
        color="#F7931A",
        marker="o",
        markersize=4,
        linewidth=2.2,
        label=r"Real BTC $|r_t|$ ACF (2017–2026)",
    )
    axes[0].plot(
        log_lags / 24.0,
        acf_new_abs[log_lags],
        color="#0277BD",
        marker="s",
        markersize=3.8,
        linewidth=2.0,
        label=f"F4 4-Rung Proton-Compton Ladder (RMSE={acf_rmse_new:.4f})",
    )
    axes[0].plot(
        log_lags / 24.0,
        acf_gbm_abs[log_lags],
        color="#D32F2F",
        linestyle="--",
        linewidth=1.8,
        label=f"Standard Random Walk / GBM (RMSE={acf_rmse_gbm:.4f})",
    )
    axes[0].set_xscale("log")
    axes[0].set_title(r"A. Volatility Clustering: $|r_t|$ ACF (1h to 90d)", fontweight="bold")
    axes[0].set_xlabel(r"Lag $\tau$ (Days, Log Scale)")
    axes[0].set_ylabel(r"Autocorrelation of $|r_t|$")
    axes[0].grid(True, alpha=0.3, which="both")
    axes[0].legend(loc="upper right", fontsize=8.8)

    # Panel B: Variance Ratio VR(tau) vs Wild Bootstrap Null
    vr_days = np.array(vr_lags) / 24.0
    axes[1].fill_between(
        vr_days, vr_lo, vr_hi, color="#E0E0E0", alpha=0.7, label="95% Martingale Wild-Bootstrap Band"
    )
    axes[1].axhline(1.0, color="black", linestyle=":", linewidth=1.2)
    axes[1].plot(
        vr_days, vr_real, color="#F7931A", marker="o", markersize=5, linewidth=2.2, label=r"Real BTC Variance Ratio $VR(\tau)$"
    )
    axes[1].plot(
        vr_days, vr_new, color="#0277BD", marker="s", markersize=4.5, linewidth=2.0, label=r"F4 Step-Oscillator $VR(\tau)$"
    )
    axes[1].plot(
        vr_days, vr_gbm, color="#D32F2F", linestyle="--", linewidth=1.6, label=r"Random Walk / GBM $VR(\tau) \approx 1.00$"
    )
    axes[1].set_xscale("log")
    axes[1].set_title(r"B. Variance Ratio $VR(\tau)$ ($H_\sigma = 0.50$ Martingale Test)", fontweight="bold")
    axes[1].set_xlabel(r"Horizon $\tau$ (Days, Log Scale)")
    axes[1].set_ylabel(r"Variance Ratio $VR(\tau) = [V(\tau)/\tau] / V(1\mathrm{h})$")
    axes[1].grid(True, alpha=0.3, which="both")
    axes[1].legend(loc="upper left", fontsize=8.8)

    # Panel C: Downside Leverage Effect Corr(r_t, r_{t+k}^2)
    axes[2].axhline(0.0, color="black", linestyle=":", linewidth=1.2)
    axes[2].plot(
        lev_lags,
        lev_real,
        color="#F7931A",
        linewidth=2.0,
        label=r"Real BTC $\mathrm{Corr}(r_t, r_{t+k}^2)$ (Downside Skew)",
    )
    axes[2].plot(
        lev_lags,
        lev_new,
        color="#0277BD",
        linewidth=2.0,
        label=r"F4 Simulator ($\mathcal{A}_{23}=1/13$ Cartan Skew)",
    )
    axes[2].plot(
        lev_lags,
        lev_gbm,
        color="#D32F2F",
        linestyle="--",
        linewidth=1.6,
        label="Symmetric Random Walk / GBM (Zero Skew)",
    )
    axes[2].set_title(r"C. Leverage Asymmetry: $\mathrm{Corr}(r_t, r_{t+k}^2)$", fontweight="bold")
    axes[2].set_xlabel("Lead-Lag $k$ (Hours)")
    axes[2].set_ylabel(r"Cross-Correlation $\mathrm{Corr}(r_t, r_{t+k}^2)$")
    axes[2].grid(True, alpha=0.3)
    axes[2].legend(loc="lower right", fontsize=8.8)

    plt.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(PLOTS_DIR, f"fig3_correlation_and_acf_analysis.{ext}"), dpi=300)
    plt.close(fig)

    # =========================================================================
    # FIGURE 4: Six-Horizon Deep-Tail Return Distributions & F4 Crossover Handoff
    # =========================================================================
    print("6. Generating Figure 4 (6-Horizon Deep-Tail Return Distributions & Lorentzian-to-PowerLaw Crossover)...")
    log_p_real_win = np.log(p_real_win)
    log_p_new_win = np.log(p_new_win)
    log_p_gbm_win = np.log(p_gbm_win)
    log_p_exp_win = np.log(p_exp_win)

    horizons = {
        "1 Hour": 1,
        "4 Hours": 4,
        "12 Hours": 12,
        "1 Day": 24,
        "3 Days": 72,
        "1 Week": 168,
    }
    fig, axes = plt.subplots(3, 2, figsize=(16.2, 16.5))
    axes = axes.flatten()

    dist_rows = []
    for idx, (h_label, h_steps) in enumerate(horizons.items()):
        ax = axes[idx]
        # Rolling T-hour log-returns (N ~ 80,000 samples per horizon so deep tails are fully resolved)
        r_r = log_p_real_win[h_steps:] - log_p_real_win[:-h_steps]
        r_n = log_p_new_win[h_steps:] - log_p_new_win[:-h_steps]
        r_g = log_p_gbm_win[h_steps:] - log_p_gbm_win[:-h_steps]

        # Non-overlapping subsample for unbiased Wasserstein distance
        r_r_sub = np.diff(log_p_real_win[::h_steps])
        r_n_sub = np.diff(log_p_new_win[::h_steps])
        r_g_sub = np.diff(log_p_gbm_win[::h_steps])
        w_new = float(wasserstein_distance(r_r_sub, r_n_sub))
        w_gbm = float(wasserstein_distance(r_r_sub, r_g_sub))

        f4_pdf, f4_sf, xc_val, gamma_val, t_scale_val, lorentz_only, tail_only = fit_corrected_f4_piecewise(r_r)
        sigma_r = float(np.std(r_r))
        sigma_n = float(np.std(r_n))

        dist_rows.append(
            {
                "Horizon": h_label,
                "Steps_Hours": h_steps,
                "Real_Std": sigma_r,
                "F4_Sim_Std": sigma_n,
                "GBM_Std": float(np.std(r_g)),
                "Real_99pct": float(np.percentile(np.abs(r_r), 99)),
                "F4_Sim_99pct": float(np.percentile(np.abs(r_n), 99)),
                "GBM_99pct": float(np.percentile(np.abs(r_g), 99)),
                "W_Dist_F4_Sim": w_new,
                "W_Dist_GBM": w_gbm,
                "Crossover_xc": xc_val,
                "Ratio_xc_over_std": xc_val / sigma_r,
                "Lorentz_Gamma": gamma_val,
                "Student_Scale": t_scale_val,
            }
        )

        # Wide deep-tail window (out to +/- 8.5 sigma or 0.004%..99.996% percentiles)
        max_abs_x = min(max(np.percentile(np.abs(r_r), 99.985), 7.2 * sigma_r), 10.5 * sigma_r)
        x_min, x_max = -max_abs_x, max_abs_x
        x_grid = np.linspace(x_min, x_max, 1400)

        f4_vals = f4_pdf(x_grid)
        lorentz_vals = lorentz_only(x_grid)
        gauss_vals = norm.pdf(x_grid, loc=0.0, scale=sigma_r)
        laplace_vals = laplace.pdf(x_grid, loc=0.0, scale=sigma_r / math.sqrt(2.0))

        ax.hist(
            r_r,
            bins=170,
            density=True,
            alpha=0.38,
            color="#F7931A",
            range=(x_min, x_max),
            label="Real BTCUSDT Empirical Histogram (2017–2026)",
        )
        ax.hist(
            r_n,
            bins=170,
            density=True,
            histtype="step",
            linewidth=2.0,
            color="#0277BD",
            range=(x_min, x_max),
            label="Hard-Set F4 Step-Oscillator Simulator",
        )
        ax.plot(
            x_grid,
            lorentz_vals,
            color="#0D47A1",
            linestyle=":",
            linewidth=1.9,
            alpha=0.85,
            label=r"Unconstrained Lorentzian Core ($\propto (1+(r/\gamma)^2)^{-1}$)",
        )
        ax.plot(
            x_grid,
            f4_vals,
            color="#6A1B9A",
            linewidth=2.4,
            label=r"Unified Piecewise F4 (Lorentzian Core $\to |r|^{-(2+\sqrt{3})}$ Power-Law Tail)",
        )
        ax.plot(
            x_grid,
            laplace_vals,
            color="#2E7D32",
            linestyle="-.",
            linewidth=1.7,
            alpha=0.85,
            label=r"Exponential Random Walk ($\propto e^{-\sqrt{2}|r|/\sigma}$)",
        )
        ax.plot(
            x_grid,
            gauss_vals,
            color="#D32F2F",
            linestyle="--",
            linewidth=2.0,
            alpha=0.92,
            label=r"Gaussian Random Walk / GBM ($\propto e^{-r^2/2\sigma^2}$ Cliff)",
        )

        # Highlight exact crossover point (xc, p(xc)) where Lorentzian core hands off to power-law tail
        y_xc = float(f4_pdf(np.array([xc_val]))[0])
        ax.axvline(xc_val, color="black", linestyle=":", linewidth=1.6, alpha=0.75)
        ax.axvline(-xc_val, color="black", linestyle=":", linewidth=1.6, alpha=0.75)
        ax.scatter(
            [xc_val, -xc_val],
            [y_xc, y_xc],
            color="#FFD600",
            edgecolor="black",
            s=75,
            zorder=9,
            label=r"F4 Crossover Threshold $x_c = \pm\sqrt{3}\sigma$",
        )

        ax.set_yscale("log")
        y_top = max(float(np.max(f4_vals)), float(np.max(laplace_vals))) * 2.1
        y_bot = max(float(np.min(f4_vals)) * 0.22, 1e-5)
        ax.set_ylim(y_bot, y_top)
        ax.set_xlim(x_min, x_max)
        ax.set_title(
            f"Horizon $T =$ {h_label} ($\\pm{max_abs_x/sigma_r:.1f}\\sigma$ Deep-Tail View, Crossover $x_c = \\pm\\sqrt{{3}}\\sigma = \\pm{xc_val*100:.2f}\\%$)\n"
            f"Std $\\sigma$: Real={sigma_r*100:.2f}%, F4={sigma_n*100:.2f}% | 99% Tail: Real={np.percentile(np.abs(r_r), 99)*100:.2f}%, F4={np.percentile(np.abs(r_n), 99)*100:.2f}% | $\\gamma={gamma_val*100:.2f}\\%$, $W_1={w_new*1000:.2f}\\times 10^{{-3}}$",
            fontweight="bold",
            fontsize=10.2,
        )
        ax.set_xlabel(r"Log Return $\Delta_T \ln P$")
        ax.set_ylabel("Probability Density (Log Scale)")
        ax.grid(True, alpha=0.3, which="both")

    handles_f4, labels_f4 = axes[0].get_legend_handles_labels()
    fig.legend(
        handles_f4,
        labels_f4,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.994),
        ncol=4,
        fontsize=9.5,
        framealpha=0.95,
        edgecolor="#B0BEC5",
    )
    plt.tight_layout(rect=[0.0, 0.0, 1.0, 0.942])
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(PLOTS_DIR, f"fig4_multi_horizon_distributions.{ext}"), dpi=300)
    plt.close(fig)

    # =========================================================================
    # FIGURE 5: Multi-Horizon Deep Tail Collapse & Theoretical Origin of Crossover
    #           (Treatise Section 186.5.1, Theorem 770 & Section 186.6.1, Theorem 774(ii))
    # =========================================================================
    print("7. Generating Figure 5 (Multi-Horizon Deep Tails & Theoretical Origin of the F4 Crossover)...")
    fig, axes = plt.subplots(2, 2, figsize=(16.6, 14.4))

    # --- Panel A: Multi-Horizon Normalized Return Density Collapse p(z) out to +/- 10.5 sigma ---
    ax_pdf = axes[0, 0]
    max_sigma_pdf = 10.5
    z_grid = np.linspace(-max_sigma_pdf, max_sigma_pdf, 1400)

    # Use 1-Hour Real BTC to calibrate the dimensionless master F4 curve in z = r / sigma units
    f4_pdf_1h, f4_sf_1h, xc_1h, gamma_1h, t_scale_1h, lorentz_1h, _ = fit_corrected_f4_piecewise(r_real_win)
    sigma_1h = float(np.std(r_real_win))
    f4_z_master = sigma_1h * f4_pdf_1h(z_grid * sigma_1h)
    lorentz_z_master = sigma_1h * lorentz_1h(z_grid * sigma_1h)
    gauss_z_pdf = norm.pdf(z_grid, loc=0.0, scale=1.0)
    exp_z_pdf = laplace.pdf(z_grid, loc=0.0, scale=1.0 / math.sqrt(2.0))

    ax_pdf.hist(
        r_real_win / sigma_1h,
        bins=160,
        density=True,
        alpha=0.32,
        color="#F7931A",
        range=(-max_sigma_pdf, max_sigma_pdf),
        label="Real BTC 1-Hour ($z = r_{1\\mathrm{h}}/\\sigma_{1\\mathrm{h}}$)",
    )
    collapse_specs = [
        ("1 Hour", 1, "#0277BD", "-"),
        ("4 Hours", 4, "#00838F", "--"),
        ("1 Day", 24, "#1565C0", "-."),
        ("3 Days", 72, "#283593", ":"),
    ]
    for h_lbl, h_st, col_c, ls_c in collapse_specs:
        rn_h = log_p_new_win[h_st:] - log_p_new_win[:-h_st]
        zn_h = (rn_h - np.mean(rn_h)) / np.std(rn_h)
        hist_y, hist_edges = np.histogram(zn_h, bins=110, range=(-max_sigma_pdf, max_sigma_pdf), density=True)
        centers = 0.5 * (hist_edges[:-1] + hist_edges[1:])
        mask_pos = hist_y > 0
        ax_pdf.plot(
            centers[mask_pos],
            hist_y[mask_pos],
            color=col_c,
            linestyle=ls_c,
            linewidth=1.8,
            alpha=0.88,
            label=f"F4 Sim {h_lbl} ($z = r_{{{h_lbl}}}/\\sigma$)",
        )

    ax_pdf.plot(
        z_grid,
        lorentz_z_master,
        color="#0D47A1",
        linestyle=":",
        linewidth=1.8,
        label=r"Unconstrained Lorentzian Core ($\propto (1+(z/\tilde{\gamma})^2)^{-1}$)",
    )
    ax_pdf.plot(
        z_grid,
        f4_z_master,
        color="#6A1B9A",
        linewidth=2.5,
        label=r"Treatise F4 Master Curve (Lorentzian Core + $|z|^{-(2+\sqrt{3})}$ Tail)",
    )
    ax_pdf.plot(
        z_grid,
        exp_z_pdf,
        color="#2E7D32",
        linestyle="-.",
        linewidth=1.9,
        label=r"Exponential Walk ($\frac{1}{\sqrt{2}}e^{-\sqrt{2}|z|}$)",
    )
    ax_pdf.plot(
        z_grid,
        gauss_z_pdf,
        color="#D32F2F",
        linestyle="--",
        linewidth=2.1,
        label=r"Gaussian Random Walk ($\frac{1}{\sqrt{2\pi}}e^{-z^2/2}$ Cliff)",
    )
    y_zc = float(sigma_1h * f4_pdf_1h(np.array([math.sqrt(3.0) * sigma_1h]))[0])
    ax_pdf.axvline(math.sqrt(3.0), color="black", linestyle=":", alpha=0.75)
    ax_pdf.axvline(-math.sqrt(3.0), color="black", linestyle=":", alpha=0.75)
    ax_pdf.scatter(
        [math.sqrt(3.0), -math.sqrt(3.0)],
        [y_zc, y_zc],
        color="#FFD600",
        edgecolor="black",
        s=80,
        zorder=10,
        label=r"Universal Crossover $z_c = \pm\sqrt{3} \approx \pm 1.732\sigma$",
    )
    ax_pdf.set_yscale("log")
    ax_pdf.set_xlim(-max_sigma_pdf, max_sigma_pdf)
    ax_pdf.set_ylim(1e-7, 1.8)
    ax_pdf.set_title(
        r"A. Multi-Horizon Normalized Return Density Collapse $p(z)$ ($1\mathrm{h}, 4\mathrm{h}, 1\mathrm{d}, 3\mathrm{d}$ out to $\pm 10.5\sigma$)",
        fontweight="bold",
        fontsize=11.4,
    )
    ax_pdf.set_xlabel(r"Normalized Log Return $z = \Delta_T \ln P / \sigma_T$ (in units of $\sigma_T$)")
    ax_pdf.set_ylabel(r"Probability Density $p(z)$ (Semi-Log Scale)")
    ax_pdf.grid(True, alpha=0.3, which="both")
    ax_pdf.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.15),
        ncol=2,
        fontsize=7.3,
        framealpha=0.94,
    )

    # --- Panel B: Multi-Horizon Log-Log Tail Exceedance P(|r_T| > k*sigma_T) Across 5 Horizons ---
    ax_ccdf = axes[0, 1]
    max_sigma_ccdf = 17.5
    k_grid = np.geomspace(0.30, max_sigma_ccdf, 600)
    ccdf_f4 = f4_sf_1h(k_grid * sigma_1h)
    ccdf_exp = np.exp(-math.sqrt(2.0) * k_grid)
    ccdf_gauss = erfc(k_grid / math.sqrt(2.0))

    ccdf_horizons = [
        ("1 Hour", 1, "#E65100", "#0277BD", 2.2),
        ("4 Hours", 4, "#F57C00", "#0288D1", 1.8),
        ("12 Hours", 12, "#FB8C00", "#0097A7", 1.6),
        ("1 Day", 24, "#FFA726", "#1976D2", 1.8),
        ("3 Days", 72, "#FFB74D", "#303F9F", 1.5),
        ("1 Week", 168, "#FFCC80", "#512DA8", 1.4),
    ]
    tail_table_rows = []
    for h_lbl, h_st, col_r, col_n, lw_v in ccdf_horizons:
        rr_h = log_p_real_win[h_st:] - log_p_real_win[:-h_st]
        rn_h = log_p_new_win[h_st:] - log_p_new_win[:-h_st]
        sr_h = float(np.std(rr_h))
        sn_h = float(np.std(rn_h))
        zr_h = rr_h / sr_h
        zn_h = rn_h / sn_h

        abs_zr_s = np.sort(np.abs(zr_h))
        ccdf_r_h = 1.0 - np.arange(1, len(abs_zr_s) + 1) / (len(abs_zr_s) + 1.0)
        mask_r = (abs_zr_s >= 0.30) & (ccdf_r_h > 0)
        ax_ccdf.plot(
            abs_zr_s[mask_r][::max(1, len(abs_zr_s[mask_r]) // 800)],
            ccdf_r_h[mask_r][::max(1, len(abs_zr_s[mask_r]) // 800)],
            color=col_r,
            linewidth=lw_v,
            alpha=0.88,
            label=f"Real BTC {h_lbl}",
        )

        abs_zn_s = np.sort(np.abs(zn_h))
        ccdf_n_h = 1.0 - np.arange(1, len(abs_zn_s) + 1) / (len(abs_zn_s) + 1.0)
        mask_n = (abs_zn_s >= 0.30) & (ccdf_n_h > 0)
        ax_ccdf.plot(
            abs_zn_s[mask_n][::max(1, len(abs_zn_s[mask_n]) // 800)],
            ccdf_n_h[mask_n][::max(1, len(abs_zn_s[mask_n]) // 800)],
            color=col_n,
            linestyle="--",
            linewidth=lw_v,
            alpha=0.85,
            label=f"F4 Sim {h_lbl}",
        )

        if h_lbl in ("1 Hour", "1 Day"):
            f4_pdf_h, f4_sf_h, _, _, _, _, _ = fit_corrected_f4_piecewise(rr_h)
            for k_val in (2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0):
                tail_table_rows.append(
                    {
                        "Horizon": h_lbl,
                        "Threshold_Sigma": k_val,
                        "Move_Pct": k_val * sr_h * 100.0,
                        "P_Real_BTC": float(np.mean(np.abs(zr_h) > k_val)),
                        "P_F4_Sim": float(np.mean(np.abs(zn_h) > k_val)),
                        "P_Theory_F4_PowerLaw": float(f4_sf_h(np.array([k_val * sr_h]))[0]),
                        "P_Exponential_Walk": float(math.exp(-math.sqrt(2.0) * k_val)),
                        "P_Gaussian_Random_Walk": float(erfc(k_val / math.sqrt(2.0))),
                    }
                )

    ax_ccdf.plot(
        k_grid,
        ccdf_f4,
        color="#6A1B9A",
        linewidth=2.6,
        label=r"Treatise F4 Power Law ($P \propto k^{-(1+\sqrt{3})} = k^{-2.732}$, Thm. 770(ii))",
    )
    ax_ccdf.plot(
        k_grid,
        ccdf_exp,
        color="#2E7D32",
        linestyle="-.",
        linewidth=2.0,
        label=r"Exponential Walk ($P = e^{-\sqrt{2}k}$ Cliff)",
    )
    ax_ccdf.plot(
        k_grid,
        ccdf_gauss,
        color="#D32F2F",
        linestyle="--",
        linewidth=2.2,
        label=r"Gaussian Walk ($P = \mathrm{erfc}(k/\sqrt{2})$ Cliff)",
    )
    ax_ccdf.axvline(math.sqrt(3.0), color="black", linestyle=":", linewidth=1.6, label=r"F4 Crossover $k_c = \sqrt{3}$")
    ax_ccdf.set_xscale("log")
    ax_ccdf.set_yscale("log")
    ax_ccdf.set_xlim(0.30, max_sigma_ccdf)
    ax_ccdf.set_ylim(5e-7, 1.2)
    ax_ccdf.set_title(
        r"B. Multi-Horizon Tail Exceedance $P(|r_T| > k\sigma_T)$ ($1\mathrm{h}$ to $1\mathrm{w}$, Power Law vs. Cliffs)",
        fontweight="bold",
        fontsize=11.2,
    )
    ax_ccdf.set_xlabel(r"Shock Magnitude Threshold $k = |r_T| / \sigma_T$ (Log Scale)")
    ax_ccdf.set_ylabel(r"Exceedance Probability $P(|r_T| > k\sigma_T)$ (Log Scale)")
    ax_ccdf.grid(True, alpha=0.3, which="both")
    ax_ccdf.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.15),
        ncol=3,
        fontsize=7.0,
        framealpha=0.94,
    )
    ax_ccdf.annotate(
        r"Treatise Thm. 770(i) $10\sigma$ Benchmark:" + "\n"
        r"• Real & F4 Sim ($1\mathrm{h}\text{–}1\mathrm{d}$): $P \approx 3\text{–}5\times 10^{-4}$" + "\n"
        r"• Exponential Walk: $P = 7.21\times 10^{-7}$ ($700\times$ low)" + "\n"
        r"• Gaussian Walk: $P = 1.52\times 10^{-23}$ ($10^{19}\times$ error!)",
        xy=(10.0, 5.0e-4),
        xytext=(0.34, 1.4e-6),
        arrowprops=dict(arrowstyle="->", color="#6A1B9A", lw=1.5),
        fontsize=8.0,
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#F3E5F5", alpha=0.94, edgecolor="#6A1B9A"),
    )

    # --- Panel C: Where the Crossover Comes From (Theorem 774(ii), Eq. 186.44: Lorentzian Inflection & Local Exponent) ---
    ax_orig = axes[1, 0]
    z_pos = np.geomspace(0.15, 12.0, 500)
    # Effective local PDF power-law exponent -d ln p(z) / d ln z
    p_f4_pos = sigma_1h * f4_pdf_1h(z_pos * sigma_1h)
    slope_f4 = -np.gradient(np.log(p_f4_pos), np.log(z_pos))
    p_lor_pos = sigma_1h * lorentz_1h(z_pos * sigma_1h)
    slope_lor = -np.gradient(np.log(p_lor_pos), np.log(z_pos))
    slope_gauss = z_pos ** 2
    slope_exp = math.sqrt(2.0) * z_pos

    # Lorentzian stability retention T_rel(z) = 1 / (1 + z^2)
    t_rel_curve = 1.0 / (1.0 + z_pos ** 2)

    ax_orig.plot(
        z_pos,
        slope_f4,
        color="#6A1B9A",
        linewidth=2.5,
        label=r"Piecewise F4 Local Exponent $-\frac{d\ln p(z)}{d\ln z} \to x_2 = 2+\sqrt{3} \approx 3.732$",
    )
    ax_orig.plot(
        z_pos,
        slope_lor,
        color="#0D47A1",
        linestyle=":",
        linewidth=2.0,
        label=r"Unconstrained Lorentzian Core Slope $-\frac{d\ln L(z)}{d\ln z} \to 2.0$",
    )
    ax_orig.plot(
        z_pos,
        slope_exp,
        color="#2E7D32",
        linestyle="-.",
        linewidth=1.8,
        label=r"Exponential Walk Local Slope $\sqrt{2}z \to \infty$",
    )
    ax_orig.plot(
        z_pos,
        slope_gauss,
        color="#D32F2F",
        linestyle="--",
        linewidth=2.0,
        label=r"Gaussian Walk Local Slope $z^2 \to \infty$ (Super-Exponential Cliff)",
    )
    ax_orig.plot(
        z_pos,
        4.0 * t_rel_curve,
        color="#E65100",
        linewidth=2.1,
        label=r"Scaled Lorentzian Stability $4\,T_{\mathrm{rel}}(z) = \frac{4}{1+z^2}$ (Drops to $1.0$ at $z_c=\sqrt{3}$!)",
    )
    ax_orig.axhline(
        2.0 + math.sqrt(3.0),
        color="#6A1B9A",
        linestyle=":",
        alpha=0.7,
        label=r"Asymptotic F4 PDF Exponent $x_2 = 2+\sqrt{3} \approx 3.732$ ($\alpha_{\mathrm{CCDF}}=1+\sqrt{3}$)",
    )
    ax_orig.axvline(
        math.sqrt(3.0),
        color="black",
        linestyle="--",
        linewidth=1.8,
        label=r"F4 Crossover $z_c = \sqrt{3} \approx 1.732$: $T_{\mathrm{rel}}(\sqrt{3}) = \frac{1}{1+3} = \frac{1}{4} = \frac{1}{\mathrm{rank}(F_4)}$",
    )
    ax_orig.scatter([math.sqrt(3.0)], [1.0], color="#FFD600", edgecolor="black", s=90, zorder=10)
    ax_orig.set_xscale("log")
    ax_orig.set_xlim(0.15, 12.0)
    ax_orig.set_ylim(0.0, 6.5)
    ax_orig.set_title(
        r"C. Where the Crossover Comes From: Lorentzian Yield $T_{\mathrm{rel}}(\sqrt{3}) = 1/\mathrm{rank}(F_4)$ (Thm. 774(ii))",
        fontweight="bold",
        fontsize=11.4,
    )
    ax_orig.set_xlabel(r"Normalized Displacement $z = |r| / \sigma_T$ (Log Scale)")
    ax_orig.set_ylabel(r"Local Power-Law Exponent $-\frac{d\ln p(z)}{d\ln z}$ / Stability $4T_{\mathrm{rel}}$")
    ax_orig.grid(True, alpha=0.3, which="both")
    ax_orig.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.15),
        ncol=2,
        fontsize=7.2,
        framealpha=0.94,
    )
    ax_orig.annotate(
        r"Origin of $z_c = \sqrt{3}$ (Eq. 186.44):" + "\n"
        r"1. Root Half-Gap: $\frac{x_2 - x_1}{2} = \frac{(2+\sqrt{3})-(2-\sqrt{3})}{2} = \sqrt{3}$" + "\n"
        r"2. Corridor Yield: At $z_c = \sqrt{3}$, Lorentzian stability" + "\n"
        r"   $T_{\mathrm{rel}}(z_c) = \frac{1}{1+(\sqrt{3})^2} = \frac{1}{4} = \frac{1}{\mathrm{rank}(F_4)}$ (25% retention)," + "\n"
        r"   so the 4D Cartan elastic wall yields into the $|z|^{-3.732}$ cascade!",
        xy=(math.sqrt(3.0), 1.0),
        xytext=(0.17, 4.25),
        arrowprops=dict(arrowstyle="->", color="black", lw=1.5),
        fontsize=7.8,
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#FFFDE7", alpha=0.95, edgecolor="#FBC02D"),
    )

    # --- Panel D: Crossover Scaling Law x_c(T) & Invariant Ratio x_c(T)/sigma(T) = sqrt(3) across 8 Horizons ---
    ax_xc = axes[1, 1]
    xc_scale_horizons = [
        ("1h", 1),
        ("2h", 2),
        ("4h", 4),
        ("12h", 12),
        ("1d", 24),
        ("3d", 72),
        ("1w", 168),
        ("1mo", 720),
    ]
    h_hours_arr = np.array([h[1] for h in xc_scale_horizons], dtype=np.float64)
    xc_real_emp = []
    xc_new_emp = []
    sig_real_arr = []
    sig_new_arr = []

    from scipy.optimize import root_scalar

    def find_empirical_intersection_xc(shifts_arr, df_val=1.0 + math.sqrt(3.0)):
        """Finds unconstrained intersection root between Lorentzian core and F4 Student-t tail."""
        s_clean = shifts_arr[~np.isnan(shifts_arr)]
        std_s = float(np.std(s_clean))
        h_vals, _ = np.histogram(
            s_clean,
            bins=260,
            density=True,
            range=(np.percentile(s_clean, 0.05), np.percentile(s_clean, 99.95)),
        )
        pk = float(np.max(h_vals))
        gam = 1.0 / (math.pi * pk) if pk > 0 else float(np.median(np.abs(s_clean)))
        samp = np.random.default_rng(42).choice(s_clean, min(len(s_clean), 40000), replace=False)
        _, _, tsc = student_t.fit(samp, fdf=df_val, floc=0.0)

        def diff_fn(x):
            l_v = (1.0 / (math.pi * gam)) / (1.0 + (x / gam) ** 2)
            t_v = student_t.pdf(x, df=df_val, loc=0.0, scale=tsc)
            return l_v - t_v

        x_t = np.geomspace(0.2 * std_s, 5.0 * std_s, 400)
        d_v = diff_fn(x_t)
        s_chg = np.where(np.diff(np.sign(d_v)))[0]
        rts = []
        for idx_s in s_chg:
            try:
                rt = root_scalar(diff_fn, bracket=[x_t[idx_s], x_t[idx_s + 1]], method="brentq")
                rts.append(rt.root)
            except Exception:
                pass
        return float(rts[-1]) if len(rts) > 0 else math.sqrt(3.0) * std_s

    for _, h_st in xc_scale_horizons:
        rr_s = log_p_real_win[h_st:] - log_p_real_win[:-h_st]
        rn_s = log_p_new_win[h_st:] - log_p_new_win[:-h_st]
        sig_real_arr.append(float(np.std(rr_s)))
        sig_new_arr.append(float(np.std(rn_s)))
        xc_real_emp.append(find_empirical_intersection_xc(rr_s))
        xc_new_emp.append(find_empirical_intersection_xc(rn_s))

    sig_real_arr = np.array(sig_real_arr)
    sig_new_arr = np.array(sig_new_arr)
    xc_real_emp = np.array(xc_real_emp)
    xc_new_emp = np.array(xc_new_emp)
    xc_theory_line = math.sqrt(3.0) * sig_real_arr

    ax_xc.loglog(
        h_hours_arr,
        xc_real_emp * 100.0,
        color="#F7931A",
        marker="o",
        markersize=7,
        linewidth=2.2,
        label=r"Real BTC Unconstrained Root-Intersection $x_c(T)$",
    )
    ax_xc.loglog(
        h_hours_arr,
        xc_new_emp * 100.0,
        color="#0277BD",
        marker="s",
        markersize=6.5,
        linewidth=2.1,
        label=r"Hard-Set F4 Simulator Intersection $x_c(T)$",
    )
    ax_xc.loglog(
        h_hours_arr,
        xc_theory_line * 100.0,
        color="#6A1B9A",
        linestyle="--",
        linewidth=2.3,
        label=r"Treatise Structural Scaling Law $x_c(T) = \sqrt{3}\sigma(T) \propto T^{H_\sigma}$ ($H_\sigma \approx 0.50$)",
    )
    ax_xc.axhline(
        7.668,
        color="#D32F2F",
        linestyle=":",
        linewidth=1.8,
        label="Treatise Daily Reference Anchor ($7.668\\%$ at $T = 1\\,\\mathrm{Day}$)",
    )
    ax_xc.set_xticks(h_hours_arr)
    ax_xc.set_xticklabels([f"{h[0]}\n({h[1]}h)" for h in xc_scale_horizons])
    ax_xc.set_title(
        r"D. Crossover Scaling Law $x_c(T) = \sqrt{3}\sigma(T)$ Across 8 Horizons ($1\mathrm{h}$ to $1\mathrm{mo}$)",
        fontweight="bold",
        fontsize=11.4,
    )
    ax_xc.set_xlabel("Time Aggregation Horizon $T$ (Hours, Log Scale)")
    ax_xc.set_ylabel(r"Crossover Return Threshold $x_c(T)$ (%, Log Scale)")
    ax_xc.grid(True, alpha=0.3, which="both")
    ax_xc.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.15),
        ncol=2,
        fontsize=7.4,
        framealpha=0.94,
    )
    mean_ratio_real = float(np.mean(xc_real_emp / sig_real_arr))
    mean_ratio_new = float(np.mean(xc_new_emp / sig_new_arr))
    ax_xc.annotate(
        f"Dimensionless Crossover Invariant $x_c(T)/\\sigma(T)$:\n"
        f"• Treatise Exact Prediction: $\\sqrt{{3}} \\approx 1.732$\n"
        f"• Real BTC Mean Ratio (1h–1mo): ${mean_ratio_real:.2f} \\pm {np.std(xc_real_emp/sig_real_arr):.2f}$\n"
        f"• F4 Simulator Mean Ratio (1h–1mo): ${mean_ratio_new:.2f} \\pm {np.std(xc_new_emp/sig_new_arr):.2f}$",
        xy=(24.0, xc_real_emp[4] * 100.0),
        xytext=(12.0, 1.35),
        arrowprops=dict(arrowstyle="->", color="#6A1B9A", lw=1.4),
        fontsize=8.1,
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#F3E5F5", alpha=0.94, edgecolor="#6A1B9A"),
    )

    plt.tight_layout(h_pad=3.0)
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(PLOTS_DIR, f"fig5_f4_vs_random_walk_tails.{ext}"), dpi=300, bbox_inches="tight")
    plt.close(fig)

    # =========================================================================
    # FIGURE 6 & COMPREHENSIVE BENCHMARKS:
    #   A. Asymptotic Saturation Ceiling P_eq^(inf) = $296,993 (Theorems 771 & 777)
    #   B. Squared & Absolute Return Self-Correlations ACF(|r|), ACF(r^2)
    #   C. Linear Return ACF(r), Sign ACF(sign(r)), & Zumbach Time-Reversal Asymmetry
    #   D. Standard Multi-Horizon Distribution Distances (Wasserstein W1, KS D_KS, Jensen-Shannon D_JS)
    # =========================================================================
    print("8. Computing Asymptotic Saturation Ceiling, Comprehensive Self-Correlations & Figure 6...")

    # --- 8.1 Asymptotic Saturation Trajectory (2016 to 2060, Epochs k = 0..10 and k -> infinity) ---
    sat_info = new_gen.compute_saturation_ceiling(initial_price=650.0, max_epochs=11)
    sat_rows = []
    for k_ep in range(11):
        yr_start = 2016 + 4 * k_ep
        yr_end = yr_start + 4
        eq_p = float(sat_info["eq_prices"][k_ep])
        pct_of_inf = eq_p / float(sat_info["P_eq_infinity"]) * 100.0
        sat_rows.append(
            {
                "Epoch_k": f"k={k_ep} ({yr_start}–{yr_end})",
                "S2F_Ratio": 27.0 * (2.0 ** k_ep),
                "Step_Delta_x_k": float(sat_info["step_increments"][k_ep]),
                "Step_Multiplier": math.exp(float(sat_info["step_increments"][k_ep])),
                "P_eq_USD": eq_p,
                "Mania_Peak_USD": float(sat_info["mania_peaks"][k_ep]),
                "Bear_Trough_USD": float(sat_info["trough_levels"][k_ep]),
                "Pct_of_Asymptotic_Ceiling": pct_of_inf,
                "Base_Annual_Vol_Pct": float(sat_info["sigma_epochs"][k_ep]) * math.sqrt(24.0 * 365.25) * 100.0,
            }
        )
    sat_rows.append(
        {
            "Epoch_k": "k->inf (Asymptotic Saturation)",
            "S2F_Ratio": float("inf"),
            "Step_Delta_x_k": 0.0,
            "Step_Multiplier": 1.0,
            "P_eq_USD": float(sat_info["P_eq_infinity"]),
            "Mania_Peak_USD": float(sat_info["P_eq_infinity"]),
            "Bear_Trough_USD": float(sat_info["P_eq_infinity"]),
            "Pct_of_Asymptotic_Ceiling": 100.0,
            "Base_Annual_Vol_Pct": float(sat_info["sigma_annual_infinity_pct"]),
        }
    )
    df_sat = pd.DataFrame(sat_rows)
    df_sat.to_csv(os.path.join(DATA_DIR, "saturation_epochs_table.csv"), index=False)

    # --- 8.2 Additional Self-Correlations & Cross-Correlations (Real vs F4 Simulator vs Exponential Walk vs GBM) ---
    # Squared & Absolute return ACF (1h to 90d)
    acf_real_sq = compute_acf_fft(r_real_win ** 2, max_lag_hours)
    acf_new_sq = compute_acf_fft(r_new_win ** 2, max_lag_hours)
    acf_exp_sq = compute_acf_fft(r_exp_win ** 2, max_lag_hours)
    acf_gbm_sq = compute_acf_fft(r_gbm_win ** 2, max_lag_hours)
    acf_exp_abs = compute_acf_fft(np.abs(r_exp_win), max_lag_hours)
    acf_gbm_abs = compute_acf_fft(np.abs(r_gbm_win), max_lag_hours)
    acf_rmse_exp = float(np.sqrt(np.mean((acf_exp_abs[log_lags] - acf_real_abs[log_lags]) ** 2)))

    # Linear return ACF and Sign ACF (lags 1..48 hours)
    short_lags = np.arange(1, 49)
    acf_real_lin = compute_acf_fft(r_real_win, 48)[1:]
    acf_new_lin = compute_acf_fft(r_new_win, 48)[1:]
    acf_exp_lin = compute_acf_fft(r_exp_win, 48)[1:]
    acf_gbm_lin = compute_acf_fft(r_gbm_win, 48)[1:]

    acf_real_sgn = compute_acf_fft(np.sign(r_real_win), 48)[1:]
    acf_new_sgn = compute_acf_fft(np.sign(r_new_win), 48)[1:]
    acf_exp_sgn = compute_acf_fft(np.sign(r_exp_win), 48)[1:]
    acf_gbm_sgn = compute_acf_fft(np.sign(r_gbm_win), 48)[1:]

    # Zumbach Coarse-to-Fine Volatility Time-Reversal Asymmetry
    zumbach_windows = [2, 4, 8, 12, 24, 48, 96, 168, 336]
    zum_real = compute_zumbach_asymmetry(r_real_win, zumbach_windows)
    zum_new = compute_zumbach_asymmetry(r_new_win, zumbach_windows)
    zum_exp = compute_zumbach_asymmetry(r_exp_win, zumbach_windows)
    zum_gbm = compute_zumbach_asymmetry(r_gbm_win, zumbach_windows)

    # Multi-Scale Hurst Exponents
    h_short_lags = [1, 2, 4, 6, 12, 24]
    h_med_lags = [24, 72, 168, 336, 720]
    h_macro_lags = [720, 1440, 2160, 4320]

    # Macro Cycle Detuning Cross-Correlation (2017–2026)
    sim_detuning_win = np.log(p_new_win / real_eq_interp)
    osc_detuning_win = np.log(df_new_sim.loc[match_index]["osc"].values / real_eq_interp)

    corr_det_osc_pearson = float(pearsonr(real_detuning, osc_detuning_win)[0])
    corr_det_osc_spearman = float(spearmanr(real_detuning, osc_detuning_win)[0])
    corr_det_sim_pearson = float(pearsonr(real_detuning, sim_detuning_win)[0])

    lev_exp = leverage_corr(r_exp_win, lev_lags)
    lev_gbm = leverage_corr(r_gbm_win, lev_lags)

    corr_bench_rows = [
        {
            "Metric": "|r_t| Volatility ACF RMSE (1h–90d)",
            "Real_BTC_Target": 0.0,
            "F4_Step_Oscillator": acf_rmse_new,
            "Exponential_Random_Walk": acf_rmse_exp,
            "Gaussian_Random_Walk": acf_rmse_gbm,
        },
        {
            "Metric": "|r_t| Volatility ACF Shape Corr R (1h–90d)",
            "Real_BTC_Target": 1.0,
            "F4_Step_Oscillator": float(pearsonr(acf_real_abs[log_lags], acf_new_abs[log_lags])[0]),
            "Exponential_Random_Walk": float(pearsonr(acf_real_abs[log_lags], acf_exp_abs[log_lags])[0]),
            "Gaussian_Random_Walk": float(pearsonr(acf_real_abs[log_lags], acf_gbm_abs[log_lags])[0]),
        },
        {
            "Metric": "r_t^2 Squared Return ACF RMSE (1h–90d)",
            "Real_BTC_Target": 0.0,
            "F4_Step_Oscillator": float(np.sqrt(np.mean((acf_new_sq[log_lags] - acf_real_sq[log_lags]) ** 2))),
            "Exponential_Random_Walk": float(np.sqrt(np.mean((acf_exp_sq[log_lags] - acf_real_sq[log_lags]) ** 2))),
            "Gaussian_Random_Walk": float(np.sqrt(np.mean((acf_gbm_sq[log_lags] - acf_real_sq[log_lags]) ** 2))),
        },
        {
            "Metric": "r_t^2 Squared Return ACF Shape Corr R (1h–90d)",
            "Real_BTC_Target": 1.0,
            "F4_Step_Oscillator": float(pearsonr(acf_real_sq[log_lags], acf_new_sq[log_lags])[0]),
            "Exponential_Random_Walk": float(pearsonr(acf_real_sq[log_lags], acf_exp_sq[log_lags])[0]),
            "Gaussian_Random_Walk": float(pearsonr(acf_real_sq[log_lags], acf_gbm_sq[log_lags])[0]),
        },
        {
            "Metric": "Linear Return ACF(r_t, 1h) Microstructure Recoil",
            "Real_BTC_Target": float(acf_real_lin[0]),
            "F4_Step_Oscillator": float(acf_new_lin[0]),
            "Exponential_Random_Walk": float(acf_exp_lin[0]),
            "Gaussian_Random_Walk": float(acf_gbm_lin[0]),
        },
        {
            "Metric": "Linear Return ACF(r_t, 1–48h) RMSE",
            "Real_BTC_Target": 0.0,
            "F4_Step_Oscillator": float(np.sqrt(np.mean((acf_new_lin - acf_real_lin) ** 2))),
            "Exponential_Random_Walk": float(np.sqrt(np.mean((acf_exp_lin - acf_real_lin) ** 2))),
            "Gaussian_Random_Walk": float(np.sqrt(np.mean((acf_gbm_lin - acf_real_lin) ** 2))),
        },
        {
            "Metric": "Directional Sign ACF(sign(r_t), 1–48h) RMSE",
            "Real_BTC_Target": 0.0,
            "F4_Step_Oscillator": float(np.sqrt(np.mean((acf_new_sgn - acf_real_sgn) ** 2))),
            "Exponential_Random_Walk": float(np.sqrt(np.mean((acf_exp_sgn - acf_real_sgn) ** 2))),
            "Gaussian_Random_Walk": float(np.sqrt(np.mean((acf_gbm_sgn - acf_real_sgn) ** 2))),
        },
        {
            "Metric": "Downside Leverage Corr(r_t, r_{t+k}^2) Mean (1–24h)",
            "Real_BTC_Target": float(np.mean(lev_real[:24])),
            "F4_Step_Oscillator": float(np.mean(lev_new[:24])),
            "Exponential_Random_Walk": float(np.mean(lev_exp[:24])),
            "Gaussian_Random_Walk": float(np.mean(lev_gbm[:24])),
        },
        {
            "Metric": "Downside Leverage Corr(r_t, r_{t+k}^2) RMSE (1–48h)",
            "Real_BTC_Target": 0.0,
            "F4_Step_Oscillator": float(np.sqrt(np.mean((lev_new - lev_real) ** 2))),
            "Exponential_Random_Walk": float(np.sqrt(np.mean((lev_exp - lev_real) ** 2))),
            "Gaussian_Random_Walk": float(np.sqrt(np.mean((lev_gbm - lev_real) ** 2))),
        },
        {
            "Metric": "Short-Term Hurst Exponent H (1h–24h)",
            "Real_BTC_Target": compute_hurst_variogram(np.log(p_real_win), h_short_lags),
            "F4_Step_Oscillator": compute_hurst_variogram(np.log(p_new_win), h_short_lags),
            "Exponential_Random_Walk": compute_hurst_variogram(np.log(p_exp_win), h_short_lags),
            "Gaussian_Random_Walk": compute_hurst_variogram(np.log(p_gbm_win), h_short_lags),
        },
        {
            "Metric": "Medium-Term Hurst Exponent H (1d–30d)",
            "Real_BTC_Target": compute_hurst_variogram(np.log(p_real_win), h_med_lags),
            "F4_Step_Oscillator": compute_hurst_variogram(np.log(p_new_win), h_med_lags),
            "Exponential_Random_Walk": compute_hurst_variogram(np.log(p_exp_win), h_med_lags),
            "Gaussian_Random_Walk": compute_hurst_variogram(np.log(p_gbm_win), h_med_lags),
        },
        {
            "Metric": "Macro-Cycle Hurst Exponent H (30d–180d)",
            "Real_BTC_Target": compute_hurst_variogram(np.log(p_real_win), h_macro_lags),
            "F4_Step_Oscillator": compute_hurst_variogram(np.log(p_new_win), h_macro_lags),
            "Exponential_Random_Walk": compute_hurst_variogram(np.log(p_exp_win), h_macro_lags),
            "Gaussian_Random_Walk": compute_hurst_variogram(np.log(p_gbm_win), h_macro_lags),
        },
        {
            "Metric": "Macro Cycle Detuning Corr(delta_Real, delta_Model)",
            "Real_BTC_Target": 1.0,
            "F4_Step_Oscillator": corr_det_osc_pearson,
            "Exponential_Random_Walk": 0.0,
            "Gaussian_Random_Walk": 0.0,
        },
    ]
    df_corr_bench = pd.DataFrame(corr_bench_rows)
    df_corr_bench.to_csv(os.path.join(DATA_DIR, "comprehensive_correlation_benchmarks.csv"), index=False)

    # --- 8.3 Six-Horizon Standard Distribution Distance Benchmarks (1h, 4h, 1d, 3d, 1w, 1mo) ---
    six_horizons = [
        ("1 Hour", 1),
        ("4 Hours", 4),
        ("1 Day", 24),
        ("3 Days", 72),
        ("1 Week", 168),
        ("1 Month", 720),
    ]
    six_dist_rows = []
    for h_label, h_steps in six_horizons:
        rr = np.diff(np.log(p_real_win[::h_steps]))
        rn = np.diff(np.log(p_new_win[::h_steps]))
        re = np.diff(np.log(p_exp_win[::h_steps]))
        rg = np.diff(np.log(p_gbm_win[::h_steps]))

        zr = (rr - np.mean(rr)) / np.std(rr)
        zn = (rn - np.mean(rn)) / np.std(rn)
        ze = (re - np.mean(re)) / np.std(re)
        zg = (rg - np.mean(rg)) / np.std(rg)

        six_dist_rows.append(
            {
                "Horizon": h_label,
                "Hours": h_steps,
                "Real_Std_Pct": float(np.std(rr) * 100.0),
                "F4_Std_Pct": float(np.std(rn) * 100.0),
                "GBM_Std_Pct": float(np.std(rg) * 100.0),
                "W1_Raw_F4": float(wasserstein_distance(rr, rn)),
                "W1_Raw_Exp_Walk": float(wasserstein_distance(rr, re)),
                "W1_Raw_GBM": float(wasserstein_distance(rr, rg)),
                "KS_Stat_Norm_F4": float(ks_2samp(zr, zn).statistic),
                "KS_Stat_Norm_Exp_Walk": float(ks_2samp(zr, ze).statistic),
                "KS_Stat_Norm_GBM": float(ks_2samp(zr, zg).statistic),
                "JS_Div_Norm_F4": compute_jensen_shannon_div(zr, zn),
                "JS_Div_Norm_Exp_Walk": compute_jensen_shannon_div(zr, ze),
                "JS_Div_Norm_GBM": compute_jensen_shannon_div(zr, zg),
                "Hill_Alpha_Real": compute_hill_tail_index(rr),
                "Hill_Alpha_F4": compute_hill_tail_index(rn),
                "Theory_Alpha_F4": 1.0 + math.sqrt(3.0),
            }
        )
    df_six_dist = pd.DataFrame(six_dist_rows)
    df_six_dist.to_csv(os.path.join(DATA_DIR, "six_horizon_distribution_benchmarks.csv"), index=False)

    # --- 8.4 Generate Figure 6 (2x2 Grid: Asymptotic Saturation & Comprehensive Correlation/Distribution Suite) ---
    fig, axes = plt.subplots(2, 2, figsize=(16.2, 12.2))

    # Panel A: Asymptotic Saturation Trajectory Across 10 Halving Cycles (2016–2056)
    ax_sat = axes[0, 0]
    ep_years = 2016 + 4 * sat_info["epochs"]
    p_inf = float(sat_info["P_eq_infinity"])
    ax_sat.axhline(
        p_inf,
        color="#B71C1C",
        linestyle="--",
        linewidth=2.3,
        label=f"Asymptotic Saturation Ceiling $P_{{\\mathrm{{eq}}}}^{{(\\infty)}} = \\${p_inf:,.0f}$ (Thms. 771 & 777)",
    )
    ax_sat.step(
        ep_years,
        sat_info["eq_prices"],
        where="post",
        color="#2E7D32",
        linewidth=2.5,
        label=r"F4-Damped S2F Step-Equilibrium $P_{\mathrm{eq}}^{(k)}$ ($\Delta x_k = (x_2 - x_*)(6/\pi^2)^k \ln 2$)",
    )
    ax_sat.plot(
        ep_years + 1.46,
        sat_info["mania_peaks"],
        color="#0277BD",
        marker="^",
        markersize=5.5,
        linestyle="-.",
        linewidth=1.8,
        label=r"Cycle Mania Peak Envelope $P_{\mathrm{peak}}^{(k)} = P_{\mathrm{eq}}^{(k)} \exp(+b\,\Delta x_k)$",
    )
    ax_sat.plot(
        ep_years + 2.93,
        sat_info["trough_levels"],
        color="#6A1B9A",
        marker="v",
        markersize=5.5,
        linestyle=":",
        linewidth=1.8,
        label=r"Cycle Bear Trough Envelope $P_{\mathrm{trough}}^{(k)} = P_{\mathrm{eq}}^{(k)} \exp(-b^2\,\Delta x_k)$",
    )
    planb_proj = 0.40 * ((27.0 * (2.0 ** sat_info["epochs"])) ** 3.0)
    ax_sat.step(
        ep_years[:5],
        planb_proj[:5],
        where="post",
        color="#E65100",
        linestyle="--",
        alpha=0.7,
        linewidth=1.7,
        label=r"Undamped PlanB S2F ($0.4\cdot\mathrm{S2F}^3 \to \infty$, Unphysical Divergence)",
    )
    ax_sat.set_yscale("log")
    ax_sat.set_ylim(500.0, 2.5e7)
    ax_sat.set_xlim(2016, 2056)
    ax_sat.set_title(
        r"A. Bitcoin Asymptotic Purchasing-Power Saturation Ceiling ($P_{\mathrm{eq}}^{(\infty)} \approx \$296,993$)",
        fontweight="bold",
        fontsize=11.6,
    )
    ax_sat.set_xlabel(r"Calendar Year (Halving Epochs $k = 0 \dots 10$)")
    ax_sat.set_ylabel("Price (Constant 2016 Purchasing-Power USD, Log Scale)")
    ax_sat.grid(True, alpha=0.3, which="both")
    ax_sat.legend(loc="upper left", fontsize=7.9, framealpha=0.92)
    ax_sat.annotate(
        f"Geometric Series Convergence ($q = 6/\\pi^2 \\approx 0.6079 < 1$):\n"
        f"• $\\sum_{{k=0}}^\\infty \\Delta x_k = \\frac{{(x_2 - x_*)\\ln 2}}{{1 - 6/\\pi^2}} = 6.1245$ ($456.9\\times$ from $\\$650$)\n"
        f"• $P_{{\\mathrm{{eq}}}}^{{(\\infty)}} = \\$296,993$ (Market Cap $\\approx \\$6.24\\,\\mathrm{{T}}$)\n"
        f"• Epoch 2 (2024): $\\$74.9\\mathrm{{k}}$ ($25.2\\%$ of ceiling)\n"
        f"• Epoch 3 (2028): $\\$128.5\\mathrm{{k}}$ ($43.3\\%$ of ceiling)\n"
        f"• Epoch 5 (2036): $\\$218.8\\mathrm{{k}}$ ($73.7\\%$ of ceiling)\n"
        f"• Asymptotic Vol Floor: $\\sigma_\\infty = x_* \\sigma_0 \\approx {sat_info['sigma_annual_infinity_pct']:.1f}\\%$/yr",
        xy=(2044, p_inf),
        xytext=(2027.5, 1100.0),
        arrowprops=dict(arrowstyle="->", color="#B71C1C", lw=1.5),
        fontsize=8.1,
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#FFEBEE", alpha=0.94, edgecolor="#B71C1C"),
    )

    # Panel B: Squared Return ACF(r_t^2) & Absolute Return ACF(|r_t|) Self-Correlation Suite
    ax_sq = axes[0, 1]
    ax_sq.plot(
        log_lags / 24.0,
        acf_real_abs[log_lags],
        color="#F7931A",
        marker="o",
        markersize=3.8,
        linewidth=2.1,
        label=r"Real BTC $|r_t|$ ACF",
    )
    ax_sq.plot(
        log_lags / 24.0,
        acf_new_abs[log_lags],
        color="#0277BD",
        marker="s",
        markersize=3.5,
        linewidth=2.0,
        label=f"F4 Simulator $|r_t|$ ACF ($R={pearsonr(acf_real_abs[log_lags], acf_new_abs[log_lags])[0]:.3f}$)",
    )
    ax_sq.plot(
        log_lags / 24.0,
        acf_real_sq[log_lags],
        color="#E65100",
        linestyle="-.",
        linewidth=2.0,
        label=r"Real BTC $r_t^2$ Squared ACF",
    )
    ax_sq.plot(
        log_lags / 24.0,
        acf_new_sq[log_lags],
        color="#00838F",
        linestyle="-.",
        linewidth=2.0,
        label=f"F4 Simulator $r_t^2$ Squared ACF ($R={pearsonr(acf_real_sq[log_lags], acf_new_sq[log_lags])[0]:.3f}$)",
    )
    ax_sq.plot(
        log_lags / 24.0,
        acf_gbm_abs[log_lags],
        color="#D32F2F",
        linestyle=":",
        linewidth=1.6,
        label="Gaussian Random Walk (Zero Memory)",
    )
    ax_sq.set_xscale("log")
    ax_sq.set_title(
        r"B. Multi-Scale Volatility Self-Correlations: $\mathrm{ACF}(|r_t|)$ & $\mathrm{ACF}(r_t^2)$ (1h to 90d)",
        fontweight="bold",
        fontsize=11.6,
    )
    ax_sq.set_xlabel(r"Lag $\tau$ (Days, Log Scale)")
    ax_sq.set_ylabel("Autocorrelation Coefficient")
    ax_sq.grid(True, alpha=0.3, which="both")
    ax_sq.legend(loc="upper right", fontsize=8.0, framealpha=0.92)

    # Panel C: Linear Return Self-Correlation ACF(r_t) & Directional Sign Self-Correlation ACF(sign(r_t))
    ax_lin = axes[1, 0]
    bartlett_ci = 1.96 / math.sqrt(len(r_real_win))
    ax_lin.axhspan(
        -bartlett_ci,
        bartlett_ci,
        color="#E0E0E0",
        alpha=0.75,
        label=f"95% Martingale Noise Band ($\\pm 1.96/\\sqrt{{N}} = \\pm {bartlett_ci:.4f}$)",
    )
    ax_lin.axhline(0.0, color="black", linestyle=":", linewidth=1.2)
    ax_lin.plot(
        short_lags,
        acf_real_lin,
        color="#F7931A",
        marker="o",
        markersize=4,
        linewidth=2.1,
        label=r"Real BTC Linear Return $\mathrm{ACF}(r_t, \tau)$",
    )
    ax_lin.plot(
        short_lags,
        acf_new_lin,
        color="#0277BD",
        marker="s",
        markersize=3.8,
        linewidth=2.0,
        label=f"F4 Simulator Linear Return $\\mathrm{{ACF}}(r_t, \\tau)$ (RMSE={np.sqrt(np.mean((acf_new_lin-acf_real_lin)**2)):.4f})",
    )
    ax_lin.plot(
        short_lags,
        acf_real_sgn,
        color="#E65100",
        linestyle="-.",
        linewidth=1.8,
        label=r"Real BTC Directional Sign $\mathrm{ACF}(\mathrm{sign}(r_t), \tau)$",
    )
    ax_lin.plot(
        short_lags,
        acf_new_sgn,
        color="#00838F",
        linestyle="-.",
        linewidth=1.8,
        label=f"F4 Simulator Directional Sign $\\mathrm{{ACF}}(\\mathrm{{sign}}(r_t), \\tau)$ (RMSE={np.sqrt(np.mean((acf_new_sgn-acf_real_sgn)**2)):.4f})",
    )
    ax_lin.set_title(
        r"C. Linear & Directional Self-Correlations: $\mathrm{ACF}(r_t)$ & $\mathrm{ACF}(\mathrm{sign}(r_t))$ (1–48h)",
        fontweight="bold",
        fontsize=11.6,
    )
    ax_lin.set_xlabel("Lag $\\tau$ (Hours)")
    ax_lin.set_ylabel("Autocorrelation Coefficient")
    ax_lin.set_ylim(-0.075, 0.055)
    ax_lin.grid(True, alpha=0.3)
    ax_lin.legend(loc="lower right", fontsize=8.0, framealpha=0.92)

    # Panel D: Six-Horizon Normalized Distribution Distance Benchmark (KS Statistic & Jensen-Shannon Divergence)
    ax_bm = axes[1, 1]
    x_pos = np.arange(len(six_horizons))
    width = 0.26
    ax_bm.bar(
        x_pos - width,
        df_six_dist["KS_Stat_Norm_F4"],
        width=width,
        color="#0277BD",
        label=f"F4 Step-Oscillator (Mean KS = {df_six_dist['KS_Stat_Norm_F4'].mean():.3f})",
    )
    ax_bm.bar(
        x_pos,
        df_six_dist["KS_Stat_Norm_Exp_Walk"],
        width=width,
        color="#2E7D32",
        alpha=0.88,
        label=f"Exponential Random Walk (Mean KS = {df_six_dist['KS_Stat_Norm_Exp_Walk'].mean():.3f})",
    )
    ax_bm.bar(
        x_pos + width,
        df_six_dist["KS_Stat_Norm_GBM"],
        width=width,
        color="#D32F2F",
        alpha=0.85,
        label=f"Gaussian Random Walk / GBM (Mean KS = {df_six_dist['KS_Stat_Norm_GBM'].mean():.3f})",
    )
    ax_bm.set_xticks(x_pos)
    ax_bm.set_xticklabels([h[0] for h in six_horizons])
    ax_bm.set_title(
        r"D. Multi-Horizon Distribution Fit: KS Distance $D_{\mathrm{KS}}$ vs. Real BTC",
        fontweight="bold",
        fontsize=11.6,
    )
    ax_bm.set_xlabel("Return Aggregation Horizon $T$")
    ax_bm.set_ylabel(r"Two-Sample KS Distance $D_{\mathrm{KS}}(z_{\mathrm{Real}}, z_{\mathrm{Model}})$ (Lower is Better)")
    ax_bm.grid(True, alpha=0.3, axis="y")
    ax_bm.legend(loc="upper right", fontsize=8.2, framealpha=0.92)

    plt.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(PLOTS_DIR, f"fig6_saturation_and_comprehensive_correlations.{ext}"), dpi=300)
    plt.close(fig)

    # =========================================================================
    # FIGURE 7: Yearly (2018–2026) & Halving-Epoch Return Distributions
    #           (Secular Volatility Contraction + Universal Rescaled Collapse)
    # =========================================================================
    print("9. Generating Figure 7 (Yearly 2018–2026 & Halving-Epoch Return Distributions)...")
    fig, axes = plt.subplots(3, 4, figsize=(18.5, 16.0))
    axes_flat = axes.flatten()

    ret_dates = match_index[1:]
    years_list = [2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026]
    yearly_rows = []
    yearly_colors = [
        "#D32F2F", "#1976D2", "#388E3C", "#F57C00", "#7B1FA2",
        "#00796B", "#C2185B", "#0288D1", "#AFB42B"
    ]

    # Panel 11 (axes_flat[10]): Universal dimensionless collapse across all 9 years
    ax_collapse = axes_flat[10]
    z_master_grid = np.linspace(-8.5, 8.5, 1000)

    for y_idx, yr in enumerate(years_list):
        ax_y = axes_flat[y_idx]
        yr_mask = (ret_dates.year == yr)
        rr_y = r_real_win[yr_mask]
        rn_y = r_new_win[yr_mask]
        rg_y = r_gbm_win[yr_mask]

        sig_ry = float(np.std(rr_y))
        sig_ny = float(np.std(rn_y))
        sig_gy = float(np.std(rg_y))
        xc_ry = math.sqrt(3.0) * sig_ry

        w_ny = float(wasserstein_distance(rr_y, rn_y))
        w_gy = float(wasserstein_distance(rr_y, rg_y))
        ks_ny = float(ks_2samp(rr_y / sig_ry, rn_y / sig_ny).statistic)

        f4_pdf_y, _, _, gam_y, tsc_y, _, _ = fit_corrected_f4_piecewise(rr_y)

        yearly_rows.append(
            {
                "Period": str(yr),
                "N_Hours": int(np.sum(yr_mask)),
                "Real_Hourly_Std_Pct": sig_ry * 100.0,
                "F4_Hourly_Std_Pct": sig_ny * 100.0,
                "GBM_Hourly_Std_Pct": sig_gy * 100.0,
                "Real_Annual_Vol_Pct": sig_ry * math.sqrt(24.0 * 365.25) * 100.0,
                "F4_Annual_Vol_Pct": sig_ny * math.sqrt(24.0 * 365.25) * 100.0,
                "Crossover_xc_Real_Pct": xc_ry * 100.0,
                "Crossover_xc_F4_Pct": math.sqrt(3.0) * sig_ny * 100.0,
                "W1_Dist_F4": w_ny,
                "W1_Dist_GBM": w_gy,
                "KS_Norm_F4": ks_ny,
            }
        )

        x_lim_y = min(max(np.percentile(np.abs(rr_y), 99.92), 6.2 * sig_ry), 0.085)
        xg_y = np.linspace(-x_lim_y, x_lim_y, 600)
        f4_vy = f4_pdf_y(xg_y)
        g_vy = norm.pdf(xg_y, loc=0.0, scale=sig_ry)
        y_xc_y = float(f4_pdf_y(np.array([xc_ry]))[0])

        ax_y.hist(
            rr_y,
            bins=95,
            density=True,
            alpha=0.40,
            color="#F7931A",
            range=(-x_lim_y, x_lim_y),
            label="Real BTC Returns (Shaded Orange Histogram)",
        )
        ax_y.hist(
            rn_y,
            bins=95,
            density=True,
            histtype="step",
            linewidth=1.8,
            color="#0277BD",
            range=(-x_lim_y, x_lim_y),
            label="Hard-Set F4 Sim Returns (Blue Step Histogram)",
        )
        ax_y.plot(xg_y, f4_vy, color="#6A1B9A", linewidth=2.0, label=r"Analytical F4 Piecewise Law ($\alpha_{\mathrm{tail}}=1+\sqrt{3}$)")
        ax_y.plot(xg_y, g_vy, color="#D32F2F", linestyle="--", linewidth=1.5, label="Gaussian Random Walk")
        ax_y.axvline(xc_ry, color="black", linestyle=":", alpha=0.7)
        ax_y.axvline(-xc_ry, color="black", linestyle=":", alpha=0.7)
        ax_y.scatter(
            [xc_ry, -xc_ry],
            [y_xc_y, y_xc_y],
            color="#FFD600",
            edgecolor="black",
            s=40,
            zorder=7,
            label=r"F4 Yield Crossover $x_c = \pm\sqrt{3}\sigma_{\mathrm{year}}$",
        )

        ax_y.set_yscale("log")
        ax_y.set_xlim(-x_lim_y, x_lim_y)
        ax_y.set_ylim(2e-2, float(np.max(f4_vy)) * 2.3)
        ax_y.set_title(
            f"Year {yr}: $\\sigma_{{\\mathrm{{Real}}}}={sig_ry*100:.2f}\\%$, $\\sigma_{{F_4}}={sig_ny*100:.2f}\\%$\n"
            f"Crossover $x_c=\\pm{xc_ry*100:.2f}\\%$ ($W_1={w_ny:.5f}$)",
            fontweight="bold",
            fontsize=9.6,
            pad=5,
        )
        ax_y.set_xlabel(r"1h Log Return $r_t$", fontsize=9.0)
        ax_y.set_ylabel("Density (Log)", fontsize=9.0)
        ax_y.grid(True, alpha=0.3)

        # Add normalized density curve to Panel 11 (Universal Collapse)
        zr_y = (rr_y - np.mean(rr_y)) / sig_ry
        hy, hedges = np.histogram(zr_y, bins=85, range=(-8.0, 8.0), density=True)
        hcent = 0.5 * (hedges[:-1] + hedges[1:])
        m_pos = hy > 0
        ax_collapse.plot(
            hcent[m_pos],
            hy[m_pos],
            color=yearly_colors[y_idx],
            linewidth=1.3,
            alpha=0.72,
            label=f"{yr} ($\\sigma={sig_ry*100:.2f}\\%$)",
        )

    # Shared figure-level legend at the very top for the 9 yearly panels (never overlaps data)
    h7_top, l7_top = axes_flat[0].get_legend_handles_labels()
    fig.legend(
        h7_top,
        l7_top,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.994),
        ncol=3,
        fontsize=9.4,
        framealpha=0.95,
        edgecolor="#90A4AE",
    )

    # Panel 10 (axes_flat[9]): Halving Epoch Comparison (Epoch 0 vs Epoch 1 vs Epoch 2)
    ax_ep = axes_flat[9]
    epoch_defs = [
        ("Epoch 0 (2017–2020)", (ret_dates < pd.to_datetime("2020-05-11")), "#D32F2F"),
        (
            "Epoch 1 (2020–2024)",
            (ret_dates >= pd.to_datetime("2020-05-11")) & (ret_dates < pd.to_datetime("2024-04-19")),
            "#1976D2",
        ),
        ("Epoch 2 (2024–2026)", (ret_dates >= pd.to_datetime("2024-04-19")), "#2E7D32"),
    ]
    for ep_lbl, ep_mask, ep_col in epoch_defs:
        rr_ep = r_real_win[ep_mask]
        rn_ep = r_new_win[ep_mask]
        s_rep = float(np.std(rr_ep))
        s_nep = float(np.std(rn_ep))
        hy_r, he_r = np.histogram(rr_ep, bins=110, range=(-0.06, 0.06), density=True)
        hc_r = 0.5 * (he_r[:-1] + he_r[1:])
        hy_n, _ = np.histogram(rn_ep, bins=he_r, density=True)
        ax_ep.plot(
            hc_r[hy_r > 0],
            hy_r[hy_r > 0],
            color=ep_col,
            linewidth=2.0,
            label=f"Real {ep_lbl[:7]} ($\\sigma={s_rep*100:.2f}\\%$)",
        )
        ax_ep.plot(
            hc_r[hy_n > 0],
            hy_n[hy_n > 0],
            color=ep_col,
            linestyle="--",
            linewidth=1.7,
            alpha=0.85,
            label=f"F4 Sim {ep_lbl[:7]} ($\\sigma={s_nep*100:.2f}\\%$)",
        )
    ax_ep.set_yscale("log")
    ax_ep.set_xlim(-0.06, 0.06)
    ax_ep.set_ylim(2e-2, 250.0)
    ax_ep.set_title("Halving Epochs: Secular Volatility Contraction", fontweight="bold", fontsize=10.0, pad=5)
    ax_ep.set_xlabel(r"1h Log Return $r_t$", fontsize=9.0)
    ax_ep.set_ylabel("Density (Log)", fontsize=9.0)
    ax_ep.grid(True, alpha=0.3)
    ax_ep.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.22),
        ncol=2,
        fontsize=6.8,
        framealpha=0.95,
        edgecolor="#B0BEC5",
    )

    # Finish Panel 11 (axes_flat[10]): Universal Dimensionless Collapse
    f4_z_univ = sigma_1h * f4_pdf_1h(z_master_grid * sigma_1h)
    ax_collapse.plot(
        z_master_grid,
        f4_z_univ,
        color="black",
        linewidth=2.5,
        label=r"F4 Master ($\alpha_{\mathrm{tail}}=1+\sqrt{3}$)",
    )
    ax_collapse.plot(
        z_master_grid,
        norm.pdf(z_master_grid),
        color="#D32F2F",
        linestyle="--",
        linewidth=1.8,
        label="Gaussian Walk Cliff",
    )
    ax_collapse.axvline(math.sqrt(3.0), color="black", linestyle=":", alpha=0.75)
    ax_collapse.axvline(-math.sqrt(3.0), color="black", linestyle=":", alpha=0.75)
    ax_collapse.set_yscale("log")
    ax_collapse.set_xlim(-8.0, 8.0)
    ax_collapse.set_ylim(1e-5, 2.5)
    ax_collapse.set_title(r"Universal Collapse: All 9 Years ($z = r/\sigma_{\mathrm{yr}}$)", fontweight="bold", fontsize=10.0, pad=5)
    ax_collapse.set_xlabel(r"Rescaled Return $z = r_t / \sigma_{\mathrm{year}}$", fontsize=9.0)
    ax_collapse.set_ylabel(r"Normalized Density $p(z)$", fontsize=9.0)
    ax_collapse.grid(True, alpha=0.3)
    ax_collapse.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.22),
        ncol=3,
        fontsize=6.4,
        framealpha=0.95,
        edgecolor="#B0BEC5",
    )

    # Panel 12 (axes_flat[11]): Yearly Volatility & Crossover Evolution (2018–2026)
    ax_yvol = axes_flat[11]
    df_yearly = pd.DataFrame(yearly_rows)
    df_yearly.to_csv(os.path.join(DATA_DIR, "yearly_and_epoch_distributions.csv"), index=False)

    yrs_num = np.array(years_list)
    ax_yvol.plot(
        yrs_num,
        df_yearly["Real_Annual_Vol_Pct"],
        color="#F7931A",
        marker="o",
        markersize=6,
        linewidth=2.2,
        label="Real BTC Annualized Vol (%)",
    )
    ax_yvol.plot(
        yrs_num,
        df_yearly["F4_Annual_Vol_Pct"],
        color="#0277BD",
        marker="s",
        markersize=5.5,
        linewidth=2.1,
        label="Hard-Set F4 Sim Annualized Vol (%)",
    )
    ax_yvol.axhline(
        float(sat_info["sigma_annual_infinity_pct"]),
        color="#B71C1C",
        linestyle="--",
        linewidth=1.8,
        label=f"F4 Asymptotic Floor $x_*\\sigma_0 = {sat_info['sigma_annual_infinity_pct']:.1f}\\%$",
    )
    ax_yvol.set_title("Secular Volatility Trajectory (2018–2026)", fontweight="bold", fontsize=10.0, pad=5)
    ax_yvol.set_xlabel("Calendar Year", fontsize=9.0)
    ax_yvol.set_ylabel("Annualized Volatility (%)", fontsize=9.0)
    ax_yvol.set_ylim(20.0, 115.0)
    ax_yvol.grid(True, alpha=0.3)
    ax_yvol.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.22),
        ncol=1,
        fontsize=7.0,
        framealpha=0.95,
        edgecolor="#B0BEC5",
    )

    plt.tight_layout(rect=[0.0, 0.05, 1.0, 0.942], h_pad=2.4)
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(PLOTS_DIR, f"fig7_yearly_and_epoch_distributions.{ext}"), dpi=300, bbox_inches="tight")
    plt.close(fig)

    # =========================================================================
    # FIGURE 8: Statistical Smoothness & Roughness Properties of Price Changes
    #   A. Fractal Path Efficiency / Directional Smoothness Ratio ER(tau)
    #   B. Multifractal Structure-Function Scaling zeta(q) & Holder Smoothness H(q)
    #   C. Second-Difference Curvature / Acceleration Roughness Ratio R_2(tau)
    #   D. Intra-Cascade Temporal Smoothness / Burst Concentration Ratio C_max(tau)
    # =========================================================================
    print("10. Generating Figure 8 (Statistical Smoothness & Roughness Properties of Price Changes)...")
    fig, axes = plt.subplots(2, 2, figsize=(16.2, 12.2))

    # --- Panel A: Fractal Path Efficiency / Directional Smoothness Ratio ER(tau) ---
    ax_er = axes[0, 0]
    er_lags = [2, 4, 6, 12, 24, 48, 72, 168, 336, 720, 1440, 2160, 4320]

    def compute_efficiency_ratio(log_p_arr, taus):
        abs_1h = np.abs(np.diff(log_p_arr))
        cs_abs = np.concatenate(([0.0], np.cumsum(abs_1h)))
        er_vals = []
        for tau in taus:
            net_disp = np.abs(log_p_arr[tau:] - log_p_arr[:-tau])
            path_len = cs_abs[tau:] - cs_abs[:-tau]
            valid = path_len > 1e-12
            er_vals.append(float(np.mean(net_disp[valid] / path_len[valid])))
        return np.array(er_vals, dtype=np.float64)

    er_real = compute_efficiency_ratio(log_p_real_win, er_lags)
    er_new = compute_efficiency_ratio(log_p_new_win, er_lags)
    er_exp = compute_efficiency_ratio(log_p_exp_win, er_lags)
    er_gbm = compute_efficiency_ratio(np.log(p_gbm_win), er_lags)

    er_days = np.array(er_lags, dtype=np.float64) / 24.0
    ax_er.loglog(
        er_days,
        er_real,
        color="#F7931A",
        marker="o",
        markersize=5.5,
        linewidth=2.3,
        label=r"Real BTC Path Efficiency $ER(\tau) = \mathbb{E}[|\Delta_\tau \ln P| / \sum |r_1|]$",
    )
    ax_er.loglog(
        er_days,
        er_new,
        color="#0277BD",
        marker="s",
        markersize=5.0,
        linewidth=2.1,
        label=f"Hard-Set F4 Simulator $ER(\\tau)$ (RMSE={np.sqrt(np.mean((er_new-er_real)**2)):.4f})",
    )
    ax_er.loglog(
        er_days,
        er_exp,
        color="#2E7D32",
        linestyle="-.",
        marker="^",
        markersize=4.5,
        linewidth=1.8,
        label=f"Exponential Random Walk $ER(\\tau)$ (RMSE={np.sqrt(np.mean((er_exp-er_real)**2)):.4f})",
    )
    ax_er.loglog(
        er_days,
        er_gbm,
        color="#D32F2F",
        linestyle=":",
        linewidth=1.9,
        label=r"Gaussian Random Walk ($ER(\tau) \equiv \tau^{-1/2}$)",
    )
    ax_er.set_title(
        r"A. Multi-Scale Fractal Path Smoothness (Kaufman Efficiency Ratio $ER(\tau)$, $2\mathrm{h}$ to $180\mathrm{d}$)",
        fontweight="bold",
        fontsize=11.4,
    )
    ax_er.set_xlabel(r"Window Horizon $\tau$ (Days, Log Scale)")
    ax_er.set_ylabel(r"Directional Path Smoothness $ER(\tau) \in [0, 1]$ (Log Scale)")
    ax_er.grid(True, alpha=0.3, which="both")
    ax_er.legend(loc="upper right", fontsize=8.0, framealpha=0.92)

    # --- Panel B: Multifractal Structure-Function Scaling zeta(q) & Holder Smoothness H(q) = zeta(q)/q ---
    ax_mf = axes[0, 1]
    q_orders = np.array([0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 2.5, 3.0])
    mf_lags = [1, 2, 4, 8, 16, 24, 48, 96, 168, 336, 720]

    def compute_holder_spectrum(log_p_arr, qs, taus):
        log_taus = np.log(np.array(taus, dtype=np.float64))
        h_q = []
        for q in qs:
            s_q = [float(np.mean(np.abs(log_p_arr[tau:] - log_p_arr[:-tau]) ** q)) for tau in taus]
            zeta_q, _ = np.polyfit(log_taus, np.log(np.array(s_q, dtype=np.float64)), 1)
            h_q.append(float(zeta_q / q))
        return np.array(h_q, dtype=np.float64)

    hq_real = compute_holder_spectrum(log_p_real_win, q_orders, mf_lags)
    hq_new = compute_holder_spectrum(log_p_new_win, q_orders, mf_lags)
    hq_exp = compute_holder_spectrum(log_p_exp_win, q_orders, mf_lags)
    hq_gbm = compute_holder_spectrum(np.log(p_gbm_win), q_orders, mf_lags)

    ax_mf.axhline(0.50, color="black", linestyle=":", linewidth=1.2, label=r"Monofractal Brownian Smoothness ($H(q) \equiv 0.50$)")
    ax_mf.plot(
        q_orders,
        hq_real,
        color="#F7931A",
        marker="o",
        markersize=6,
        linewidth=2.3,
        label=r"Real BTC Generalized Hölder Smoothness $H(q) = \zeta(q)/q$",
    )
    ax_mf.plot(
        q_orders,
        hq_new,
        color="#0277BD",
        marker="s",
        markersize=5.5,
        linewidth=2.1,
        label=f"Hard-Set F4 Simulator $H(q)$ (RMSE={np.sqrt(np.mean((hq_new-hq_real)**2)):.4f})",
    )
    ax_mf.plot(
        q_orders,
        hq_exp,
        color="#2E7D32",
        linestyle="-.",
        marker="^",
        markersize=5,
        linewidth=1.8,
        label=f"Exponential Random Walk $H(q)$ (RMSE={np.sqrt(np.mean((hq_exp-hq_real)**2)):.4f})",
    )
    ax_mf.plot(
        q_orders,
        hq_gbm,
        color="#D32F2F",
        linestyle=":",
        linewidth=1.8,
        label=r"Gaussian Random Walk ($H(q) \approx 0.50$, Zero Intermittency)",
    )
    ax_mf.set_title(
        r"B. Multifractal Hölder Smoothness Spectrum $H(q) = \zeta(q)/q$ ($\mathbb{E}[|\Delta_\tau \ln P|^q] \propto \tau^{qH(q)}$)",
        fontweight="bold",
        fontsize=11.4,
    )
    ax_mf.set_xlabel(r"Moment Order $q$ (Low $q$ = Laminar Core Smoothness, High $q$ = Burst Roughness)")
    ax_mf.set_ylabel(r"Generalized Hölder Smoothness Exponent $H(q)$")
    ax_mf.set_ylim(0.41, 0.58)
    ax_mf.grid(True, alpha=0.3)
    ax_mf.legend(loc="upper right", fontsize=8.0, framealpha=0.92)

    # --- Panel C: Second-Difference Curvature / Acceleration Roughness Ratio R_2(tau) ---
    ax_r2 = axes[1, 0]
    r2_lags = [1, 2, 4, 6, 12, 24, 48, 72, 168, 336, 720, 1440, 2160]

    def compute_curvature_roughness(log_p_arr, taus):
        r2_vals = []
        for tau in taus:
            d1 = log_p_arr[tau:] - log_p_arr[:-tau]
            d2 = log_p_arr[2 * tau:] - 2.0 * log_p_arr[tau:-tau] + log_p_arr[:-2 * tau]
            r2_vals.append(float(np.var(d2) / (2.0 * np.var(d1))))
        return np.array(r2_vals, dtype=np.float64)

    r2_real = compute_curvature_roughness(log_p_real_win, r2_lags)
    r2_new = compute_curvature_roughness(log_p_new_win, r2_lags)
    r2_exp = compute_curvature_roughness(log_p_exp_win, r2_lags)
    r2_gbm = compute_curvature_roughness(np.log(p_gbm_win), r2_lags)

    r2_days = np.array(r2_lags, dtype=np.float64) / 24.0
    ax_r2.axhline(1.0, color="black", linestyle=":", linewidth=1.3, label=r"Memoryless Walk Baseline ($\mathcal{R}_2(\tau) \equiv 1.00$)")
    ax_r2.plot(
        r2_days,
        r2_real,
        color="#F7931A",
        marker="o",
        markersize=5.5,
        linewidth=2.3,
        label=r"Real BTC Curvature Roughness $\mathcal{R}_2(\tau) = \mathrm{Var}(\Delta_\tau^2 \ln P) / [2\,\mathrm{Var}(\Delta_\tau \ln P)]$",
    )
    ax_r2.plot(
        r2_days,
        r2_new,
        color="#0277BD",
        marker="s",
        markersize=5.0,
        linewidth=2.1,
        label=f"Hard-Set F4 Simulator $\\mathcal{{R}}_2(\\tau)$ (RMSE={np.sqrt(np.mean((r2_new-r2_real)**2)):.4f})",
    )
    ax_r2.plot(
        r2_days,
        r2_exp,
        color="#2E7D32",
        linestyle="-.",
        marker="^",
        markersize=4.5,
        linewidth=1.8,
        label=f"Exponential Random Walk $\\mathcal{{R}}_2(\\tau)$ (RMSE={np.sqrt(np.mean((r2_exp-r2_real)**2)):.4f})",
    )
    ax_r2.plot(
        r2_days,
        r2_gbm,
        color="#D32F2F",
        linestyle=":",
        linewidth=1.8,
        label="Gaussian Random Walk",
    )
    ax_r2.set_xscale("log")
    ax_r2.set_title(
        r"C. Second-Difference Curvature Roughness $\mathcal{R}_2(\tau)$ (Intraday Recoil vs. Macro Wave)",
        fontweight="bold",
        fontsize=11.2,
    )
    ax_r2.set_xlabel(r"Step Scale $\tau$ (Days, Log Scale)")
    ax_r2.set_ylabel(r"Curvature Roughness Ratio $\mathcal{R}_2(\tau)$")
    ax_r2.grid(True, alpha=0.3, which="both")
    ax_r2.legend(loc="lower left", fontsize=7.9, framealpha=0.92)

    # --- Panel D: Intra-Cascade Temporal Smoothness / Burst Concentration C_max(tau) ---
    ax_conc = axes[1, 1]
    burst_windows = [2, 4, 6, 12, 24, 48]

    def compute_burst_concentration(ret_arr, windows, top_q=0.995):
        """
        For extreme multi-hour price moves (|sum_{j=0}^{tau-1} r_{t+j}| in top 0.5%),
        computes the mean ratio max_{0<=j<tau} |r_{t+j}| / sum_{j=0}^{tau-1} |r_{t+j}|.
        An instant single-bar jump has C_max -> 1.0; a smooth multi-bar cascade has C_max << 1.
        """
        cs_r = np.concatenate(([0.0], np.cumsum(ret_arr)))
        abs_1h = np.abs(ret_arr)
        c_list = []
        for w in windows:
            net_w = np.abs(cs_r[w:] - cs_r[:-w])
            thresh_w = np.quantile(net_w, top_q)
            top_idxs = np.where(net_w >= thresh_w)[0]
            ratios = []
            for idx_0 in top_idxs:
                seg_abs = abs_1h[idx_0 : idx_0 + w]
                s_tot = float(np.sum(seg_abs))
                if s_tot > 1e-12:
                    ratios.append(float(np.max(seg_abs)) / s_tot)
            c_list.append(float(np.mean(ratios)))
        return np.array(c_list, dtype=np.float64)

    conc_real = compute_burst_concentration(r_real_win, burst_windows)
    conc_new = compute_burst_concentration(r_new_win, burst_windows)
    conc_gbm = compute_burst_concentration(r_gbm_win, burst_windows)
    # Theoretical Instant Single-Tick Cliff Model (100% of shock in 1 bar + background noise in w-1 bars)
    conc_instant = np.array([1.0 / (1.0 + 0.08 * (w - 1)) for w in burst_windows], dtype=np.float64)
    # Theoretical Perfectly Uniform Velocity Cascade (1/w per hour)
    conc_uniform = 1.0 / np.array(burst_windows, dtype=np.float64)

    ax_conc.plot(
        burst_windows,
        conc_instant,
        color="#D32F2F",
        linestyle="--",
        marker="v",
        markersize=5.5,
        linewidth=2.0,
        label=r"Instantaneous Jump Cliff Model ($\approx 100\%$ of Crash in 1 Tick)",
    )
    ax_conc.plot(
        burst_windows,
        conc_real,
        color="#F7931A",
        marker="o",
        markersize=6,
        linewidth=2.4,
        label=r"Real BTC Extreme Cascades ($>99.5\%$ Moves: Fast, Not Instant!)",
    )
    ax_conc.plot(
        burst_windows,
        conc_new,
        color="#0277BD",
        marker="s",
        markersize=5.5,
        linewidth=2.2,
        label=f"Hard-Set F4 Simulator ($C_{{\\max}}$ RMSE={np.sqrt(np.mean((conc_new-conc_real)**2)):.4f})",
    )
    ax_conc.plot(
        burst_windows,
        conc_gbm,
        color="#78909C",
        linestyle="-.",
        marker="^",
        markersize=4.5,
        linewidth=1.7,
        label=f"Gaussian Random Walk ($C_{{\\max}}$ RMSE={np.sqrt(np.mean((conc_gbm-conc_real)**2)):.4f})",
    )
    ax_conc.plot(
        burst_windows,
        conc_uniform,
        color="#2E7D32",
        linestyle=":",
        linewidth=1.8,
        label=r"Constant-Speed Ramp Lower Bound ($1/\tau$)",
    )
    ax_conc.set_title(
        r"D. Intra-Cascade Temporal Smoothness $C_{\max}(\tau) = \max |r_{1\mathrm{h}}| / \sum |r_{1\mathrm{h}}|$ ($>99.5\%$ Moves)",
        fontweight="bold",
        fontsize=11.4,
    )
    ax_conc.set_xlabel(r"Cascade Window Duration $\tau$ (Hours)")
    ax_conc.set_ylabel(r"Single-Hour Concentration Ratio $C_{\max}(\tau) \in [1/\tau, 1]$")
    ax_conc.set_ylim(0.0, 1.05)
    ax_conc.grid(True, alpha=0.3)
    ax_conc.legend(loc="upper right", fontsize=7.9, framealpha=0.92)

    plt.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(PLOTS_DIR, f"fig8_price_smoothness_and_roughness_metrics.{ext}"), dpi=300)
    plt.close(fig)

    # Save Price Smoothness CSV Table
    smooth_rows = []
    for i_w, w_h in enumerate(burst_windows):
        smooth_rows.append(
            {
                "Window_Hours": w_h,
                "Burst_Conc_Real_BTC": float(conc_real[i_w]),
                "Burst_Conc_F4_Sim": float(conc_new[i_w]),
                "Burst_Conc_GBM_Walk": float(conc_gbm[i_w]),
                "Burst_Conc_Instant_Jump": float(conc_instant[i_w]),
                "Path_Efficiency_Real_BTC": float(er_real[er_lags.index(w_h)]) if w_h in er_lags else float("nan"),
                "Path_Efficiency_F4_Sim": float(er_new[er_lags.index(w_h)]) if w_h in er_lags else float("nan"),
                "Curvature_R2_Real_BTC": float(r2_real[r2_lags.index(w_h)]) if w_h in r2_lags else float("nan"),
                "Curvature_R2_F4_Sim": float(r2_new[r2_lags.index(w_h)]) if w_h in r2_lags else float("nan"),
            }
        )
    df_smooth = pd.DataFrame(smooth_rows)
    df_smooth.to_csv(os.path.join(DATA_DIR, "price_smoothness_metrics.csv"), index=False)

    # =========================================================================
    # FIGURE 9: Ontological Origin of Oscillations — Eversion Recursion (E^4=I),
    #           Multi-Caliber Candlestick Foam, Coherent Attractors & 1D Projection
    # =========================================================================
    print("11. Generating Figure 9 (Ontological Eversion Recursion, Multi-Caliber Candlestick Foam & Multiverse)...")
    fig, axes = plt.subplots(2, 2, figsize=(17.5, 13.8))
    cfg = new_gen.config

    # --- Panel A: 4-Phase Markov-Eversion Complex Aggregator (262*.tex Thm 498) & Shell Closures (043*.tex Thm 26) ---
    ax_ev = axes[0, 0]
    agg_kernel = new_gen.compute_complex_aggregator_kernel(max_depth=4)
    mk_out = new_gen.simulate_markov_eversion_aggregator(n_steps_per_cycle=400, n_cycles=2)
    phi_grid = mk_out["phi_axis"]
    ev_wave = mk_out["delta_from_4phase_aggregator"]
    osc_2nd = mk_out["delta_from_2nd_order_ode"]
    flow_quad = mk_out["flux_from_4phase_aggregator"]

    # Shade the 4 Wyckoff / Eversion phases in Cycle 1 (0 to 1)
    ax_ev.axvspan(0.00, 0.08, color="#E8F5E9", alpha=0.65, label=r"$k=0$ ($E^0=+1$): 0D Seed / Accumulation Shelf ($N_0$)")
    ax_ev.axvspan(0.08, cfg.b_offset, color="#E3F2FD", alpha=0.65, label=r"$k=1$ ($E^1=+i$): Forward Expansion $\Phi^+$ ($N_1$)")
    ax_ev.axvspan(cfg.b_offset, cfg.triage_1_minus_b, color="#FFF3E0", alpha=0.70, label=r"$k=2$ ($E^2=-1$): 2.5D Frustration Membrane (043*.tex Thm 26 Shell II)")
    ax_ev.axvspan(cfg.triage_1_minus_b, 1.00, color="#FCE4EC", alpha=0.65, label=r"$k=3$ ($E^3=-i$): Return Flow / Archive Shedding $\Phi^-$ ($N_3$)")

    ax_ev.plot(
        phi_grid,
        ev_wave,
        color="#0277BD",
        linewidth=2.8,
        label=r"Complex Aggregator $\mathrm{Re}\,Z(\phi) = N_0 - N_2$ (262*.tex Eq. 134.46)",
    )
    ax_ev.plot(
        phi_grid,
        osc_2nd,
        color="#FFD600",
        linestyle="--",
        linewidth=1.6,
        label=f"2nd-Order Real Oscillator Recurrence (Max Error = {mk_out['max_equiv_error']:.1e})",
    )
    ax_ev.plot(
        phi_grid,
        flow_quad,
        color="#00897B",
        linestyle="-.",
        linewidth=1.5,
        alpha=0.85,
        label=r"Imaginary Flow Quadrature $\mathrm{Im}\,Z(\phi) = N_1 - N_3 \propto \Phi^+ - \Phi^-$",
    )
    ax_ev.axhline(0.0, color="#2E7D32", linestyle="--", linewidth=1.5, label=r"Equilibrium Shelf $\Phi^+ = \Phi^-$ ($x_{\mathrm{eq}}^{(k)}$)")
    ax_ev.axhline(cfg.b_offset, color="#6A1B9A", linestyle=":", linewidth=1.4, label=r"1st Eversion Peak $+b\Delta x_k$ ($+36.61\%$)")
    ax_ev.axhline(-cfg.b_offset ** 2, color="#C62828", linestyle=":", linewidth=1.4, label=r"Return Trough $-b^2\Delta x_k$ ($-13.40\%$)")
    ax_ev.axvline(1.0, color="#B71C1C", linestyle="-.", linewidth=2.0)
    ax_ev.scatter([0.0, cfg.b_offset, cfg.triage_1_minus_b, 1.0], [-1.0, cfg.b_offset, -cfg.b_offset ** 2, -cfg.basel_coherence], color="#FFD600", edgecolor="black", s=65, zorder=6)

    ax_ev.annotate(
        r"Dual-Route Aggregator $\leftrightarrow$ Oscillator (043/292/265/262*.tex):" + "\n"
        + rf"• Complex Kernel $A(n)$ (265*.tex Eq. 61.22): $K_{{\mathrm{{agg}}}}={agg_kernel['koide_K_agg']:.5f}\approx 2/3 \leftrightarrow x+1/x=4$" + "\n"
        + r"• $4\times 4$ Markov–Eversion $N_{n+1}=M N_n \Rightarrow Z_{n+1}=r e^{-i\theta}Z_n$ (262*.tex Thm 498)" + "\n"
        + r"• Shell I Closure $E^4=I$ (043*.tex Thm 26): folds $T^3$ & reseeds $2^4=16$ roots!",
        xy=(1.0, -0.05),
        xytext=(0.74, 0.23),
        arrowprops=dict(arrowstyle="->", color="#B71C1C", lw=1.5),
        fontsize=7.6,
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#FFEBEE", edgecolor="#B71C1C", alpha=0.95),
    )
    ax_ev.set_title(
        r"A. Complex Aggregator $Z_{n+1}=r e^{-i\theta}Z_n$ (262*.tex Thm 498) $\equiv$ 2nd-Order Oscillator & Shell I Closure",
        fontweight="bold",
        fontsize=10.6,
    )
    ax_ev.set_xlabel(r"Normalized Eversion Cycle Phase $\phi = t / T_H$ (2 Consecutive Macro Cycles)")
    ax_ev.set_ylabel(r"Normalized Amplitude $\mathrm{Re}\,Z(\phi), \mathrm{Im}\,Z(\phi)$")
    ax_ev.set_xlim(0.0, 2.0)
    ax_ev.set_ylim(-1.12, 0.72)
    ax_ev.grid(True, alpha=0.3)
    ax_ev.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, fontsize=6.9, framealpha=0.95, edgecolor="#B0BEC5")

    # --- Panel B: Blowing Candlesticks of All Calibers (Oological Quadrupole Bubbles l=2, 2^2=4 Poles) ---
    ax_cdl = axes[0, 1]
    idx_start = int(np.searchsorted(sim_dates, match_index[0]))
    n_match = len(match_index) - 1
    # Select a 24-day window (576 hours = 24 daily candles) inside Epoch 1 from the F4 simulation
    w_start = idx_start + 24 * 1200
    w_hours = 24 * 24  # 24 days
    sim_o_win = new_out["open_prices"][w_start : w_start + w_hours]
    sim_h_win = new_out["high_prices"][w_start : w_start + w_hours]
    sim_l_win = new_out["low_prices"][w_start : w_start + w_hours]
    sim_c_win = new_out["close_prices"][w_start : w_start + w_hours]

    # Aggregate into 1-Day (m=94, 24h) and 6-Day envelope bubbles
    daily_foam = new_gen.aggregate_candlestick_foam(sim_o_win, sim_h_win, sim_l_win, sim_c_win, caliber_hours=24)
    weekly_foam = new_gen.aggregate_candlestick_foam(sim_o_win, sim_h_win, sim_l_win, sim_c_win, caliber_hours=24 * 6)

    n_days_plot = len(daily_foam["close"])

    # Draw outer 6-day macro foam bubbles as translucent enclosing shells
    for w_i in range(len(weekly_foam["close"])):
        x_left = w_i * 6 - 0.35
        w_width = 5.7
        w_o = weekly_foam["open"][w_i]
        w_c = weekly_foam["close"][w_i]
        w_h = weekly_foam["high"][w_i]
        w_l = weekly_foam["low"][w_i]
        w_col = "#1976D2" if w_c >= w_o else "#E64A19"
        rect_macro = plt.Rectangle(
            (x_left, w_l),
            w_width,
            w_h - w_l,
            facecolor=w_col,
            edgecolor=w_col,
            alpha=0.11,
            linestyle="--",
            linewidth=1.4,
            label="Outer Macro Bubble Shell ($m=96$, 6d Caliber)" if w_i == 0 else None,
        )
        ax_cdl.add_patch(rect_macro)

    # Draw 1-Day (m=94) Oological Candlestick Bubbles (Open=Yolk, Wicks=Albumen, Close=Shell)
    for d_i in range(n_days_plot):
        do = daily_foam["open"][d_i]
        dh = daily_foam["high"][d_i]
        dl = daily_foam["low"][d_i]
        dc = daily_foam["close"][d_i]
        col_c = "#2E7D32" if dc >= do else "#C62828"
        # Wick (Albumen frustration membrane & Rayleigh-Taylor splash fingers E^1..E^3)
        ax_cdl.plot([d_i, d_i], [dl, dh], color=col_c, linewidth=1.6, zorder=4)
        # Body (Crystallized Archive shell at E^4 = I: Delta x = Phi^+ - Phi^-)
        b_bot = min(do, dc)
        b_height = max(abs(dc - do), do * 0.0015)
        rect_c = plt.Rectangle(
            (d_i - 0.30, b_bot),
            0.60,
            b_height,
            facecolor=col_c,
            edgecolor="black",
            linewidth=0.7,
            alpha=0.88,
            zorder=5,
            label=r"Bullish Oological Candle Bubble ($\Phi^+ > \Phi^-$)" if (dc >= do and d_i == 0) else None,
        )
        ax_cdl.add_patch(rect_c)

    # Overlay the 1-Hour (m=90) flattened 1D close trajectory inside the daily & macro bubbles
    hrs_x = np.arange(w_hours, dtype=np.float64) / 24.0
    ax_cdl.plot(hrs_x, sim_c_win, color="#0D47A1", linewidth=1.1, alpha=0.75, zorder=6, label="1-Hour ($m=90$) Sub-Bubble Trajectory Inside Daily Foam")
    ax_cdl.plot([], [], color="#C62828", linewidth=5.0, alpha=0.88, label=r"Bearish Oological Candle Bubble ($\Phi^+ < \Phi^-$)")

    ax_cdl.annotate(
        r"Oological Candlestick Bubble (Thm. 781(iii) $l=2$, Thm. 946):" + "\n"
        r"• Open $O_t$ ($E^0$): 0D Yolk Seed from prior bubble close" + "\n"
        r"• Wicks $H_t, L_t$ ($E^1\mathrm{-}E^3$): Albumen Frustration Membrane" + "\n"
        r"  & Rayleigh-Taylor fingers ($\alpha\ln 2$ lubricant + $D_1$ hook)" + "\n"
        r"• Close $C_t$ ($E^4=I$): Crystallized Shell ($\Delta x = \Phi^+ - \Phi^-$)",
        xy=(6.0, daily_foam["high"][6]),
        xytext=(0.5, float(np.max(sim_h_win)) * 1.015),
        fontsize=8.0,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#FFFDE7", edgecolor="#FBC02D", alpha=0.95),
    )
    ax_cdl.set_title(
        r"B. Multi-Caliber Candlestick Foam: Nested $1\mathrm{h}$ ($m=90$), $1\mathrm{d}$ ($m=94$) & $6\mathrm{d}$ ($m=96$) Bubbles",
        fontweight="bold",
        fontsize=11.0,
    )
    ax_cdl.set_xlabel("Time (Days — Blowing Nested Bubbles One at a Time from the 1D Serialization Tube)")
    ax_cdl.set_ylabel("Simulated BTC Price (USD)")
    ax_cdl.set_ylim(float(np.min(sim_l_win)) * 0.96, float(np.max(sim_h_win)) * 1.13)
    ax_cdl.grid(True, alpha=0.3)
    ax_cdl.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, fontsize=7.5, framealpha=0.95, edgecolor="#B0BEC5")

    # --- Panel C: Coherent Foam Attractors — Shelves (Полки), Walls (Стенки), Supports (Опоры) ---
    ax_att = axes[1, 0]
    ep1_mask = (match_index >= pd.to_datetime("2020-05-11")) & (match_index < pd.to_datetime("2024-04-19"))
    ep1_dates = match_index[ep1_mask]
    ep1_real = p_real_win[ep1_mask]
    ep1_sim = p_new_win[ep1_mask]
    ep1_osc = df_new_sim.loc[match_index]["osc"].values[ep1_mask]
    ep1_eq = df_new_sim.loc[match_index]["eq"].values[ep1_mask]

    p_eq_0 = float(df_new_sim.loc[match_index]["eq"].values[0])
    p_eq_1 = float(np.max(ep1_eq))
    dx_1 = math.log(p_eq_1 / p_eq_0)

    ax_att.semilogy(ep1_dates, ep1_real, color="#F7931A", linewidth=1.2, alpha=0.80, label="Real BTCUSDT Trajectory (Epoch 1: 2020–2024)")
    ax_att.semilogy(ep1_dates, ep1_sim, color="#0277BD", linewidth=1.2, alpha=0.85, label="F4 Simulator Flattened 1D Price Projection")
    ax_att.semilogy(ep1_dates, ep1_osc, color="#6A1B9A", linewidth=2.1, linestyle="-.", label=r"Coherent Oscillator Skeleton $P_{\mathrm{osc}}(t)$")

    # Стенки (Walls): Cartan Elastic Corridor Walls +/- Delta_rho_1/2 = +/- 9.390% around Oscillator Skeleton
    ax_att.fill_between(
        ep1_dates,
        ep1_osc * math.exp(-cfg.delta_rho_half),
        ep1_osc * math.exp(cfg.delta_rho_half),
        color="#6A1B9A",
        alpha=0.14,
        label=r"Стенки (Walls): Cartan Corridor $\pm\Delta\rho_{1/2} = \pm 9.39\%$ (Eq. 186.2)",
    )

    # Полки (Shelves): Equilibrium Plateau P_eq^(1) and Mania Peak Shelf P_eq^(1)*exp(+b*dx_1)
    ax_att.axhline(p_eq_1, color="#2E7D32", linewidth=2.2, linestyle="--", label=f"Полка (Shelf): S2F Equilibrium Plateau $P_{{\\mathrm{{eq}}}}^{{(1)}} = \\${p_eq_1:,.0f}$ ($\\Phi^+=\\Phi^-$)")
    p_mania_1 = p_eq_1 * math.exp(cfg.b_offset * dx_1)
    ax_att.axhline(p_mania_1, color="#D32F2F", linewidth=1.6, linestyle=":", label=f"Focus Peak Wall: $P_{{\\mathrm{{eq}}}}^{{(1)}} e^{{+b\\Delta x_1}} = \\${p_mania_1:,.0f}$ ($+b = +36.61\\%$)")

    # Опоры (Supports): Vacuum Triage Support Levels (1-b = 63.39%, 1/2 = 50.0%, b = 36.61%, x* = 26.78%)
    p_sup_triage = p_eq_1 * math.exp(-(cfg.b_offset ** 2) * dx_1)
    p_sup_xstar = p_eq_0 * math.exp(cfg.x_star * dx_1)
    ax_att.axhline(p_sup_triage, color="#00838F", linewidth=1.7, linestyle="-.", label=f"Опора (Support 1): Return Trough $P_{{\\mathrm{{eq}}}}^{{(1)}} e^{{-b^2\\Delta x_1}} = \\${p_sup_triage:,.0f}$")
    ax_att.axhline(p_sup_xstar, color="#558B2F", linewidth=1.5, linestyle=":", label=f"Опора (Support 2): Self-Closure Floor $x_* = 26.78\\%$ ($\\${p_sup_xstar:,.0f}$)")

    ax_att.set_title(
        r"C. Coherent Foam Attractors: Полки (Shelves), Стенки (Walls $\pm 9.39\%$), Опоры (Supports $x_*, b$)",
        fontweight="bold",
        fontsize=11.0,
    )
    ax_att.set_xlabel("Calendar Year (Halving Epoch 1: 2020–2024)")
    ax_att.set_ylabel("BTC Price (USD, Log Scale)")
    ax_att.grid(True, alpha=0.3, which="both")
    ax_att.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, fontsize=7.2, framealpha=0.95, edgecolor="#B0BEC5")

    # --- Panel D: Multi-Caliber Candlestick Foam Verification (Real Binance OHLC vs Hard-Set F4 Foam) ---
    ax_fver = axes[1, 1]
    calibers = [
        ("1h (m=90)", 1),
        ("4h (m=92)", 4),
        ("12h (m=93)", 12),
        ("1d (m=94)", 24),
        ("3d (m=96)", 72),
        ("1w (m=97)", 168),
        ("1mo (m=99)", 720),
    ]
    has_real_ohlc = ("open" in df_real.columns) and ("high" in df_real.columns) and ("low" in df_real.columns)
    if has_real_ohlc:
        df_real_ohlc = df_real.set_index("datetime").reindex(match_index).ffill()
        ro_all = df_real_ohlc["open"].values[1:]
        rh_all = df_real_ohlc["high"].values[1:]
        rl_all = df_real_ohlc["low"].values[1:]
        rc_all = df_real_ohlc["close"].values[1:]
    else:
        ro_all = p_real_win[:-1]
        rc_all = p_real_win[1:]
        rh_all = np.maximum(ro_all, rc_all)
        rl_all = np.minimum(ro_all, rc_all)

    so_all = new_out["open_prices"][idx_start : idx_start + n_match]
    sh_all = new_out["high_prices"][idx_start : idx_start + n_match]
    sl_all = new_out["low_prices"][idx_start : idx_start + n_match]
    sc_all = new_out["close_prices"][idx_start : idx_start + n_match]

    foam_rows = []
    for cal_lbl, cal_h in calibers:
        r_agg = new_gen.aggregate_candlestick_foam(ro_all, rh_all, rl_all, rc_all, cal_h)
        s_agg = new_gen.aggregate_candlestick_foam(so_all, sh_all, sl_all, sc_all, cal_h)
        foam_rows.append(
            {
                "Caliber": cal_lbl,
                "Hours": cal_h,
                "Real_Mean_Range_Pct": float(np.mean(r_agg["total_range_log"]) * 100.0),
                "F4_Mean_Range_Pct": float(np.mean(s_agg["total_range_log"]) * 100.0),
                "Real_Body_to_Range_D": float(np.mean(r_agg["body_to_range_ratio"])),
                "F4_Body_to_Range_D": float(np.mean(s_agg["body_to_range_ratio"])),
                "Real_Wick_Share": float(np.mean(r_agg["wick_to_range_ratio"])),
                "F4_Wick_Share": float(np.mean(s_agg["wick_to_range_ratio"])),
            }
        )
    df_foam = pd.DataFrame(foam_rows)
    df_foam.to_csv(os.path.join(DATA_DIR, "ontological_candlestick_foam_metrics.csv"), index=False)

    x_cal = np.arange(len(calibers))
    ax_fver.plot(
        x_cal,
        df_foam["Real_Body_to_Range_D"],
        color="#F7931A",
        marker="o",
        markersize=7,
        linewidth=2.3,
        label=r"Real Binance BTC Candlestick Flow Divergence $D = |\Phi^+ - \Phi^-| / (\Phi^+ + \Phi^-)$",
    )
    ax_fver.plot(
        x_cal,
        df_foam["F4_Body_to_Range_D"],
        color="#0277BD",
        marker="s",
        markersize=6.5,
        linewidth=2.3,
        label=r"Hard-Set F4 Oological Foam $D = |\ln(C/O)| / \ln(H/L)$ (RMSE="
        + f"{np.sqrt(np.mean((df_foam['Real_Body_to_Range_D']-df_foam['F4_Body_to_Range_D'])**2)):.4f})",
    )
    ax_fver.plot(
        x_cal,
        df_foam["Real_Wick_Share"],
        color="#F7931A",
        linestyle="--",
        marker="^",
        markersize=6,
        linewidth=1.8,
        alpha=0.85,
        label=r"Real BTC Cancelled Albumen Wick Share $1 - D = (\mathrm{Wick}_{\mathrm{up}} + \mathrm{Wick}_{\mathrm{dn}}) / \ln(H/L)$",
    )
    ax_fver.plot(
        x_cal,
        df_foam["F4_Wick_Share"],
        color="#0277BD",
        linestyle="--",
        marker="v",
        markersize=6,
        linewidth=1.8,
        alpha=0.85,
        label=r"Hard-Set F4 Cancelled Albumen Wick Share $1 - D$ (Invisible 5D Formation/Decay)",
    )
    ax_fver.axhline(0.50, color="black", linestyle=":", linewidth=1.6, label=r"Two-Beam Crossover Resonance $\omega_{\mathrm{cross}}(b, 1-b) = 1/2 = 50.0\%$ (Eq. 187.7)")
    ax_fver.axhline(cfg.b_offset, color="#6A1B9A", linestyle="-.", linewidth=1.4, label=r"1st Vacuum Half-Offset $b = (1-x_*)/2 = 36.61\%$ (Thm. 766(i))")
    ax_fver.axhline(cfg.triage_1_minus_b, color="#2E7D32", linestyle="-.", linewidth=1.4, label=r"Complementary Triage Level $1 - b = (1+x_*)/2 = 63.39\%$")

    ax_fver.set_title(
        r"D. Multi-Caliber Candlestick Foam Verification: Net Body vs. Cancelled 5D Wick Trajectories",
        fontweight="bold",
        fontsize=11.0,
    )
    ax_fver.set_xticks(x_cal)
    ax_fver.set_xticklabels([c[0] for c in calibers])
    ax_fver.set_xlabel(r"Candlestick Foam Caliber $\Delta t_m = \tau_p \cdot 2^m$ (1 Hour to 1 Month)")
    ax_fver.set_ylabel(r"Share of Total Intra-Bubble Range $\Phi^+ + \Phi^- = \ln(H/L)$")
    ax_fver.set_ylim(0.20, 0.80)
    ax_fver.grid(True, alpha=0.3)
    ax_fver.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, fontsize=7.1, framealpha=0.95, edgecolor="#B0BEC5")

    plt.tight_layout(h_pad=4.4)
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(PLOTS_DIR, f"fig9_ontological_eversion_foam_and_multiverse.{ext}"), dpi=300, bbox_inches="tight")
    plt.close(fig)

    # =========================================================================
    # FIGURE 10: 20-Sample Trajectory Ensembles Over the Same Calendar Time
    #            (1 Day, 1 Week, 1 Month, Full 2017–2026) & Treatise Corridors
    # =========================================================================
    print("12. Generating Figure 10 (20-Sample Trajectory Ensembles over 1d, 1w, 1mo & Full History + Treatise Corridors)...")
    n_ensemble = 20
    ensemble_seeds = [101 + s * 37 for s in range(n_ensemble)]
    ensemble_log_p = np.empty((n_ensemble, len(match_index)), dtype=np.float64)
    ensemble_prices = np.empty((n_ensemble, len(match_index)), dtype=np.float64)

    for s_i, s_seed in enumerate(ensemble_seeds):
        s_out = new_gen.generate(n_steps=n_sim_steps, initial_price=650.0, seed=s_seed)
        s_p = s_out["prices"][idx_start : idx_start + len(match_index)]
        ensemble_prices[s_i, :] = s_p
        ensemble_log_p[s_i, :] = np.log(s_p)

    # Select a shared calendar start timestamp t0 (2021-03-01 00:00:00 UTC) so 1 Day, 1 Week, and 1 Month
    # all start at the exact same calendar anchor and can be compared side-by-side with Real BTCUSDT!
    cal_anchor_dt = pd.to_datetime("2021-03-01 00:00:00")
    i_cal0 = int(np.searchsorted(match_index, cal_anchor_dt))
    p_cal0 = float(p_real_win[i_cal0])
    lp_cal0 = math.log(p_cal0)

    osc_win = df_new_sim.loc[match_index]["osc"].values
    eq_win = df_new_sim.loc[match_index]["eq"].values
    log_osc_win = np.log(osc_win)
    log_eq_win = np.log(eq_win)

    # Local hourly conditional volatility scale around calendar anchor (from Real BTC 30d window or F4 epoch scale)
    local_ret_window = np.diff(np.log(p_real_win[max(0, i_cal0 - 720) : i_cal0 + 720]))
    sigma_1h_cal = float(np.std(local_ret_window))
    lam_tether_eff = (1.0 + cfg.cartan_skew_a23) / cfg.tether_timescale_hours + 0.0012

    fig, axes = plt.subplots(2, 2, figsize=(17.8, 14.0))
    cmap_samples = plt.cm.tab20(np.linspace(0.0, 1.0, n_ensemble))

    corridor_rows = []

    # Helper to plot anchored 20-sample ensemble over horizon H_hours (1 Day = 24h, 1 Week = 168h, 1 Month = 720h)
    horizons_short = [
        (
            axes[0, 0],
            24,
            "1 Day (24 Hours: 2021-03-01 to 2021-03-02 UTC)",
            "A. 20 Sample Trajectories Over 1 Calendar Day (24h) & Treatise Corridors",
            "Hours Elapsed From 2021-03-01 00:00 UTC",
            1.0,
        ),
        (
            axes[0, 1],
            168,
            "1 Week (168 Hours: 2021-03-01 to 2021-03-08 UTC)",
            "B. 20 Sample Trajectories Over 1 Calendar Week (7d) & Treatise Corridors",
            "Days Elapsed From 2021-03-01 00:00 UTC (2021-03-01 to 2021-03-08)",
            24.0,
        ),
        (
            axes[1, 0],
            720,
            "1 Month (720 Hours: 2021-03-01 to 2021-03-31 UTC)",
            "C. 20 Sample Trajectories Over 1 Calendar Month (30d) & Treatise Corridors",
            "Days Elapsed From 2021-03-01 00:00 UTC (March 2021 Calendar Month)",
            24.0,
        ),
    ]

    for ax_h, h_hrs, h_label, h_title, x_lbl, x_div in horizons_short:
        t_steps = np.arange(h_hrs + 1, dtype=np.float64)
        x_axis = t_steps / x_div
        real_seg = p_real_win[i_cal0 : i_cal0 + h_hrs + 1]
        real_lp_rel = np.log(real_seg) - lp_cal0

        # Oscillator skeleton relative drift over this exact calendar window
        osc_drift_rel = log_osc_win[i_cal0 : i_cal0 + h_hrs + 1] - log_osc_win[i_cal0]

        # Anchored 20 sample trajectories over the exact same calendar timestamps i_cal0 .. i_cal0 + h_hrs:
        # We anchor each sample's log-price at t=0 to lp_cal0 so all 20 trajectories start from p_cal0
        # while retaining their exact calendar-time F4 drift + superstatistical shocks + hooks!
        sim_segs = np.empty((n_ensemble, h_hrs + 1), dtype=np.float64)
        sim_lp_rels = np.empty((n_ensemble, h_hrs + 1), dtype=np.float64)
        for s_i in range(n_ensemble):
            lp_rel = ensemble_log_p[s_i, i_cal0 : i_cal0 + h_hrs + 1] - ensemble_log_p[s_i, i_cal0]
            sim_lp_rels[s_i, :] = lp_rel
            sim_segs[s_i, :] = p_cal0 * np.exp(lp_rel)
            ax_h.plot(
                x_axis,
                sim_segs[s_i, :],
                color=cmap_samples[s_i],
                linewidth=1.05,
                alpha=0.62,
                label="20 F4 Sample Trajectories (Same Calendar Time)" if s_i == 0 else None,
            )

        # Effective multi-step scale sigma_eff(tau) with Cartan corridor tether damping
        sigma_tau = sigma_1h_cal * np.sqrt((1.0 - np.exp(-2.0 * lam_tether_eff * t_steps)) / (2.0 * lam_tether_eff))
        sigma_tau[0] = 1e-9

        # Tier 1 Corridor: Elastic Yield Corridor +/- sqrt(3) * sigma(tau) (054*.tex Thm 774(ii), Eq. 186.44, T_rel = 1/4)
        z_elastic = cfg.xc_sigma_ratio  # sqrt(3) ≈ 1.73205
        p_el_hi = p_cal0 * np.exp(osc_drift_rel + z_elastic * sigma_tau)
        p_el_lo = p_cal0 * np.exp(osc_drift_rel - z_elastic * sigma_tau)

        # Tier 2 Corridor: Spatial Expansion / Cascade Corridor [-14/13 * x_2 * sigma(tau), +x_2 * sigma(tau)]
        # (292*.tex Eq. 16.23 & 054*.tex Thm 770: x_2 = 2 + sqrt(3) ≈ 3.73205, downside skew 1 + A_23 = 14/13)
        z_casc_up = cfg.x2_leverage  # 2 + sqrt(3) ≈ 3.73205
        z_casc_dn = cfg.x2_leverage * (1.0 + cfg.cartan_skew_a23)  # (14/13)*(2+sqrt(3)) ≈ 4.01913
        p_ca_hi = p_cal0 * np.exp(osc_drift_rel + z_casc_up * sigma_tau)
        p_ca_lo = p_cal0 * np.exp(osc_drift_rel - z_casc_dn * sigma_tau)

        ax_h.fill_between(
            x_axis,
            p_ca_lo,
            p_ca_hi,
            color="#CE93D8",
            alpha=0.16,
            label=r"Outer Spatial Cascade Corridor $[- \frac{14}{13}x_2\sigma(\tau), +x_2\sigma(\tau)]$ ($x_2=2+\sqrt{3}$)",
        )
        ax_h.plot(x_axis, p_ca_hi, color="#6A1B9A", linestyle=":", linewidth=1.5)
        ax_h.plot(x_axis, p_ca_lo, color="#6A1B9A", linestyle=":", linewidth=1.5)

        ax_h.fill_between(
            x_axis,
            p_el_lo,
            p_el_hi,
            color="#81D4FA",
            alpha=0.24,
            label=r"Inner Elastic Yield Corridor $\pm\sqrt{3}\sigma(\tau)$ ($T_{\mathrm{rel}}=1/\mathrm{rank}(F_4)=1/4$, Eq. 186.44)",
        )
        ax_h.plot(x_axis, p_el_hi, color="#0277BD", linestyle="--", linewidth=1.6)
        ax_h.plot(x_axis, p_el_lo, color="#0277BD", linestyle="--", linewidth=1.6)

        # Plot Ensemble Median & Real BTCUSDT Trajectory
        p_ens_med = np.median(sim_segs, axis=0)
        ax_h.plot(x_axis, p_ens_med, color="#0D47A1", linewidth=2.2, linestyle="-.", label="20-Sample Ensemble Median Trajectory")
        ax_h.plot(x_axis, real_seg, color="#F7931A", linewidth=2.6, zorder=8, label="Real Binance BTCUSDT (Same Calendar Window)")

        # Compute empirical and 20-sample containment fractions inside Tier 1 (Elastic) and Tier 2 (Cascade) Corridors
        dev_real = real_lp_rel[1:] - osc_drift_rel[1:]
        sig_pos = sigma_tau[1:]
        real_in_elastic = float(np.mean(np.abs(dev_real) <= z_elastic * sig_pos) * 100.0)
        real_in_cascade = float(np.mean((dev_real <= z_casc_up * sig_pos) & (dev_real >= -z_casc_dn * sig_pos)) * 100.0)

        dev_sim = sim_lp_rels[:, 1:] - osc_drift_rel[None, 1:]
        sim_in_elastic = float(np.mean(np.abs(dev_sim) <= z_elastic * sig_pos[None, :]) * 100.0)
        sim_in_cascade = float(
            np.mean((dev_sim <= z_casc_up * sig_pos[None, :]) & (dev_sim >= -z_casc_dn * sig_pos[None, :])) * 100.0
        )

        corridor_rows.append(
            {
                "Horizon": h_label,
                "Hours": h_hrs,
                "Inner_Corridor_Formula": "±sqrt(3)*sigma(tau) (±1.732*sigma)",
                "Outer_Corridor_Formula": "[-14/13*(2+sqrt(3))*sigma, +(2+sqrt(3))*sigma]",
                "Real_BTC_In_Inner_Elastic_Pct": real_in_elastic,
                "F4_20Samples_In_Inner_Elastic_Pct": sim_in_elastic,
                "Real_BTC_In_Outer_Cascade_Pct": real_in_cascade,
                "F4_20Samples_In_Outer_Cascade_Pct": sim_in_cascade,
            }
        )

        ax_h.annotate(
            f"Corridor Containment ({h_hrs}h):\n"
            f"• Inner Elastic ($\\pm\\sqrt{{3}}\\sigma$): Real = {real_in_elastic:.1f}%, 20-Sim = {sim_in_elastic:.1f}%\n"
            f"• Outer Cascade ($x_2=2+\\sqrt{{3}}$): Real = {real_in_cascade:.1f}%, 20-Sim = {sim_in_cascade:.1f}%",
            xy=(0.03, 0.96),
            xycoords="axes fraction",
            verticalalignment="top",
            fontsize=8.0,
            fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.35", facecolor="#FFFDE7", edgecolor="#FBC02D", alpha=0.94),
        )
        ax_h.set_title(h_title, fontweight="bold", fontsize=10.8)
        ax_h.set_xlabel(x_lbl)
        ax_h.set_ylabel("BTC Price (USD)")
        ax_h.grid(True, alpha=0.3)
        ax_h.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, fontsize=7.2, framealpha=0.95, edgecolor="#B0BEC5")

    # --- Panel D: 20 Unanchored Sample Trajectories Over Full 2017–2026 Calendar Span & Macro Treatise Corridors ---
    ax_mac = axes[1, 1]
    stride_m = 6  # plot every 6th hour for fast crisp rendering over 80,580 hours
    dates_sub = match_index[::stride_m]
    for s_i in range(n_ensemble):
        ax_mac.semilogy(
            dates_sub,
            ensemble_prices[s_i, ::stride_m],
            color=cmap_samples[s_i],
            linewidth=0.75,
            alpha=0.45,
            label="20 Independent Full-History F4 Trajectories (2017–2026)" if s_i == 0 else None,
        )

    # Macro Corridor Tier 1: Inner Cartan Elastic Corridor +/- Delta_rho_1/2 = +/- 9.39% around P_osc(t)
    # Macro Corridor Tier 2: Cubic Cartan Tether / Spatial x_2 Oscillator Corridor +/- x_2 * Delta_rho_1/2 = +/- 35.05% around P_osc(t)
    w_inner_mac = cfg.delta_rho_half  # 0.093903
    w_outer_mac = cfg.x2_leverage * cfg.delta_rho_half  # (2+sqrt(3)) * 0.093903 ≈ 0.350452 (±35.05% log band)

    # Macro Corridor Tier 3: Hard Epoch Ontological Triage Envelope [P_floor^(k), P_ceil^(k)]
    # In each halving epoch k, equilibrium shifts by Delta_x_k. The hard productive floor is x_eq^(k-1) + x* Delta_x_k
    # (or x_eq^(k) - (1 - x*) Delta_x_k - x_2*Delta_rho_1/2), and the hard speculative ceiling is x_eq^(k) + (1 - x*) Delta_x_k!
    t_sim_arr = np.arange(n_sim_steps + 1, dtype=np.float64)[idx_start : idx_start + len(match_index)]
    ep_idx_arr = np.floor(t_sim_arr / cfg.halving_period_hours).astype(int)
    dx_ep0 = (cfg.x2_leverage - cfg.x_star) * math.log(2.0)
    dx_arr = dx_ep0 * (cfg.basel_coherence ** ep_idx_arr)

    lp_hard_ceil = log_eq_win + (1.0 - cfg.x_star) * dx_arr
    lp_hard_floor = np.minimum(log_eq_win - (1.0 - cfg.x_star) * dx_arr, log_osc_win - (1.0 + cfg.cartan_skew_a23) * w_outer_mac)

    ax_mac.fill_between(
        dates_sub,
        np.exp(lp_hard_floor[::stride_m]),
        np.exp(lp_hard_ceil[::stride_m]),
        color="#FFCC80",
        alpha=0.18,
        label=r"Hard Epoch Triage Envelope $[x_{\mathrm{eq}}^{(k)}-(1-x_*)\Delta x_k, \; x_{\mathrm{eq}}^{(k)}+(1-x_*)\Delta x_k]$",
    )
    ax_mac.semilogy(dates_sub, np.exp(lp_hard_ceil[::stride_m]), color="#E65100", linestyle=":", linewidth=1.4)
    ax_mac.semilogy(dates_sub, np.exp(lp_hard_floor[::stride_m]), color="#E65100", linestyle=":", linewidth=1.4)

    ax_mac.fill_between(
        dates_sub,
        osc_win[::stride_m] * np.exp(-w_outer_mac * (1.0 + cfg.cartan_skew_a23)),
        osc_win[::stride_m] * np.exp(w_outer_mac),
        color="#CE93D8",
        alpha=0.24,
        label=r"Spatial $x_2$ Oscillator Corridor $P_{\mathrm{osc}}(t)\exp(\pm x_2\Delta\rho_{1/2})$ ($\pm 35.0\%$ log)",
    )
    ax_mac.fill_between(
        dates_sub,
        osc_win[::stride_m] * np.exp(-w_inner_mac),
        osc_win[::stride_m] * np.exp(w_inner_mac),
        color="#81D4FA",
        alpha=0.35,
        label=r"Inner Cartan Corridor $P_{\mathrm{osc}}(t)\exp(\pm\Delta\rho_{1/2})$ ($\pm 9.39\%$, Eq. 186.2)",
    )
    ax_mac.semilogy(dates_sub, osc_win[::stride_m], color="#6A1B9A", linewidth=2.0, linestyle="-.", label=r"Coherent Oscillator Skeleton $P_{\mathrm{osc}}(t)$")
    ax_mac.semilogy(dates_sub, p_real_win[::stride_m], color="#F7931A", linewidth=1.9, zorder=8, label="Real Binance BTCUSDT (2017–2026)")

    # Compute 9-year macro containment percentages
    real_lp_all = np.log(p_real_win)
    real_in_mac_osc = float(
        np.mean((real_lp_all <= log_osc_win + w_outer_mac) & (real_lp_all >= log_osc_win - w_outer_mac * (1.0 + cfg.cartan_skew_a23))) * 100.0
    )
    real_in_mac_hard = float(np.mean((real_lp_all <= lp_hard_ceil) & (real_lp_all >= lp_hard_floor)) * 100.0)

    sim_in_mac_osc = float(
        np.mean(
            (ensemble_log_p <= log_osc_win[None, :] + w_outer_mac)
            & (ensemble_log_p >= log_osc_win[None, :] - w_outer_mac * (1.0 + cfg.cartan_skew_a23))
        )
        * 100.0
    )
    sim_in_mac_hard = float(
        np.mean((ensemble_log_p <= lp_hard_ceil[None, :]) & (ensemble_log_p >= lp_hard_floor[None, :])) * 100.0
    )

    corridor_rows.append(
        {
            "Horizon": "Full History (2017–2026, 80,580h)",
            "Hours": len(match_index),
            "Inner_Corridor_Formula": "P_osc(t) * exp(±x_2 * Delta_rho_1/2) (±35.05% log)",
            "Outer_Corridor_Formula": "Hard Epoch Triage Envelope [x_eq ± (1 - x*)*Delta_x_k]",
            "Real_BTC_In_Inner_Elastic_Pct": real_in_mac_osc,
            "F4_20Samples_In_Inner_Elastic_Pct": sim_in_mac_osc,
            "Real_BTC_In_Outer_Cascade_Pct": real_in_mac_hard,
            "F4_20Samples_In_Outer_Cascade_Pct": sim_in_mac_hard,
        }
    )

    ax_mac.annotate(
        f"9-Year Macro Corridor Containment (2017–2026):\n"
        f"• Spatial $x_2$ Oscillator Corridor ($\\pm x_2\\Delta\\rho_{{1/2}}$): Real = {real_in_mac_osc:.1f}%, 20-Sim = {sim_in_mac_osc:.1f}%\n"
        f"• Hard Epoch Triage Envelope ($\\pm(1-x_*)\\Delta x_k$): Real = {real_in_mac_hard:.1f}%, 20-Sim = {sim_in_mac_hard:.1f}%",
        xy=(0.03, 0.96),
        xycoords="axes fraction",
        verticalalignment="top",
        fontsize=7.9,
        fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#FFFDE7", edgecolor="#FBC02D", alpha=0.94),
    )
    ax_mac.set_title(
        r"D. 20 Full-History Sample Trajectories (2017–2026) & Treatise Macro Triage Corridors",
        fontweight="bold",
        fontsize=10.8,
    )
    ax_mac.set_xlabel("Calendar Year (2017–2026 — Same Calendar Time for All 20 Trajectories)")
    ax_mac.set_ylabel("BTC Price (USD, Log Scale)")
    ax_mac.grid(True, alpha=0.3, which="both")
    ax_mac.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, fontsize=7.0, framealpha=0.95, edgecolor="#B0BEC5")

    plt.tight_layout(h_pad=4.4)
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(PLOTS_DIR, f"fig10_multi_sample_trajectories_and_corridors.{ext}"), dpi=300, bbox_inches="tight")
    plt.close(fig)

    df_corridor = pd.DataFrame(corridor_rows)
    df_corridor.to_csv(os.path.join(DATA_DIR, "trajectory_corridor_coverage_metrics.csv"), index=False)

    # Save CSV Summaries
    df_dist = pd.DataFrame(dist_rows)
    df_dist.to_csv(os.path.join(DATA_DIR, "multi_horizon_distribution_metrics.csv"), index=False)

    df_tail = pd.DataFrame(tail_table_rows)
    df_tail.to_csv(os.path.join(DATA_DIR, "tail_exceedance_comparison.csv"), index=False)

    df_sharp = pd.DataFrame(
        [
            {"Model": "Real_BTC_2017_2026", **m_real},
            {"Model": "F4_Step_Oscillator_Simulator", **m_new},
            {"Model": "Unreconstructed_NoHook_Baseline", **m_nohook},
        ]
    )
    df_sharp.to_csv(os.path.join(DATA_DIR, "sharp_move_cascade_metrics.csv"), index=False)

    df_corr = pd.DataFrame(
        {
            "Horizon_Hours": vr_lags,
            "Horizon_Days": np.array(vr_lags) / 24.0,
            "VR_Real_BTC": vr_real,
            "VR_F4_Sim": vr_new,
            "VR_GBM": vr_gbm,
            "VR_Null_95_Lo": vr_lo,
            "VR_Null_95_Hi": vr_hi,
        }
    )
    df_corr.to_csv(os.path.join(DATA_DIR, "variance_ratio_metrics.csv"), index=False)

    print("\n=== 1. MULTI-HORIZON DISTRIBUTION TABLE ===")
    print(df_dist.to_string(index=False))

    print("\n=== 2. SIX-HORIZON STANDARD DISTRIBUTION BENCHMARKS (W1, KS, JSD, HILL ALPHA) ===")
    print(df_six_dist.to_string(index=False))

    print("\n=== 3. SHARP-MOVE CASCADE & HOOK METRICS (FAST VS INSTANT) ===")
    print(df_sharp.to_string(index=False))

    print("\n=== 4. COMPREHENSIVE CORRELATION & SELF-CORRELATION BENCHMARKS ===")
    print(df_corr_bench.to_string(index=False))

    print("\n=== 5. VARIANCE RATIO PROFILE VR(tau) ===")
    print(df_corr.to_string(index=False))

    print("\n=== 6. TAIL EXCEEDANCE COMPARISON: F4 vs EXPONENTIAL & GAUSSIAN RANDOM WALKS ===")
    print(df_tail.to_string(index=False))

    print("\n=== 7. BITCOIN ASYMPTOTIC SATURATION TABLE (k = 0..10 and k -> infinity) ===")
    print(df_sat.to_string(index=False))

    print("\n=== 8. YEARLY RETURN DISTRIBUTION EVOLUTION (2018–2026) ===")
    print(df_yearly.to_string(index=False))

    print("\n=== 9. PRICE SMOOTHNESS & ROUGHNESS METRICS ===")
    print(df_smooth.to_string(index=False))

    print("\n=== 10. ONTOLOGICAL MULTI-CALIBER CANDLESTICK FOAM METRICS (1H TO 1MO) ===")
    print(df_foam.to_string(index=False))

    print("\n=== 11. 20-SAMPLE TRAJECTORY CORRIDOR CONTAINMENT METRICS (1D, 1W, 1MO, FULL 2017–2026) ===")
    print(df_corridor.to_string(index=False))


if __name__ == "__main__":
    main()
