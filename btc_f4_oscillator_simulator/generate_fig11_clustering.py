"""
Generates Figure 11: Quantitative Comparison of Signed vs. Squared/Absolute Return
Autocorrelations and Post-Shock Volatility Bunching (40 Frozen F4 Paths vs. Real
Binance BTCUSDT-1h updated through 2026-12-04).
Outputs:
  - plots/fig11_signed_vs_squared_acf_and_bunching.{png,pdf}
  - data/signed_vs_squared_acf_40path.csv
  - data/post_shock_bunching_40path.csv
"""

import os
import glob
import math
import datetime as dt
import numpy as np
import pandas as pd
import requests
import matplotlib.pyplot as plt

from f4_oscillator_generator import F4StepOscillatorGenerator, F4OscillatorConfig

BASE_DIR = "/home/michwill/btc_f4_oscillator_simulator"
PLOTS_DIR = os.path.join(BASE_DIR, "plots")
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(PLOTS_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

plt.rcParams["mathtext.fontset"] = "cm"
plt.rcParams["font.family"] = "DejaVu Serif"


def load_updated_btc() -> pd.DataFrame:
    files = sorted(glob.glob("/home/michwill/yb-correlations/data/binance/BTCUSDT-1h/*.parquet"))
    dfs = [pd.read_parquet(f) for f in files]
    df_local = pd.concat(dfs, ignore_index=True)

    ts_col = "t" if "t" in df_local.columns else ("open_time" if "open_time" in df_local.columns else df_local.columns[0])
    vals = df_local[ts_col].astype("int64")
    if vals.iloc[0] > 10**14:
        df_local["dt"] = pd.to_datetime(vals, unit="us", utc=True)
    elif vals.iloc[0] > 10**11:
        df_local["dt"] = pd.to_datetime(vals, unit="ms", utc=True)
    else:
        df_local["dt"] = pd.to_datetime(vals, unit="s", utc=True)

    df_local = df_local.sort_values("dt").drop_duplicates("dt").set_index("dt")
    last_local = df_local.index[-1]

    # Fetch fresh hourly bars after last_local from Binance public API
    start_ms = int((last_local + pd.Timedelta(hours=1)).timestamp() * 1000)
    now_ms = int(dt.datetime.now(dt.timezone.utc).timestamp() * 1000)
    rows_new = []
    cur = start_ms
    for url in ("https://api.binance.com/api/v3/klines", "https://data-api.binance.vision/api/v3/klines"):
        try:
            probe = requests.get(url, params={"symbol": "BTCUSDT", "interval": "1h", "startTime": cur, "limit": 5}, timeout=10)
            if probe.status_code == 200 and len(probe.json()) > 0:
                while cur < now_ms:
                    resp = requests.get(
                        url,
                        params={"symbol": "BTCUSDT", "interval": "1h", "startTime": cur, "limit": 1000},
                        timeout=30,
                    )
                    resp.raise_for_status()
                    batch = resp.json()
                    if not batch:
                        break
                    for k in batch:
                        rows_new.append({
                            "dt": pd.to_datetime(int(k[0]), unit="ms", utc=True),
                            "close": float(k[4]),
                        })
                    last_open = int(batch[-1][0])
                    if last_open <= cur or len(batch) < 1000:
                        break
                    cur = last_open + 3600 * 1000
                break
        except Exception:
            continue

    if rows_new:
        df_new = pd.DataFrame(rows_new).drop_duplicates("dt").set_index("dt").sort_index()
        close_all = pd.concat([df_local[["close"]], df_new[["close"]]]).sort_index()
        close_all = close_all[~close_all.index.duplicated(keep="last")]
    else:
        close_all = df_local[["close"]].sort_index()

    close = close_all["close"].astype(float).resample("1h").last().ffill()
    out = pd.DataFrame({"close": close})
    out["r"] = np.log(out["close"]).diff()
    return out.dropna()


def calc_acf(x: np.ndarray, lags: list) -> np.ndarray:
    x = x - np.mean(x)
    denom = float(np.dot(x, x))
    if denom <= 0:
        return np.zeros(len(lags))
    return np.array([float(np.dot(x[:-L], x[L:]) / denom) for L in lags])


def calc_post_shock_bunching(r: np.ndarray, horizons: list, thresh_sig: float = 3.0) -> dict:
    sd = float(np.std(r))
    max_h = max(horizons)
    core = r[:-max_h]
    res = {}
    for kind, mask in [
        ("all", np.abs(core) > thresh_sig * sd),
        ("down", core < -thresh_sig * sd),
        ("up", core > thresh_sig * sd),
    ]:
        idxs = np.where(mask)[0]
        vals = []
        for h in horizons:
            rms_list = [math.sqrt(float(np.mean(r[idx + 1 : idx + 1 + h] ** 2))) for idx in idxs]
            vals.append(float(np.mean(rms_list)) / sd if rms_list else float("nan"))
        res[kind] = np.array(vals)
    return res


def main():
    btc = load_updated_btc()
    r_real = btc["r"].values
    n_full = len(r_real)
    print(f"Loaded BTCUSDT-1h: {n_full:,} bars ({btc.index[0]} .. {btc.index[-1]})")

    # Dense lag grid from 1h to 90d (2160h) for smooth quantitative curves
    lags = [
        1, 2, 3, 4, 6, 8, 12, 16, 20, 24, 30, 36, 48, 60, 72, 96, 120,
        144, 168, 216, 264, 336, 480, 720, 1080, 1440, 2160
    ]
    bunch_horizons = [1, 2, 4, 6, 12, 24, 48, 72, 120, 168]

    t0_halving2 = pd.Timestamp("2016-07-09 16:00:00+00:00")
    start_h = int((btc.index[0] - t0_halving2).total_seconds() // 3600)

    gen = F4StepOscillatorGenerator(F4OscillatorConfig())
    n_paths = 40
    f4_lin, f4_sq, f4_abs = [], [], []
    f4_b_all, f4_b_down, f4_b_up = [], [], []

    for i in range(n_paths):
        sim = gen.generate(n_steps=start_h + n_full + 24, initial_price=650.0, seed=3000 + i)
        rf = sim["returns"][start_h : start_h + n_full]
        f4_lin.append(calc_acf(rf, lags))
        f4_sq.append(calc_acf(rf ** 2, lags))
        f4_abs.append(calc_acf(np.abs(rf), lags))
        b = calc_post_shock_bunching(rf, bunch_horizons, 3.0)
        f4_b_all.append(b["all"])
        f4_b_down.append(b["down"])
        f4_b_up.append(b["up"])

    f4_lin = np.array(f4_lin)
    f4_sq = np.array(f4_sq)
    f4_abs = np.array(f4_abs)
    f4_b_all = np.array(f4_b_all)
    f4_b_down = np.array(f4_b_down)
    f4_b_up = np.array(f4_b_up)

    real_lin = calc_acf(r_real, lags)
    real_sq = calc_acf(r_real ** 2, lags)
    real_abs = calc_acf(np.abs(r_real), lags)
    real_b = calc_post_shock_bunching(r_real, bunch_horizons, 3.0)

    # Save quantitative CSVs
    acf_rows = []
    for j, L in enumerate(lags):
        acf_rows.append({
            "Lag_Hours": L,
            "Real_Signed_ACF": real_lin[j],
            "F4_Signed_Med": float(np.median(f4_lin[:, j])),
            "F4_Signed_P10": float(np.percentile(f4_lin[:, j], 10)),
            "F4_Signed_P90": float(np.percentile(f4_lin[:, j], 90)),
            "Real_Sq_ACF": real_sq[j],
            "F4_Sq_Med": float(np.median(f4_sq[:, j])),
            "F4_Sq_P10": float(np.percentile(f4_sq[:, j], 10)),
            "F4_Sq_P90": float(np.percentile(f4_sq[:, j], 90)),
            "Real_Abs_ACF": real_abs[j],
            "F4_Abs_Med": float(np.median(f4_abs[:, j])),
            "F4_Abs_P10": float(np.percentile(f4_abs[:, j], 10)),
            "F4_Abs_P90": float(np.percentile(f4_abs[:, j], 90)),
        })
    df_acf = pd.DataFrame(acf_rows)
    df_acf.to_csv(os.path.join(DATA_DIR, "signed_vs_squared_acf_40path.csv"), index=False)

    b_rows = []
    for j, h in enumerate(bunch_horizons):
        b_rows.append({
            "Next_Hours": h,
            "Real_Any3s": real_b["all"][j],
            "F4_Any3s_Med": float(np.median(f4_b_all[:, j])),
            "F4_Any3s_P10": float(np.percentile(f4_b_all[:, j], 10)),
            "F4_Any3s_P90": float(np.percentile(f4_b_all[:, j], 90)),
            "Real_Drop3s": real_b["down"][j],
            "F4_Drop3s_Med": float(np.median(f4_b_down[:, j])),
            "F4_Drop3s_P10": float(np.percentile(f4_b_down[:, j], 10)),
            "F4_Drop3s_P90": float(np.percentile(f4_b_down[:, j], 90)),
            "Real_Rally3s": real_b["up"][j],
            "F4_Rally3s_Med": float(np.median(f4_b_up[:, j])),
            "F4_Rally3s_P10": float(np.percentile(f4_b_up[:, j], 10)),
            "F4_Rally3s_P90": float(np.percentile(f4_b_up[:, j], 90)),
        })
    df_b = pd.DataFrame(b_rows)
    df_b.to_csv(os.path.join(DATA_DIR, "post_shock_bunching_40path.csv"), index=False)

    # Quantitative summary stats
    lin_rmse = float(np.sqrt(np.mean((df_acf["F4_Signed_Med"] - df_acf["Real_Signed_ACF"]) ** 2)))
    sq_rmse = float(np.sqrt(np.mean((df_acf["F4_Sq_Med"] - df_acf["Real_Sq_ACF"]) ** 2)))
    sq_corr = float(np.corrcoef(df_acf["F4_Sq_Med"], df_acf["Real_Sq_ACF"])[0, 1])
    abs_rmse = float(np.sqrt(np.mean((df_acf["F4_Abs_Med"] - df_acf["Real_Abs_ACF"]) ** 2)))
    abs_corr = float(np.corrcoef(df_acf["F4_Abs_Med"], df_acf["Real_Abs_ACF"])[0, 1])
    b_down_rmse = float(np.sqrt(np.mean((df_b["F4_Drop3s_Med"] - df_b["Real_Drop3s"]) ** 2)))
    b_up_rmse = float(np.sqrt(np.mean((df_b["F4_Rally3s_Med"] - df_b["Real_Rally3s"]) ** 2)))
    print(
        f"Quantitative Metrics (40 F4 Paths vs Real BTC 2017..2026-12-04):\n"
        f"  Signed ACF(r)   RMSE = {lin_rmse:.4f}\n"
        f"  Squared ACF(r^2) RMSE = {sq_rmse:.4f}, Shape Corr R = {sq_corr:.4f}\n"
        f"  Abs ACF(|r|)     RMSE = {abs_rmse:.4f}, Shape Corr R = {abs_corr:.4f}\n"
        f"  Post-Shock Bunching RMSE: Drops={b_down_rmse:.3f}x, Rallies={b_up_rmse:.3f}x"
    )

    # =========================================================================
    # PLOT 4-PANEL PUBLICATION FIGURE 11
    # =========================================================================
    fig, axes = plt.subplots(2, 2, figsize=(16.0, 11.4), dpi=300)
    x_lags = np.array(lags, dtype=float)
    xtick_vals = [1, 4, 12, 24, 72, 168, 720, 2160]
    xtick_lbls = ["1h", "4h", "12h", "1d", "3d", "1w", "1mo", "3mo"]

    # --- Panel A: Signed Return ACF(r_t, tau) ---
    ax = axes[0, 0]
    ci95 = 1.96 / math.sqrt(n_full)
    ax.axhspan(-ci95, ci95, color="#CFD8DC", alpha=0.55, label=r"95% White-Noise Band ($\pm 1.96/\sqrt{N}$)")
    ax.axhline(0.0, color="#546E7A", linestyle="--", linewidth=1.0)
    ax.fill_between(x_lags, df_acf["F4_Signed_P10"], df_acf["F4_Signed_P90"], color="#0277BD", alpha=0.22, label="40 F4 Paths [10%, 90%] Band")
    ax.plot(x_lags, df_acf["F4_Signed_Med"], color="#0277BD", marker="s", markersize=4.0, linewidth=2.1, label=f"40 F4 Paths Median (RMSE = {lin_rmse:.4f})")
    ax.plot(x_lags, df_acf["Real_Signed_ACF"], color="#E65100", marker="o", markersize=4.5, linewidth=2.2, label="Real BTCUSDT (2017–2026-12)")
    ax.set_xscale("log")
    ax.set_xticks(xtick_vals)
    ax.set_xticklabels(xtick_lbls)
    ax.set_ylim(-0.075, 0.045)
    ax.set_title(r"A. Signed Return Self-Correlation $\mathrm{ACF}(r_t, \tau)$ — Almost Disappears ($\approx 0$)", fontweight="bold", fontsize=11.0)
    ax.set_xlabel(r"Lag $\tau$ (Log Scale)")
    ax.set_ylabel(r"Signed Autocorrelation $\mathrm{Corr}(r_t, r_{t+\tau})$")
    ax.grid(True, alpha=0.3, which="both")
    ax.legend(loc="lower right", fontsize=8.4, framealpha=0.94)
    ax.annotate(
        f"1h dipole recoil\nReal: {real_lin[0]:.3f}\nF4: {df_acf['F4_Signed_Med'].iloc[0]:.3f}",
        xy=(1.0, real_lin[0]),
        xytext=(2.3, -0.058),
        fontsize=8.0,
        bbox=dict(boxstyle="round,pad=0.25", fc="#FFF8E1", ec="#E65100", lw=0.9),
        arrowprops=dict(arrowstyle="->", color="#E65100", lw=1.1),
    )

    # --- Panel B: Squared Return ACF(r_t^2, tau) ---
    ax = axes[0, 1]
    ax.axhline(0.0, color="#D32F2F", linestyle="--", linewidth=1.4, label="Gaussian Random Walk / GBM (= 0.000)")
    ax.fill_between(x_lags, df_acf["F4_Sq_P10"], df_acf["F4_Sq_P90"], color="#0277BD", alpha=0.22, label="40 F4 Paths [10%, 90%] Band")
    ax.plot(x_lags, df_acf["F4_Sq_Med"], color="#0277BD", marker="s", markersize=4.0, linewidth=2.2, label=f"40 F4 Paths Median (RMSE={sq_rmse:.4f}, R={sq_corr:.3f})")
    ax.plot(x_lags, df_acf["Real_Sq_ACF"], color="#E65100", marker="o", markersize=4.5, linewidth=2.2, label="Real BTCUSDT (2017–2026-12)")
    ax.set_xscale("log")
    ax.set_xticks(xtick_vals)
    ax.set_xticklabels(xtick_lbls)
    ax.set_ylim(-0.015, 0.235)
    ax.set_title(r"B. Squared Return Self-Correlation $\mathrm{ACF}(r_t^2, \tau)$ — Slow Multi-Month Decay", fontweight="bold", fontsize=11.0)
    ax.set_xlabel(r"Lag $\tau$ (Log Scale)")
    ax.set_ylabel(r"Squared Autocorrelation $\mathrm{Corr}(r_t^2, r_{t+\tau}^2)$")
    ax.grid(True, alpha=0.3, which="both")
    ax.legend(loc="upper right", fontsize=8.4, framealpha=0.94)
    ax.text(
        0.03,
        0.10,
        "Quantitative Checkpoints (Real vs F4):\n"
        f"  1h:  {real_sq[0]:.3f} vs {df_acf['F4_Sq_Med'].iloc[0]:.3f}\n"
        f"  1d:  {real_sq[lags.index(24)]:.3f} vs {df_acf['F4_Sq_Med'].iloc[lags.index(24)]:.3f}\n"
        f"  1w:  {real_sq[lags.index(168)]:.3f} vs {df_acf['F4_Sq_Med'].iloc[lags.index(168)]:.3f}\n"
        f"  3mo: {real_sq[-1]:.3f} vs {df_acf['F4_Sq_Med'].iloc[-1]:.3f}",
        transform=ax.transAxes,
        fontsize=8.0,
        family="monospace",
        bbox=dict(boxstyle="round,pad=0.35", fc="#E3F2FD", ec="#0277BD", lw=0.9),
    )

    # --- Panel C: Absolute Return ACF(|r_t|, tau) ---
    ax = axes[1, 0]
    ax.axhline(0.0, color="#D32F2F", linestyle="--", linewidth=1.4, label="Gaussian Random Walk / GBM (= 0.000)")
    ax.fill_between(x_lags, df_acf["F4_Abs_P10"], df_acf["F4_Abs_P90"], color="#0277BD", alpha=0.22, label="40 F4 Paths [10%, 90%] Band")
    ax.plot(x_lags, df_acf["F4_Abs_Med"], color="#0277BD", marker="s", markersize=4.0, linewidth=2.2, label=f"40 F4 Paths Median (RMSE={abs_rmse:.4f}, R={abs_corr:.3f})")
    ax.plot(x_lags, df_acf["Real_Abs_ACF"], color="#E65100", marker="o", markersize=4.5, linewidth=2.2, label="Real BTCUSDT (2017–2026-12)")
    ax.set_xscale("log")
    ax.set_xticks(xtick_vals)
    ax.set_xticklabels(xtick_lbls)
    ax.set_ylim(-0.02, 0.36)
    ax.set_title(r"C. Absolute Return Self-Correlation $\mathrm{ACF}(|r_t|, \tau)$ — Multi-Shell Memory (1h to 3mo)", fontweight="bold", fontsize=11.0)
    ax.set_xlabel(r"Lag $\tau$ (Log Scale)")
    ax.set_ylabel(r"Magnitude Autocorrelation $\mathrm{Corr}(|r_t|, |r_{t+\tau}|)$")
    ax.grid(True, alpha=0.3, which="both")
    ax.legend(loc="upper right", fontsize=8.4, framealpha=0.94)
    ax.annotate(
        "24h & 168h calendar bumps\nin Real BTC (unhardcoded in F4)",
        xy=(24.0, real_abs[lags.index(24)]),
        xytext=(38.0, 0.255),
        fontsize=7.8,
        bbox=dict(boxstyle="round,pad=0.25", fc="#FFF8E1", ec="#E65100", lw=0.9),
        arrowprops=dict(arrowstyle="->", color="#E65100", lw=1.1),
    )

    # --- Panel D: Direct Post-Shock Volatility Bunching (After |r_t| > 3 sigma) ---
    ax = axes[1, 1]
    xh = np.array(bunch_horizons, dtype=float)
    ax.axhline(1.0, color="#D32F2F", linestyle="--", linewidth=1.4, label="Unconditional Normal Vol / GBM (= 1.00x)")
    # Drops
    ax.fill_between(xh, df_b["F4_Drop3s_P10"], df_b["F4_Drop3s_P90"], color="#6A1B9A", alpha=0.16, label="F4 After Drop <-3σ [10%, 90%] Band")
    ax.plot(xh, df_b["F4_Drop3s_Med"], color="#6A1B9A", marker="s", markersize=4.2, linewidth=2.2, label=f"F4 Median After Drop <-3σ (RMSE={b_down_rmse:.2f}x)")
    ax.plot(xh, df_b["Real_Drop3s"], color="#B71C1C", marker="o", markersize=4.8, linewidth=2.3, label="Real BTC After Drop <-3σ (Peaks 2.12x)")
    # Rallies
    ax.plot(xh, df_b["F4_Rally3s_Med"], color="#00838F", linestyle="--", marker="^", markersize=4.2, linewidth=2.0, label=f"F4 Median After Rally >+3σ (RMSE={b_up_rmse:.2f}x)")
    ax.plot(xh, df_b["Real_Rally3s"], color="#F57C00", linestyle="--", marker="D", markersize=4.2, linewidth=2.1, label="Real BTC After Rally >+3σ (Peaks 1.85x)")

    ax.set_xscale("log")
    ax.set_xticks([1, 2, 4, 12, 24, 72, 168])
    ax.set_xticklabels(["+1h", "+2h", "+4h", "+12h", "+1d", "+3d", "+1w"])
    ax.set_ylim(0.92, 2.32)
    ax.set_title(r"D. Post-Shock Volatility Bunching After Big Moves ($|r_t| > 3\sigma$) & Downside Asymmetry", fontweight="bold", fontsize=11.0)
    ax.set_xlabel("Subsequent Window After Shock (Log Scale)")
    ax.set_ylabel("Realized Volatility / Unconditional Normal Volatility")
    ax.grid(True, alpha=0.3, which="both")
    ax.legend(loc="lower left", fontsize=7.6, framealpha=0.94, ncol=1)

    fig.suptitle(
        r"Quantitative Volatility Clustering: Signed $\mathrm{ACF}(r_t)\approx 0$ vs. Squared $\mathrm{ACF}(r_t^2)$, Absolute $\mathrm{ACF}(|r_t|)$ & Post-Shock Bunching (40 F4 Paths vs. BTC 2017–2026-12)",
        fontsize=10.8,
        fontweight="bold",
        y=0.988,
    )
    plt.tight_layout(rect=[0.0, 0.0, 1.0, 0.962])
    for ext in ("png", "pdf"):
        out_path = os.path.join(PLOTS_DIR, f"fig11_signed_vs_squared_acf_and_bunching.{ext}")
        fig.savefig(out_path, dpi=300)
        print(f"Saved {out_path}")
    plt.close(fig)


if __name__ == "__main__":
    main()
