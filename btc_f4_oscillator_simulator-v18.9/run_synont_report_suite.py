"""
Complete Strict-SYNONT Discrete Corridor Analysis, CSV & Figure Suite
=====================================================================
Regenerates ALL benchmark CSVs (`data/synont_*.csv`) and publication figures
(`plots/synont_fig1..fig8.{png,pdf}`) on the `synont-discrete-corridor` branch
purely from `synont_corridor_generator.py` (zero ODEs, zero S2F dollar staircase,
zero GARCH/Inverse-Gamma, zero bolted-on cascade/squeeze switches) against the
complete real Binance BTCUSDT hourly tape (2017-08-17 -> 2026-12-22).
"""
from __future__ import annotations

import csv
import time
from datetime import datetime, timedelta, timezone
from multiprocessing import Pool
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from scipy.stats import kurtosis, skew

plt.rcParams["text.parse_math"] = False

from synont_corridor_generator import (
    SynontCorridorGenerator,
    HALVING2_UTC,
    HALVING3_UTC,
    HALVING4_UTC,
)
from future_btc_shadow import load_real_btc_up_to_now

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
PLOTS_DIR = ROOT / "plots"
DATA_DIR.mkdir(exist_ok=True)
PLOTS_DIR.mkdir(exist_ok=True)


def fmt_usd(x, _pos=None):
    if x >= 1e6:
        return f"${x/1e6:.1f}M"
    if x >= 1e3:
        return f"${x/1e3:.0f}k"
    return f"${x:.0f}"


def _count_events(arr: np.ndarray, thr: float, sep_h: int = 336) -> int:
    idxs = np.where(arr >= thr)[0]
    cnt, last = 0, -10**9
    for ix in idxs:
        if ix - last >= sep_h:
            cnt += 1
            last = int(ix)
    return cnt


def _compute_path_diagnostics(p_full: np.ndarray, i0: int, i1: int, t_real_start: int) -> dict:
    """Comprehensive multi-horizon, ACF, VR, yearly, smoothness, and epoch metrics for one path."""
    p = p_full[i0 : i1 + 1]
    lp = np.log(np.maximum(p, 1e-12))
    r1 = np.diff(lp)
    v1 = float(np.var(r1))
    yrs = len(r1) / 8766.0

    # 1. Six-horizon return stats: 1h, 4h, 24h, 72h, 168h, 720h
    horizons = [1, 4, 24, 72, 168, 720]
    h_stats = {}
    for h in horizons:
        rh = lp[h::h] - lp[:-h:h] if h > 1 else r1
        sd = float(np.std(rh))
        z = (rh - np.mean(rh)) / max(sd, 1e-12)
        h_stats[h] = dict(
            sd_pct=sd * 100.0,
            ann_vol=sd * np.sqrt(8766.0 / h) * 100.0,
            kurt=float(kurtosis(rh)),
            skew=float(skew(rh)),
            p3=float(np.mean(np.abs(z) >= 3.0) * 100.0),
            p5=float(np.mean(np.abs(z) >= 5.0) * 100.0),
            q99=float(np.percentile(np.abs(rh), 99) * 100.0),
            q999=float(np.percentile(np.abs(rh), 99.9) * 100.0),
        )

    # 2. Variance ratios VR(6, 24, 72, 168, 720)
    vr = {}
    for k in (6, 24, 72, 168, 720):
        rk = lp[k:] - lp[:-k]
        vr[k] = float(np.var(rk) / (k * v1))

    # 3. Signed, Abs, Squared ACF at lags [1, 4, 12, 24, 72, 168, 720, 2160]
    lags = [1, 4, 12, 24, 72, 168, 720, 2160]
    r_c = r1 - np.mean(r1)
    a_c = np.abs(r1) - np.mean(np.abs(r1))
    s_c = (r1 ** 2) - np.mean(r1 ** 2)
    den_r = float(np.dot(r_c, r_c))
    den_a = float(np.dot(a_c, a_c))
    den_s = float(np.dot(s_c, s_c))
    acf_signed = {L: float(np.dot(r_c[:-L], r_c[L:]) / den_r) for L in lags}
    acf_abs = {L: float(np.dot(a_c[:-L], a_c[L:]) / den_a) for L in lags}
    acf_sq = {L: float(np.dot(s_c[:-L], s_c[L:]) / den_s) for L in lags}

    # 4. Post-shock bunching (+1h, +4h, +12h, +24h, +72h, +168h after <-3s drop & >+3s rally)
    sd1 = float(np.std(r1))
    drop_idx = np.where(r1 <= -3.0 * sd1)[0]
    rally_idx = np.where(r1 >= 3.0 * sd1)[0]
    base_abs = float(np.mean(np.abs(r1)))
    bunch_drop, bunch_rally = {}, {}
    for w in (1, 4, 12, 24, 72, 168):
        vals_d = [np.mean(np.abs(r1[ix + 1 : ix + 1 + w])) for ix in drop_idx if ix + 1 + w <= len(r1)]
        vals_r = [np.mean(np.abs(r1[ix + 1 : ix + 1 + w])) for ix in rally_idx if ix + 1 + w <= len(r1)]
        bunch_drop[w] = float(np.mean(vals_d) / base_abs) if vals_d else 1.0
        bunch_rally[w] = float(np.mean(vals_r) / base_abs) if vals_r else 1.0

    # 5. Fast moves, calm-month squeezes, and smoothness (Kaufman ER & burst C_max)
    r6 = lp[6:] - lp[:-6]
    r72 = lp[72:] - lp[:-72]
    up6_5 = _count_events(np.exp(r6) - 1.0, 0.05, 336) / yrs
    dn6_5 = _count_events(1.0 - np.exp(r6), 0.05, 336) / yrs
    up72_20 = _count_events(np.exp(r72) - 1.0, 0.20, 336) / yrs
    dn72_20 = _count_events(1.0 - np.exp(r72), 0.20, 336) / yrs
    dn72_30 = _count_events(1.0 - np.exp(r72), 0.30, 336) / yrs

    # Calm-month 72h >= +20% (prior 30d range <= 15%)
    up72_idx = np.where(np.exp(r72) - 1.0 >= 0.20)[0]
    calm_up = 0
    last_cu = -10**9
    for ix in up72_idx:
        if ix >= 720 and ix - last_cu >= 336:
            pre = p[ix - 720 : ix + 1]
            if pre.max() / pre.min() - 1.0 <= 0.15:
                calm_up += 1
                last_cu = int(ix)
    up72_calm = calm_up / yrs

    # Smoothness: Kaufman ER(tau) for tau in (6, 24, 72, 168) and burst C_max(24h) on top 2% moves
    er = {}
    abs_r1 = np.abs(r1)
    cs_abs = np.concatenate([[0.0], np.cumsum(abs_r1)])
    for tau in (6, 24, 72, 168):
        net = np.abs(lp[tau:] - lp[:-tau])
        path_len = cs_abs[tau:] - cs_abs[:-tau]
        er[tau] = float(np.mean(net / np.maximum(path_len, 1e-12)))
    # Burst concentration C_max(24h): max single-hour move / total 24h move among top 2% 24h moves
    r24_abs = np.abs(lp[24:] - lp[:-24])
    thr24 = float(np.percentile(r24_abs, 98))
    big24 = np.where(r24_abs >= thr24)[0][::12]
    cmax24 = float(np.mean([np.max(abs_r1[ix : ix + 24]) / max(r24_abs[ix], 1e-12) for ix in big24])) if len(big24) else 0.0

    # 6. Calendar-year 2018-2026 volatility, kurtosis, and deepest 30d drawdown
    yearly = {}
    for yr in range(2018, 2027):
        ts0 = int(datetime(yr, 1, 1, tzinfo=timezone.utc).timestamp())
        ts1 = int(datetime(yr + 1, 1, 1, tzinfo=timezone.utc).timestamp())
        a = max(0, int((ts0 - t_real_start) // 3600))
        b = min(len(p), int((ts1 - t_real_start) // 3600))
        if b - a < 1000:
            continue
        seg = p[a:b]
        rs = np.diff(np.log(seg))
        hi30 = np.array([seg[max(0, j - 720) : j + 1].max() for j in range(0, len(seg), 6)])
        dd30 = float(np.max(1.0 - seg[::6] / hi30) * 100.0)
        yearly[yr] = dict(
            vol=float(np.std(rs) * np.sqrt(8766.0) * 100.0),
            kurt=float(kurtosis(rs)),
            dd30=dd30,
        )

    # 7. Macro epoch timing & depth (H2=0, H3=33651, H4=68191)
    H3, H4 = 33651, 68191
    ep_bounds = [(0, H3), (H3, H4), (H4, i1)]
    epochs = {}
    for ep, (ea, eb) in enumerate(ep_bounds):
        sl = p_full[ea : eb + 1]
        ipk = int(np.argmax(sl))
        itr = int(ipk + np.argmin(sl[ipk:]))
        epochs[ep] = dict(
            pk_days=ipk / 24.0,
            pk_mult=float(sl[ipk] / sl[0]),
            bear_days=(itr - ipk) / 24.0,
            bear_dd=float((1.0 - sl[itr] / sl[ipk]) * 100.0),
            tr_days=itr / 24.0,
            end_px=float(sl[-1]),
        )

    return dict(
        h_stats=h_stats,
        vr=vr,
        acf_signed=acf_signed,
        acf_abs=acf_abs,
        acf_sq=acf_sq,
        bunch_drop=bunch_drop,
        bunch_rally=bunch_rally,
        fast=dict(up6_5=up6_5, dn6_5=dn6_5, up72_20=up72_20, dn72_20=dn72_20, dn72_30=dn72_30, up72_calm=up72_calm),
        er=er,
        cmax24=cmax24,
        yearly=yearly,
        epochs=epochs,
    )


_N_FULL = 0
_I0 = 0
_I1 = 0
_T_START = 0


def _init_w(n_full, i0, i1, t_start):
    global _N_FULL, _I0, _I1, _T_START
    _N_FULL, _I0, _I1, _T_START = n_full, i0, i1, t_start


def _run_one_full(seed):
    g = SynontCorridorGenerator()
    out = g.generate(n_steps=_N_FULL, seed=seed)
    p = out["prices"]
    diag = _compute_path_diagnostics(p, _I0, _I1, _T_START)
    # Also save daily price path and pooled standardized returns at 1h, 24h, 168h for Fig 1 & 2
    p_daily = p[::24].astype(np.float64)
    p_win = p[_I0 : _I1 + 1]
    lp = np.log(p_win)
    r1 = np.diff(lp)
    r4 = lp[4::4] - lp[:-4:4]
    r24 = lp[24::24] - lp[:-24:24]
    r72 = lp[72::72] - lp[:-72:72]
    r168 = lp[168::168] - lp[:-168:168]
    r720 = lp[720::720] - lp[:-720:720]
    # Only return raw returns for first 16 seeds to keep IPC light
    raw_r = (r1, r4, r24, r72, r168, r720) if seed < 116 else None
    return p_daily, diag, raw_r


_P_HIST_HC = None
_CUT_UTC = ""
_N_HC = 0


def _init_hc(p_hist, cut_utc, n_hc):
    global _P_HIST_HC, _CUT_UTC, _N_HC
    _P_HIST_HC, _CUT_UTC, _N_HC = p_hist, cut_utc, n_hc


def _run_hc(seed):
    g = SynontCorridorGenerator()
    st = g.infer_state_from_history(_P_HIST_HC, history_end_utc=_CUT_UTC, seed=int(seed) + 70000)
    return g.generate(
        n_steps=_N_HC,
        initial_price=st["initial_price"],
        seed=int(seed),
        hours_into_cycle=st["start_hours_into_cycle"],
        initial_state=st,
    )["prices"][::6].astype(np.float64)


def run_hindcast(p_full, t_full, cut_iso: str, days: int, n_paths: int = 300):
    dt_cut = datetime.fromisoformat(cut_iso.replace("Z", "+00:00")).astimezone(timezone.utc)
    t_cut = int(dt_cut.timestamp())
    p_pre = p_full[t_full <= t_cut]
    m_post = (t_full >= t_cut) & (t_full <= t_cut + days * 86400)
    t_post, p_post = t_full[m_post], p_full[m_post]
    n_hc = max(6, int(((t_post[-1] - t_cut) // 3600 // 6) * 6))
    with Pool(8, initializer=_init_hc, initargs=(p_pre, cut_iso, n_hc)) as pool:
        P6 = np.array(pool.map(_run_hc, range(1000, 1000 + n_paths)))
    t6 = t_cut + np.arange(P6.shape[1], dtype=np.int64) * 6 * 3600
    r6 = np.interp(t6, t_post, p_post)
    pct_ts = np.array([100.0 * np.mean(P6[:, j] <= r6[j]) for j in range(len(t6))])
    r_min, r_end = float(p_post.min()), float(p_post[-1])
    p_min_rk = float(100.0 * np.mean(P6.min(axis=1) <= r_min))
    p_end_rk = float(100.0 * np.mean(P6[:, -1] <= r_end))
    in_10_90 = float(100.0 * np.mean((pct_ts >= 10.0) & (pct_ts <= 90.0)))
    in_5_95 = float(100.0 * np.mean((pct_ts >= 5.0) & (pct_ts <= 95.0)))
    return dict(
        P6=P6, t6=t6, t_post=t_post, p_post=p_post, p_pre=p_pre, t_cut=t_cut,
        r_min=r_min, r_end=r_end, p_min_rk=p_min_rk, p_end_rk=p_end_rk,
        in_10_90=in_10_90, in_5_95=in_5_95,
    )


def main():
    t_start_wall = time.time()
    t_real, p_real = load_real_btc_up_to_now(fetch_live=True)
    i0 = int(round((t_real[0] - HALVING2_UTC.timestamp()) / 3600.0))
    i1 = int(round((t_real[-1] - HALVING2_UTC.timestamp()) / 3600.0))
    # Simulate H2 (Jul 2016) through end of 2030 (127,008 h)
    n_full = 127008

    # Pad real tape back to H2=0 with dummy prefix only for index alignment in _compute_path_diagnostics
    p_real_padded = np.concatenate([np.full(i0, p_real[0]), p_real])
    real_diag = _compute_path_diagnostics(p_real_padded, i0, i1, int(t_real[0]))
    # Replace real epoch stats with exact historical values (since Binance starts Aug 2017, after H2 Jul 2016)
    real_diag["epochs"] = {
        0: dict(pk_days=526.0, pk_mult=30.5, bear_days=363.0, bear_dd=84.0, tr_days=889.0, end_px=8700.0),
        1: dict(pk_days=548.0, pk_mult=7.9, bear_days=376.0, bear_dd=77.3, tr_days=924.0, end_px=64000.0),
        2: dict(pk_days=535.0, pk_mult=2.0, bear_days=425.0, bear_dd=67.2, tr_days=960.0, end_px=float(p_real[-1])),
    }

    N_PATHS = 64
    print(f"Simulating {N_PATHS} strict SYNONT 14.5-year paths (H2 2016 -> Dec 2030)...")
    with Pool(8, initializer=_init_w, initargs=(n_full, i0, i1, int(t_real[0]))) as pool:
        res = pool.map(_run_one_full, range(100, 100 + N_PATHS))

    P_daily = np.array([r[0] for r in res])
    diags = [r[1] for r in res]
    raw_pool = [r[2] for r in res if r[2] is not None]
    print(f"Finished {N_PATHS} full paths in {time.time() - t_start_wall:.1f}s")

    # =========================================================================
    # SAVE CLEAN CSV TABLES IN data/synont_*.csv
    # =========================================================================
    # 1. Emergent Macro Ratchet Ladder CSV (deterministic mean-field + stochastic ensemble)
    gen = SynontCorridorGenerator()
    cfg = gen.cfg
    H = int(round(cfg.halving_period_hours))
    T_cyc = (1.0 - cfg.x_star) * cfg.halving_period_hours
    lam = (cfg.h_cox / T_cyc) * gen.press_mult_12
    eta_sync = 1.0 - cfg.x_star
    macro_scale_0 = cfg.macro_epoch0_log_gain / gen._macro_unit_norm

    N_mf = np.zeros(cfg.h_cox); N_mf[1] = 1.0
    x_mf = 0.0
    mf_daily_x = []
    mf_rows = []
    prev_end = 650.0
    for ep in range(7):
        if ep > 0:
            other = [j for j in range(cfg.h_cox) if j != 1]
            mv = eta_sync * np.sum(N_mf[other])
            N_mf[other] *= (1.0 - eta_sync)
            N_mf[1] += mv
        xs = np.empty(H)
        for t in range(H):
            x_mf += macro_scale_0 * (cfg.q_basel ** ep) * float(np.dot(N_mf, gen.w_dyn_12))
            xs[t] = x_mf
            out = lam * N_mf
            N_mf = N_mf - out + np.roll(out, 1)
        if ep < 4:
            mf_daily_x.append(xs[::24])
        p_pk = 650.0 * np.exp(xs.max())
        ipk = int(np.argmax(xs))
        p_tr = 650.0 * np.exp(xs[ipk:].min())
        p_end = 650.0 * np.exp(xs[-1])
        mf_rows.append(dict(
            Epoch=f"Ep {ep} (H{ep+2}->H{ep+3})",
            MeanField_Peak_USD=round(p_pk, 1),
            MeanField_Trough_USD=round(p_tr, 1),
            MeanField_End_USD=round(p_end, 1),
            Step_Ratio=round(p_end / prev_end, 3),
            Peak_Month=round(ipk / 730.5, 1),
        ))
        prev_end = p_end
    p_asymp = 650.0 * np.exp(x_mf + macro_scale_0 * gen._macro_unit_norm * (cfg.q_basel ** 7) / (1.0 - cfg.q_basel))
    mf_rows.append(dict(Epoch="Asymptotic (k->inf)", MeanField_Peak_USD=np.nan, MeanField_Trough_USD=np.nan,
                        MeanField_End_USD=round(p_asymp, 1), Step_Ratio=1.0, Peak_Month=np.nan))
    pd.DataFrame(mf_rows).to_csv(DATA_DIR / "synont_emergent_ladder.csv", index=False)

    # 2. Six-horizon distribution CSV
    h_rows = []
    for h, lbl in [(1,"1h"),(4,"4h"),(24,"1d"),(72,"3d"),(168,"1w"),(720,"1mo")]:
        row = {"Horizon": lbl}
        for m in ("sd_pct", "ann_vol", "kurt", "skew", "p3", "p5", "q99", "q999"):
            vals = np.array([d["h_stats"][h][m] for d in diags])
            row[f"Real_{m}"] = round(real_diag["h_stats"][h][m], 4)
            row[f"SYNONT_{m}_Med"] = round(float(np.median(vals)), 4)
            row[f"SYNONT_{m}_P10"] = round(float(np.percentile(vals, 10)), 4)
            row[f"SYNONT_{m}_P90"] = round(float(np.percentile(vals, 90)), 4)
        h_rows.append(row)
    pd.DataFrame(h_rows).to_csv(DATA_DIR / "synont_six_horizon_distributions.csv", index=False)

    # 3. ACF & VR & Bunching CSV
    acf_rows = []
    for L in (1, 4, 12, 24, 72, 168, 720, 2160):
        row = {"Lag_h": L}
        for name, key in [("Signed", "acf_signed"), ("Abs", "acf_abs"), ("Sq", "acf_sq")]:
            vals = np.array([d[key][L] for d in diags])
            row[f"Real_{name}"] = round(real_diag[key][L], 4)
            row[f"SYNONT_{name}_Med"] = round(float(np.median(vals)), 4)
            row[f"SYNONT_{name}_P10"] = round(float(np.percentile(vals, 10)), 4)
            row[f"SYNONT_{name}_P90"] = round(float(np.percentile(vals, 90)), 4)
        acf_rows.append(row)
    pd.DataFrame(acf_rows).to_csv(DATA_DIR / "synont_acf_benchmarks.csv", index=False)

    vr_rows = []
    for k in (6, 24, 72, 168, 720):
        vals = np.array([d["vr"][k] for d in diags])
        vr_rows.append(dict(
            Horizon_h=k, Real_VR=round(real_diag["vr"][k], 4),
            SYNONT_VR_Med=round(float(np.median(vals)), 4),
            SYNONT_VR_P10=round(float(np.percentile(vals, 10)), 4),
            SYNONT_VR_P90=round(float(np.percentile(vals, 90)), 4),
        ))
    pd.DataFrame(vr_rows).to_csv(DATA_DIR / "synont_vr_benchmarks.csv", index=False)

    # 4. Yearly 2018-2026 CSV
    yr_rows = []
    for yr in range(2018, 2027):
        row = {"Year": yr}
        for m in ("vol", "kurt", "dd30"):
            vals = np.array([d["yearly"][yr][m] for d in diags])
            row[f"Real_{m}"] = round(real_diag["yearly"][yr][m], 2)
            row[f"SYNONT_{m}_Med"] = round(float(np.median(vals)), 2)
            row[f"SYNONT_{m}_P10"] = round(float(np.percentile(vals, 10)), 2)
            row[f"SYNONT_{m}_P90"] = round(float(np.percentile(vals, 90)), 2)
            row[f"Real_{m}_Pct"] = round(float(100.0 * np.mean(vals <= real_diag["yearly"][yr][m])), 1)
        yr_rows.append(row)
    pd.DataFrame(yr_rows).to_csv(DATA_DIR / "synont_yearly_benchmarks.csv", index=False)

    # 5. Fast moves & smoothness CSV
    fm_rows = []
    for key, lbl in [
        ("up6_5", "6h Rise >= 5% (/yr)"),
        ("dn6_5", "6h Fall >= 5% (/yr)"),
        ("up72_20", "72h Rise >= 20% (/yr)"),
        ("dn72_20", "72h Fall >= 20% (/yr)"),
        ("dn72_30", "72h Fall >= 30% (/yr)"),
        ("up72_calm", "72h Rise >= 20% Calm 30d<=15% (/yr)"),
    ]:
        vals = np.array([d["fast"][key] for d in diags])
        fm_rows.append(dict(
            Metric=lbl, Real=round(real_diag["fast"][key], 3),
            SYNONT_Med=round(float(np.median(vals)), 3),
            SYNONT_P10=round(float(np.percentile(vals, 10)), 3),
            SYNONT_P90=round(float(np.percentile(vals, 90)), 3),
        ))
    pd.DataFrame(fm_rows).to_csv(DATA_DIR / "synont_fast_moves.csv", index=False)

    # 6. Epoch timing CSV
    ep_rows = []
    for ep, lbl in [(0, "Ep0 (2016-20)"), (1, "Ep1 (2020-24)"), (2, "Ep2 (2024-26)")]:
        row = {"Epoch": lbl}
        for m in ("pk_days", "pk_mult", "bear_days", "bear_dd", "end_px"):
            vals = np.array([d["epochs"][ep][m] for d in diags])
            row[f"Real_{m}"] = round(real_diag["epochs"][ep][m], 2)
            row[f"SYNONT_{m}_Med"] = round(float(np.median(vals)), 2)
            row[f"SYNONT_{m}_P10"] = round(float(np.percentile(vals, 10)), 2)
            row[f"SYNONT_{m}_P90"] = round(float(np.percentile(vals, 90)), 2)
        ep_rows.append(row)
    pd.DataFrame(ep_rows).to_csv(DATA_DIR / "synont_epoch_timing.csv", index=False)

    # =========================================================================
    # CAUSAL HINDCAST SUITE (Aug 2026, Dec 5 2026, Aug 2018, Aug 2022, Feb 2020)
    # =========================================================================
    print("Running causal out-of-sample hindcast suite (5 historical cutoffs)...")
    hc_aug26 = run_hindcast(p_real, t_real, "2026-08-22T00:00:00Z", 125, n_paths=400)
    hc_dec26 = run_hindcast(p_real, t_real, "2026-12-05T20:00:00Z", 20, n_paths=400)
    hc_aug18 = run_hindcast(p_real, t_real, "2018-08-22T00:00:00Z", 120, n_paths=200)
    hc_aug22 = run_hindcast(p_real, t_real, "2022-08-22T00:00:00Z", 120, n_paths=200)
    hc_covid = run_hindcast(p_real, t_real, "2020-02-15T00:00:00Z", 120, n_paths=200)

    hc_rows = []
    for lbl, hc in [
        ("Aug 22, 2026 -> Dec 22 (+122d)", hc_aug26),
        ("Dec 05, 2026 -> Dec 22 (+17d)", hc_dec26),
        ("Aug 22, 2018 -> Dec 20 (+120d)", hc_aug18),
        ("Aug 22, 2022 -> Dec 20 (+120d)", hc_aug22),
        ("Feb 15, 2020 -> Jun 14 (COVID +120d)", hc_covid),
    ]:
        p0 = float(hc["p_pre"][-1])
        hc_rows.append(dict(
            Case=lbl,
            Start_USD=round(p0, 0),
            Real_Min_USD=round(hc["r_min"], 0),
            Real_End_USD=round(hc["r_end"], 0),
            Min_Rank_Pct=round(hc["p_min_rk"], 1),
            End_Rank_Pct=round(hc["p_end_rk"], 1),
            In_10_90_Pct=round(hc["in_10_90"], 1),
            In_5_95_Pct=round(hc["in_5_95"], 1),
        ))
    pd.DataFrame(hc_rows).to_csv(DATA_DIR / "synont_hindcast_audit.csv", index=False)

    # =========================================================================
    # FIGURE 1: Emergent Macro Ratchet Ladder & Binary Protected-Route Stack
    # =========================================================================
    fig = plt.figure(figsize=(15.0, 9.6), dpi=200)
    gs = fig.add_gridspec(2, 2, height_ratios=[1.35, 1.0], hspace=0.34, wspace=0.22)
    axA = fig.add_subplot(gs[0, :])
    axB = fig.add_subplot(gs[1, 0])
    axC = fig.add_subplot(gs[1, 1])

    dt_d = [HALVING2_UTC + timedelta(days=d) for d in range(P_daily.shape[1])]
    q10, q25, q50, q75, q90 = np.percentile(P_daily, [10, 25, 50, 75, 90], axis=0)
    axA.fill_between(dt_d, q10, q90, color="#2563eb", alpha=0.14, label="SYNONT 10–90% unconstrained corridor")
    axA.fill_between(dt_d, q25, q75, color="#2563eb", alpha=0.22, label="SYNONT 25–75% core")
    for s_idx in (4, 17, 33):
        axA.plot(dt_d, P_daily[s_idx], color="#334155", lw=0.65, alpha=0.32, label="3 sample SYNONT paths" if s_idx == 4 else None)
    axA.plot(dt_d, q50, color="#1d4ed8", lw=2.3, label="SYNONT ensemble median (64 paths)")
    mf_cat = np.concatenate(mf_daily_x)[: len(dt_d)]
    axA.plot(dt_d[: len(mf_cat)], 650.0 * np.exp(mf_cat), color="#7c3aed", lw=1.6, ls="--", label=f"Zero-noise mean-field ratchet (asymp. ${p_asymp/1e3:.0f}k)")
    dt_r_d = [datetime.fromtimestamp(int(x), timezone.utc) for x in t_real[::24]]
    axA.plot(dt_r_d, p_real[::24], color="#111827", lw=2.0, label="Real BTCUSDT (2017–2026-12-22)")
    for hdt, lbl in [(HALVING2_UTC, "H2 Jul '16"), (HALVING3_UTC, "H3 May '20"), (HALVING4_UTC, "H4 Apr '24"),
                     (datetime(2028, 4, 17, tzinfo=timezone.utc), "H5 Apr '28")]:
        axA.axvline(hdt, color="#7c3aed", ls=":", lw=1.1, alpha=0.75)
        axA.text(hdt + timedelta(days=30), 620, lbl, color="#6d28d9", fontsize=8.0, fontweight="bold", va="bottom")
    axA.set_yscale("log")
    axA.set_ylim(500, 1.5e6)
    axA.yaxis.set_major_formatter(mticker.FuncFormatter(fmt_usd))
    axA.yaxis.set_minor_formatter(mticker.NullFormatter())
    axA.xaxis.set_major_locator(mdates.YearLocator(2))
    axA.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    axA.set_ylabel("BTC Price (USD, log scale)")
    axA.set_title("A. Strict SYNONT Emergent Macro Ratchet Ladder (2016–2030) — Zero S2F Equilibrium & Zero Restoring Spring", fontsize=11, fontweight="bold")
    axA.grid(True, which="both", ls=":", alpha=0.35)
    axA.legend(loc="upper left", ncol=2, fontsize=8.0, framealpha=0.92)

    # Panel B: Protected-Route Stack Primality Visibility V(m)
    m_all = np.append(gen.m_rungs, 105)
    vis_all = np.append(gen.visibility, np.exp(-3.0 * cfg.beta_bar))
    cols_b = ["#dc2626" if m == 105 else ("#16a34a" if m in (97, 101, 103) else "#3b82f6") for m in m_all]
    axB.bar(np.arange(len(m_all)), vis_all * 100.0, color=cols_b, alpha=0.88)
    axB.set_xticks(np.arange(len(m_all)))
    axB.set_xticklabels([str(m) for m in m_all], fontsize=8.2)
    axB.set_ylim(0, 118)
    axB.set_ylabel("Fringe Visibility V(m) (%)")
    axB.set_xlabel("Proton–Compton Binary Ladder Depth m  (T_m = 2^(m-90) h)")
    axB.set_title("B. Protected-Route Stack: Prime Resonances (V=100%) vs. Composite Barriers", fontsize=10.2, fontweight="bold")
    axB.grid(True, axis="y", ls=":", alpha=0.35)
    axB.legend(handles=[
        mpatches.Patch(color="#16a34a", label="Prime open channels (97, 101, 103: V=100%)"),
        mpatches.Patch(color="#3b82f6", label="Composite barriers V=exp(-ω(m)·0.22)"),
        mpatches.Patch(color="#dc2626", label="Bitcoin halving cut m=105=3×5×7 (V=51.7%)"),
    ], loc="lower left", fontsize=7.6, framealpha=0.93)

    # Panel C: Macro 12-Step Wyckoff-Elliott Population Dynamics over 1 Halving Epoch
    N_ev = np.zeros(12); N_ev[1] = 1.0
    t_mo = np.linspace(0, 48, 480)
    dt_step = H / 480.0
    p_acc, p_mkup, p_dist, p_mkdn, p_flow = [], [], [], [], []
    for _ in range(480):
        p_acc.append(N_ev[0] + N_ev[11])
        p_mkup.append(np.sum(N_ev[1:6]))
        p_dist.append(N_ev[6] + N_ev[7])
        p_mkdn.append(np.sum(N_ev[8:11]))
        p_flow.append(float(np.dot(N_ev, gen.w_dyn_12)))
        for _sub in range(int(round(dt_step))):
            out = lam * N_ev
            N_ev = N_ev - out + np.roll(out, 1)
    axC.plot(t_mo, p_mkup, color="#16a34a", lw=2.0, label="E¹ Markup (5 sub-waves)")
    axC.plot(t_mo, p_dist, color="#d97706", lw=1.8, label="E² Distribution membrane")
    axC.plot(t_mo, p_mkdn, color="#dc2626", lw=2.0, label="E³ Markdown (3 sub-waves)")
    axC.plot(t_mo, p_acc, color="#2563eb", lw=1.6, ls="--", label="E⁰ Accumulation base")
    axC.axhline(0.0, color="#64748b", lw=0.8)
    axC.set_xlabel("Months Post-Halving (Δs(105) = 1 Reset)")
    axC.set_ylabel("Branch Population Fraction")
    axC.set_title("C. 12-Step (h_Cox=12) Zero-Balance Wyckoff–Elliott Markov Evolution", fontsize=10.2, fontweight="bold")
    axC.grid(True, ls=":", alpha=0.35)
    axC.legend(loc="upper right", fontsize=7.8, framealpha=0.92)

    for ext in ("png", "pdf"):
        fig.savefig(PLOTS_DIR / f"synont_fig1_macro_ratchet_and_routes.{ext}", bbox_inches="tight", dpi=200)
    plt.close(fig)

    # =========================================================================
    # FIGURE 2: Six-Horizon Return Distributions & Lorentzian Yield Tails
    # =========================================================================
    fig, axes = plt.subplots(2, 3, figsize=(15.0, 8.6), dpi=200)
    plt.subplots_adjust(hspace=0.34, wspace=0.22)
    lp_r = np.log(p_real)
    real_r_list = [np.diff(lp_r), lp_r[4::4]-lp_r[:-4:4], lp_r[24::24]-lp_r[:-24:24],
                   lp_r[72::72]-lp_r[:-72:72], lp_r[168::168]-lp_r[:-168:168], lp_r[720::720]-lp_r[:-720:720]]
    h_lbls = ["1-Hour Returns", "4-Hour Returns", "1-Day Returns", "3-Day Returns", "1-Week Returns", "1-Month Returns"]
    for idx_h, (ax, rr, lbl) in enumerate(zip(axes.ravel(), real_r_list, h_lbls)):
        zr = (rr - np.mean(rr)) / np.std(rr)
        syn_cat = np.concatenate([rp[idx_h] for rp in raw_pool])
        zs = (syn_cat - np.mean(syn_cat)) / np.std(syn_cat)
        bins = np.linspace(-8.5, 8.5, 70)
        centers = 0.5 * (bins[:-1] + bins[1:])
        hr, _ = np.histogram(zr, bins=bins, density=True)
        hs, _ = np.histogram(zs, bins=bins, density=True)
        gauss = np.exp(-0.5 * centers**2) / np.sqrt(2 * np.pi)
        ax.semilogy(centers, np.maximum(hs, 1e-6), color="#1d4ed8", lw=2.0, label="SYNONT Corridor")
        ax.semilogy(centers, np.maximum(hr, 1e-6), "o", color="#dc2626", ms=3.0, alpha=0.82, label="Real BTCUSDT")
        ax.semilogy(centers, np.maximum(gauss, 1e-6), "--", color="#94a3b8", lw=1.2, label="Gaussian")
        ax.axvline(np.sqrt(3.0), color="#15803d", ls=":", lw=1.0, alpha=0.75)
        ax.axvline(-np.sqrt(3.0), color="#15803d", ls=":", lw=1.0, alpha=0.75)
        ax.set_xlim(-8.5, 8.5)
        ax.set_ylim(2e-5, 1.5)
        ax.set_yticks([1e-4, 1e-3, 1e-2, 1e-1, 1.0])
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"1e{int(round(np.log10(x)))}" if x > 0 else ""))
        ax.yaxis.set_minor_formatter(mticker.NullFormatter())
        ax.set_title(f"{lbl}  (kurt Real {kurtosis(rr):.1f} vs SYN {kurtosis(syn_cat):.1f})", fontsize=9.6, fontweight="bold")
        ax.set_xlabel("Standardized Return r / σ")
        ax.grid(True, which="both", ls=":", alpha=0.35)
        if idx_h == 0:
            ax.legend(loc="upper right", fontsize=7.6, framealpha=0.92)
    fig.suptitle("Multi-Horizon Return Distributions (1h to 1mo): Real BTCUSDT vs. Strict SYNONT Lorentzian Yield (z_c = ±√3)", fontsize=11.8, fontweight="bold", y=0.98)
    for ext in ("png", "pdf"):
        fig.savefig(PLOTS_DIR / f"synont_fig2_multi_horizon_distributions.{ext}", bbox_inches="tight", dpi=200)
    plt.close(fig)

    # =========================================================================
    # FIGURE 3: ACF(r), ACF(|r|), VR(tau) & Post-Shock Bunching
    # =========================================================================
    fig, axes = plt.subplots(1, 3, figsize=(15.2, 4.9), dpi=200)
    plt.subplots_adjust(wspace=0.24)
    ax1, ax2, ax3 = axes

    lags = [1, 4, 12, 24, 72, 168, 720, 2160]
    lag_lbls = ["1h", "4h", "12h", "1d", "3d", "1w", "1mo", "3mo"]
    xl = np.arange(len(lags))
    for key, col, mk, lbl in [("acf_abs", "#1d4ed8", "o", "SYNONT ACF(|r|)"), ("acf_signed", "#64748b", "s", "SYNONT ACF(r)")]:
        mat = np.array([[d[key][L] for L in lags] for d in diags])
        ax1.fill_between(xl, np.percentile(mat, 10, axis=0), np.percentile(mat, 90, axis=0), color=col, alpha=0.16)
        ax1.plot(xl, np.median(mat, axis=0), f"{mk}-", color=col, lw=1.9, label=lbl)
    ax1.plot(xl, [real_diag["acf_abs"][L] for L in lags], "D-", color="#dc2626", lw=2.0, ms=5, label="Real ACF(|r|)")
    ax1.plot(xl, [real_diag["acf_signed"][L] for L in lags], "^--", color="#111827", lw=1.4, ms=4, label="Real ACF(r)")
    ax1.axhline(0, color="#94a3b8", ls=":", lw=1.0)
    ax1.set_xticks(xl); ax1.set_xticklabels(lag_lbls, fontsize=8.5)
    ax1.set_ylabel("Autocorrelation")
    ax1.set_title("A. Signed vs. |r| Clustering (1h–3mo)", fontsize=10.3, fontweight="bold")
    ax1.grid(True, ls=":", alpha=0.35); ax1.legend(loc="upper right", fontsize=7.5, framealpha=0.92)

    vr_ks = [6, 24, 72, 168, 720]
    xv = np.arange(len(vr_ks))
    vr_mat = np.array([[d["vr"][k] for k in vr_ks] for d in diags])
    ax2.fill_between(xv, np.percentile(vr_mat, 10, axis=0), np.percentile(vr_mat, 90, axis=0), color="#2563eb", alpha=0.18, label="SYNONT 10–90%")
    ax2.plot(xv, np.median(vr_mat, axis=0), "o-", color="#1d4ed8", lw=2.1, label="SYNONT median")
    ax2.plot(xv, [real_diag["vr"][k] for k in vr_ks], "D-", color="#dc2626", lw=2.1, ms=5.5, label="Real BTCUSDT")
    ax2.axhline(1.0, color="#94a3b8", ls=":", lw=1.0)
    ax2.set_xticks(xv); ax2.set_xticklabels(["6h", "24h", "72h", "1w", "1mo"], fontsize=8.8)
    ax2.set_ylim(0.68, 1.22); ax2.set_ylabel("Variance Ratio VR(τ)")
    ax2.set_title("B. Multi-Horizon Variance Ratios", fontsize=10.3, fontweight="bold")
    ax2.grid(True, ls=":", alpha=0.35); ax2.legend(loc="lower right", fontsize=8.0, framealpha=0.92)

    bw = [1, 4, 12, 24, 72, 168]
    xb = np.arange(len(bw))
    bd_mat = np.array([[d["bunch_drop"][w] for w in bw] for d in diags])
    br_mat = np.array([[d["bunch_rally"][w] for w in bw] for d in diags])
    ax3.fill_between(xb, np.percentile(bd_mat, 10, axis=0), np.percentile(bd_mat, 90, axis=0), color="#dc2626", alpha=0.14)
    ax3.plot(xb, np.median(bd_mat, axis=0), "o-", color="#b91c1c", lw=1.9, label="SYNONT after <−3σ drop")
    ax3.plot(xb, [real_diag["bunch_drop"][w] for w in bw], "D--", color="#dc2626", lw=1.8, ms=5, label="Real after <−3σ drop")
    ax3.plot(xb, np.median(br_mat, axis=0), "s-", color="#1d4ed8", lw=1.8, label="SYNONT after >+3σ rally")
    ax3.plot(xb, [real_diag["bunch_rally"][w] for w in bw], "^--", color="#2563eb", lw=1.6, ms=5, label="Real after >+3σ rally")
    ax3.axhline(1.0, color="#94a3b8", ls=":", lw=1.0)
    ax3.set_xticks(xb); ax3.set_xticklabels(["+1h", "+4h", "+12h", "+1d", "+3d", "+1w"], fontsize=8.5)
    ax3.set_ylabel("Post-Shock |r| / Baseline |r|")
    ax3.set_title("C. Post-Shock Volatility Bunching", fontsize=10.3, fontweight="bold")
    ax3.grid(True, ls=":", alpha=0.35); ax3.legend(loc="upper right", fontsize=7.3, framealpha=0.92)

    for ext in ("png", "pdf"):
        fig.savefig(PLOTS_DIR / f"synont_fig3_vr_clustering_and_bunching.{ext}", bbox_inches="tight", dpi=200)
    plt.close(fig)

    # =========================================================================
    # FIGURE 4: Yearly Secular Maturation (2018-2026) & Master-Curve Collapse
    # =========================================================================
    fig, axes = plt.subplots(1, 3, figsize=(15.2, 4.9), dpi=200)
    plt.subplots_adjust(wspace=0.24)
    ax1, ax2, ax3 = axes
    yrs_list = list(range(2018, 2027))
    xy = np.arange(len(yrs_list))

    vol_m = np.array([[d["yearly"][y]["vol"] for y in yrs_list] for d in diags])
    ax1.fill_between(xy, np.percentile(vol_m, 10, axis=0), np.percentile(vol_m, 90, axis=0), color="#2563eb", alpha=0.18, label="SYNONT 10–90%")
    ax1.plot(xy, np.median(vol_m, axis=0), "o-", color="#1d4ed8", lw=2.0, label="SYNONT median")
    ax1.plot(xy, [real_diag["yearly"][y]["vol"] for y in yrs_list], "D-", color="#dc2626", lw=2.1, ms=5.5, label="Real BTCUSDT")
    ax1.set_xticks(xy); ax1.set_xticklabels([str(y)[2:] for y in yrs_list], fontsize=8.8)
    ax1.set_xlabel("Calendar Year (20XX)"); ax1.set_ylabel("Annualized Volatility (%)")
    ax1.set_title("A. Secular Archive Volatility Contraction", fontsize=10.2, fontweight="bold")
    ax1.grid(True, ls=":", alpha=0.35); ax1.legend(loc="upper right", fontsize=7.8, framealpha=0.92)

    # Panel B: Standardized CCDF collapse across 9 years (Real vs SYNONT)
    bins_z = np.linspace(0.2, 7.5, 45)
    cmap = plt.cm.viridis(np.linspace(0.1, 0.9, len(yrs_list)))
    for idx_y, y in enumerate(yrs_list):
        ts0 = int(datetime(y, 1, 1, tzinfo=timezone.utc).timestamp())
        ts1 = int(datetime(y + 1, 1, 1, tzinfo=timezone.utc).timestamp())
        m_y = (t_real >= ts0) & (t_real < ts1)
        ry = np.diff(np.log(p_real[m_y]))
        zy = np.abs(ry) / np.std(ry)
        ccdf = [np.mean(zy >= b) for b in bins_z]
        ax2.semilogy(bins_z, np.maximum(ccdf, 1e-5), color=cmap[idx_y], lw=1.0, alpha=0.75, label=str(y) if y in (2018, 2022, 2026) else None)
    syn_r1_all = np.concatenate([rp[0] for rp in raw_pool])
    zs_all = np.abs(syn_r1_all) / np.std(syn_r1_all)
    ax2.semilogy(bins_z, np.maximum([np.mean(zs_all >= b) for b in bins_z], 1e-5), color="#dc2626", lw=2.3, ls="--", label="SYNONT Master Curve")
    ax2.axvline(np.sqrt(3.0), color="#15803d", ls=":", lw=1.1, label="z_c = √3 Yield")
    ax2.set_ylim(5e-5, 1.0)
    ax2.set_yticks([1e-4, 1e-3, 1e-2, 1e-1, 1.0])
    ax2.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"1e{int(round(np.log10(x)))}" if x > 0 else ""))
    ax2.yaxis.set_minor_formatter(mticker.NullFormatter())
    ax2.set_xlabel("|r| / σ_year"); ax2.set_ylabel("CCDF P(|r| ≥ zσ)")
    ax2.set_title("B. 9-Year Standardized Master-Curve Collapse", fontsize=10.2, fontweight="bold")
    ax2.grid(True, which="both", ls=":", alpha=0.35); ax2.legend(loc="lower left", fontsize=7.4, framealpha=0.92)

    dd_m = np.array([[d["yearly"][y]["dd30"] for y in yrs_list] for d in diags])
    ax3.fill_between(xy, np.percentile(dd_m, 10, axis=0), np.percentile(dd_m, 90, axis=0), color="#2563eb", alpha=0.18, label="SYNONT 10–90%")
    ax3.plot(xy, np.median(dd_m, axis=0), "o-", color="#1d4ed8", lw=2.0, label="SYNONT median")
    ax3.plot(xy, [real_diag["yearly"][y]["dd30"] for y in yrs_list], "D-", color="#dc2626", lw=2.1, ms=5.5, label="Real BTCUSDT")
    ax3.set_xticks(xy); ax3.set_xticklabels([str(y)[2:] for y in yrs_list], fontsize=8.8)
    ax3.set_xlabel("Calendar Year (20XX)"); ax3.set_ylabel("Deepest 30-Day Drawdown (%)")
    ax3.set_title("C. Yearly 30d Drawdowns (No Bolted Cascades)", fontsize=10.2, fontweight="bold")
    ax3.grid(True, ls=":", alpha=0.35); ax3.legend(loc="upper right", fontsize=7.8, framealpha=0.92)

    for ext in ("png", "pdf"):
        fig.savefig(PLOTS_DIR / f"synont_fig4_yearly_evolution_and_collapse.{ext}", bbox_inches="tight", dpi=200)
    plt.close(fig)

    # =========================================================================
    # FIGURE 5: Composite-Barrier Geometric Tunneling, Fast Moves & Smoothness
    # =========================================================================
    fig, axes = plt.subplots(2, 2, figsize=(15.2, 9.2), dpi=200)
    plt.subplots_adjust(hspace=0.34, wspace=0.35)
    axA, axB, axC, axD = axes.ravel()

    # Run 1 detailed path to illustrate an emergent calm-barrier breakout & cascade
    det = gen.generate(n_steps=40000, seed=777)
    dp, dq, dz = det["prices"][:-1], det["barrier_charge"], det["corridor_coherence"]
    dlp = np.log(dp)
    dr72 = dlp[72:] - dlp[:-72]
    # Find sharpest upward breakout after high Q_bar and sharpest downward cascade
    cand_up = np.where((np.exp(dr72) - 1.0 >= 0.18) & (dq[:-72] >= 0.4))[0]
    ix_u = int(cand_up[0]) if len(cand_up) else int(np.argmax(dr72))
    ix_d = int(np.argmin(dr72))

    sl_u = slice(max(0, ix_u - 240), min(len(dp) - 1, ix_u + 168))
    hr_u = np.arange(sl_u.start, sl_u.stop) - ix_u
    axA.plot(hr_u, dp[sl_u] / dp[ix_u] * 100.0, color="#16a34a", lw=2.0, label="Price (indexed = 100 at breakout)")
    axA2 = axA.twinx()
    axA2.fill_between(hr_u, 0, dq[sl_u], color="#f59e0b", alpha=0.25, label="Stored Barrier Charge Q_bar")
    axA.axvline(0, color="#dc2626", ls="--", lw=1.0)
    axA.set_xlabel("Hours Relative to Tunneling Escape"); axA.set_ylabel("Indexed Price", color="#15803d")
    axA2.set_ylabel("Barrier Charge Q_bar", color="#b45309")
    axA.set_title("A. Emergent Calm-Barrier Tunneling Breakout (Zero Squeeze Switch)", fontsize=10.2, fontweight="bold")
    axA.grid(True, ls=":", alpha=0.35)
    l1, lb1 = axA.get_legend_handles_labels(); l2, lb2 = axA2.get_legend_handles_labels()
    axA.legend(l1 + l2, lb1 + lb2, loc="upper left", fontsize=7.6, framealpha=0.92)

    sl_d = slice(max(0, ix_d - 168), min(len(dp) - 1, ix_d + 240))
    hr_d = np.arange(sl_d.start, sl_d.stop) - ix_d
    axB.plot(hr_d, dp[sl_d] / dp[ix_d] * 100.0, color="#dc2626", lw=2.0, label="Price (indexed = 100 at onset)")
    axB2 = axB.twinx()
    axB2.plot(hr_d, dz[sl_d], color="#2563eb", lw=1.2, alpha=0.75, label="Corridor Coherence |Z|")
    axB2.axhline(np.sqrt(3.0), color="#7c3aed", ls=":", lw=1.2, label="Cartan Yield z_c = √3")
    axB.axvline(0, color="#111827", ls="--", lw=1.0)
    axB.set_xlabel("Hours Relative to Cascade Onset"); axB.set_ylabel("Indexed Price", color="#b91c1c")
    axB2.set_ylabel("Corridor Coherence |Z|", color="#1d4ed8")
    axB.set_title("B. Emergent Downside Cascade via Cartan Yield (Zero Cascade Switch)", fontsize=10.2, fontweight="bold")
    axB.grid(True, ls=":", alpha=0.35)
    l1, lb1 = axB.get_legend_handles_labels(); l2, lb2 = axB2.get_legend_handles_labels()
    axB.legend(l1 + l2, lb1 + lb2, loc="upper right", fontsize=7.6, framealpha=0.92)

    # Panel C: Fast-move annual rates
    fm_keys = ["up6_5", "dn6_5", "up72_20", "dn72_20", "dn72_30", "up72_calm"]
    fm_lbls = ["6h +5%", "6h −5%", "72h +20%", "72h −20%", "72h −30%", "Calm\n72h +20%"]
    xf = np.arange(len(fm_keys))
    syn_fm = np.array([[d["fast"][k] for k in fm_keys] for d in diags])
    syn_med = np.median(syn_fm, axis=0)
    axC.bar(xf - 0.18, [real_diag["fast"][k] for k in fm_keys], width=0.34, color="#dc2626", alpha=0.88, label="Real BTC (2017–26)")
    axC.bar(xf + 0.18, syn_med, width=0.34, color="#2563eb", alpha=0.88, label="SYNONT med (10–90% bar)")
    axC.errorbar(xf + 0.18, syn_med, yerr=[syn_med - np.percentile(syn_fm, 10, axis=0), np.percentile(syn_fm, 90, axis=0) - syn_med],
                 fmt="none", ecolor="#1e3a8a", elinewidth=1.4, capsize=4)
    axC.set_xticks(xf); axC.set_xticklabels(fm_lbls, fontsize=8.4)
    axC.set_ylabel("Events per Year (14d Debounced)")
    axC.set_title("C. Emergent Fast-Move & Calm-Breakout Rates", fontsize=10.2, fontweight="bold")
    axC.grid(True, axis="y", ls=":", alpha=0.35); axC.legend(loc="upper right", fontsize=8.0, framealpha=0.92)

    # Panel D: Path Smoothness (Kaufman ER across 6h..1w + C_max 24h)
    taus = [6, 24, 72, 168]
    xt = np.arange(len(taus) + 1)
    er_real = [real_diag["er"][t] for t in taus] + [real_diag["cmax24"]]
    er_syn = np.array([[d["er"][t] for t in taus] + [d["cmax24"]] for d in diags])
    er_med = np.median(er_syn, axis=0)
    axD.bar(xt - 0.18, er_real, width=0.34, color="#dc2626", alpha=0.88, label="Real BTCUSDT")
    axD.bar(xt + 0.18, er_med, width=0.34, color="#2563eb", alpha=0.88, label="SYNONT med (10–90%)")
    axD.errorbar(xt + 0.18, er_med, yerr=[er_med - np.percentile(er_syn, 10, axis=0), np.percentile(er_syn, 90, axis=0) - er_med],
                 fmt="none", ecolor="#1e3a8a", elinewidth=1.4, capsize=4)
    axD.set_xticks(xt); axD.set_xticklabels(["ER(6h)", "ER(24h)", "ER(72h)", "ER(1w)", "C_max(24h)"], fontsize=8.5)
    axD.set_ylim(0, 0.65); axD.set_ylabel("Ratio (0–1)")
    axD.set_title("D. Path Smoothness (Kaufman ER & Burst Concentration C_max)", fontsize=10.2, fontweight="bold")
    axD.grid(True, axis="y", ls=":", alpha=0.35); axD.legend(loc="upper right", fontsize=8.0, framealpha=0.92)

    for ext in ("png", "pdf"):
        fig.savefig(PLOTS_DIR / f"synont_fig5_tunneling_cascades_and_squeezes.{ext}", bbox_inches="tight", dpi=200)
    plt.close(fig)

    # =========================================================================
    # FIGURE 6: Cycle Timing, Bear Morphology & Unconstrained Ensemble Spread
    # =========================================================================
    fig, axes = plt.subplots(1, 3, figsize=(15.2, 4.9), dpi=200)
    plt.subplots_adjust(wspace=0.24)
    ax1, ax2, ax3 = axes

    eps = [0, 1, 2]
    xe = np.arange(3)
    pk_m = np.array([[d["epochs"][e]["pk_days"] for e in eps] for d in diags])
    ax1.bar(xe - 0.18, [real_diag["epochs"][e]["pk_days"] for e in eps], width=0.34, color="#dc2626", alpha=0.88, label="Real BTC")
    ax1.bar(xe + 0.18, np.median(pk_m, axis=0), width=0.34, color="#2563eb", alpha=0.88, label="SYNONT med (10–90%)")
    ax1.errorbar(xe + 0.18, np.median(pk_m, axis=0),
                 yerr=[np.median(pk_m, axis=0) - np.percentile(pk_m, 10, axis=0), np.percentile(pk_m, 90, axis=0) - np.median(pk_m, axis=0)],
                 fmt="none", ecolor="#1e3a8a", elinewidth=1.4, capsize=4)
    ax1.set_xticks(xe); ax1.set_xticklabels(["Ep0 (2016)", "Ep1 (2020)", "Ep2 (2024)"], fontsize=8.8)
    ax1.set_ylabel("Days Post-Halving to Cycle Top")
    ax1.set_title("A. Cycle Peak Timing (Δs(105)=1 Reset)", fontsize=10.2, fontweight="bold")
    ax1.grid(True, axis="y", ls=":", alpha=0.35); ax1.legend(loc="upper right", fontsize=7.8, framealpha=0.92)

    dd_ep = np.array([[d["epochs"][e]["bear_dd"] for e in eps] for d in diags])
    ax2.bar(xe - 0.18, [real_diag["epochs"][e]["bear_dd"] for e in eps], width=0.34, color="#dc2626", alpha=0.88, label="Real BTC")
    ax2.bar(xe + 0.18, np.median(dd_ep, axis=0), width=0.34, color="#2563eb", alpha=0.88, label="SYNONT med (10–90%)")
    ax2.errorbar(xe + 0.18, np.median(dd_ep, axis=0),
                 yerr=[np.median(dd_ep, axis=0) - np.percentile(dd_ep, 10, axis=0), np.percentile(dd_ep, 90, axis=0) - np.median(dd_ep, axis=0)],
                 fmt="none", ecolor="#1e3a8a", elinewidth=1.4, capsize=4)
    ax2.set_xticks(xe); ax2.set_xticklabels(["Ep0 (2018)", "Ep1 (2022)", "Ep2 (2026)"], fontsize=8.8)
    ax2.set_ylim(0, 105); ax2.set_ylabel("Peak-to-Trough Bear Drawdown (%)")
    ax2.set_title("B. Mandatory Markdown Bear Drawdowns", fontsize=10.2, fontweight="bold")
    ax2.grid(True, axis="y", ls=":", alpha=0.35); ax2.legend(loc="lower left", fontsize=7.8, framealpha=0.92)

    for k_s in range(12):
        ax3.plot(dt_d, P_daily[k_s], lw=0.75, alpha=0.45)
    ax3.plot(dt_r_d, p_real[::24], color="#111827", lw=2.0, label="Real BTCUSDT")
    ax3.set_yscale("log"); ax3.set_ylim(400, 3e6)
    ax3.yaxis.set_major_formatter(mticker.FuncFormatter(fmt_usd)); ax3.yaxis.set_minor_formatter(mticker.NullFormatter())
    ax3.xaxis.set_major_locator(mdates.YearLocator(4)); ax3.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax3.set_title("C. 12 Individual Unconstrained Paths", fontsize=10.2, fontweight="bold")
    ax3.grid(True, which="both", ls=":", alpha=0.35); ax3.legend(loc="upper left", fontsize=8.0, framealpha=0.92)

    for ext in ("png", "pdf"):
        fig.savefig(PLOTS_DIR / f"synont_fig6_cycle_timing_and_morphology.{ext}", bbox_inches="tight", dpi=200)
    plt.close(fig)

    # =========================================================================
    # FIGURE 7: Causal Out-of-Sample Hindcasts (Aug 2026, Dec 5 2026 & Multi-Cycle)
    # =========================================================================
    fig, axes = plt.subplots(1, 3, figsize=(15.4, 5.0), dpi=200)
    plt.subplots_adjust(wspace=0.22)
    ax1, ax2, ax3 = axes

    for idx_hc, (ax, hc, ttl) in enumerate([
        (ax1, hc_aug26, f"A. Aug 22 -> Dec 22, 2026\n({hc_aug26['in_10_90']:.0f}% in 10–90%, {hc_aug26['in_5_95']:.0f}% in 5–95%)"),
        (ax2, hc_dec26, f"B. Dec 05 -> Dec 22, 2026\n({hc_dec26['in_10_90']:.0f}% in 10–90%, Min {hc_dec26['p_min_rk']:.0f}th / End {hc_dec26['p_end_rk']:.0f}th)"),
    ]):
        P6 = hc["P6"]
        dt6 = [datetime.fromtimestamp(int(x), timezone.utc) for x in hc["t6"]]
        q05, q10, q50, q90, q95 = np.percentile(P6, [5, 10, 50, 90, 95], axis=0)
        ax.fill_between(dt6, q05, q95, color="#2563eb", alpha=0.14, label="5–95% shadow")
        ax.fill_between(dt6, q10, q90, color="#2563eb", alpha=0.20, label="10–90% shadow")
        ax.plot(dt6, q50, color="#1d4ed8", lw=2.0, label="SYNONT median")
        dt_p = [datetime.fromtimestamp(int(x), timezone.utc) for x in hc["t_post"][::6]]
        ax.plot(dt_p, hc["p_post"][::6], color="#dc2626", lw=2.2, label="Realized BTCUSDT")
        ax.set_yscale("log")
        if idx_hc == 0:
            ax.set_yticks([35000, 50000, 75000, 110000, 150000])
            ax.xaxis.set_major_locator(mdates.MonthLocator(interval=1))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%b '%y"))
        else:
            ax.set_yticks([30000, 40000, 50000, 65000, 85000, 110000])
            ax.xaxis.set_major_locator(mdates.DayLocator(interval=5))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(fmt_usd))
        ax.yaxis.set_minor_formatter(mticker.NullFormatter())
        ax.set_title(ttl, fontsize=10.0, fontweight="bold")
        ax.grid(True, which="both", ls=":", alpha=0.35)
        ax.legend(loc="upper left", fontsize=7.4, framealpha=0.92)

    # Panel C: Cross-cycle realized rank summary across all 5 causal hindcasts
    hc_lbls = ["Aug '26\n(+122d)", "Dec 5 '26\n(+17d)", "Aug '18\n(+120d)", "Aug '22\n(+120d)", "COVID '20\n(+120d)"]
    xh = np.arange(5)
    min_rks = [hc["p_min_rk"] for hc in (hc_aug26, hc_dec26, hc_aug18, hc_aug22, hc_covid)]
    end_rks = [hc["p_end_rk"] for hc in (hc_aug26, hc_dec26, hc_aug18, hc_aug22, hc_covid)]
    ax3.bar(xh - 0.18, min_rks, width=0.34, color="#2563eb", alpha=0.88, label="Window-Min Rank (pct)")
    ax3.bar(xh + 0.18, end_rks, width=0.34, color="#16a34a", alpha=0.88, label="Window-End Rank (pct)")
    ax3.axhspan(5, 95, color="#cbd5e1", alpha=0.25, label="5–95% healthy band")
    ax3.axhline(50, color="#64748b", ls=":", lw=1.0)
    ax3.set_xticks(xh); ax3.set_xticklabels(hc_lbls, fontsize=8.2)
    ax3.set_ylim(0, 100); ax3.set_ylabel("Realized Percentile in SYNONT Shadow")
    ax3.set_title("C. Cross-Cycle Causal Hindcast Ranks", fontsize=10.0, fontweight="bold")
    ax3.grid(True, axis="y", ls=":", alpha=0.35); ax3.legend(loc="upper right", fontsize=7.4, framealpha=0.92)

    for ext in ("png", "pdf"):
        fig.savefig(PLOTS_DIR / f"synont_fig7_causal_hindcasts.{ext}", bbox_inches="tight", dpi=200)
    plt.close(fig)

    print(f"All SYNONT CSVs & Figures 1-7 generated cleanly in {time.time() - t_start_wall:.1f}s!")


if __name__ == "__main__":
    main()
