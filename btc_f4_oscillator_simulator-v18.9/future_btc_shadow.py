"""
Standalone Future BTC Probability Shadow (v17 History-Conditioned Continuations)
================================================================================
Conditions the F4 v17 simulator on the complete real Binance BTCUSDT hourly tape
up to the latest available hour ("now"), generates an ensemble of N stochastic
continuations forward across 2027-2030 (through Halving 5 and the next cycle),
and renders a standalone probability-shadow figure + quantile summary table.

Usage:
    uv run --with numpy --with scipy --with matplotlib --with requests python future_btc_shadow.py
    uv run --with numpy --with scipy --with matplotlib --with requests python future_btc_shadow.py --n 500 --years 4 --h5-utc 2028-04-17T08:09:27Z
"""
import argparse
import csv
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

plt.rcParams["text.parse_math"] = False

from f4_oscillator_generator import F4StepOscillatorGenerator, F4OscillatorConfig, HALVING2_UTC
from synont_corridor_generator import SynontCorridorGenerator

ROOT = Path(__file__).resolve().parent
YB_DATA = Path("/home/michwill/yb_checks/data")


def load_real_btc_up_to_now(fetch_live: bool = True):
    """Loads local hourly BTCUSDT history and tops up to the current hour via Binance public API."""
    px = {}
    for f in sorted(YB_DATA.glob("btc_1h_binance_*.csv")):
        with open(f) as fh:
            for r in csv.DictReader(fh):
                px.setdefault(int(r["t_unix"]), float(r["price_at_hour"]))
    last_ts = max(px)

    if fetch_live:
        try:
            import requests
            now_ts = int(datetime.now(timezone.utc).timestamp())
            cur_ms = (last_ts + 3600) * 1000
            while cur_ms < now_ts * 1000:
                resp = requests.get(
                    "https://api.binance.com/api/v3/klines",
                    params={"symbol": "BTCUSDT", "interval": "1h", "startTime": cur_ms, "limit": 1000},
                    timeout=10,
                )
                if resp.status_code != 200:
                    break
                batch = resp.json()
                if not batch:
                    break
                for k in batch:
                    # k[0] = openTime ms, k[1] = open price (price_at_hour)
                    ts_s = int(k[0]) // 1000
                    px[ts_s] = float(k[1])
                cur_ms = int(batch[-1][0]) + 3600 * 1000
                if len(batch) < 1000:
                    break
        except Exception as exc:
            print(f"[info] Live Binance top-up skipped ({exc}); using cached tape.")

    t = np.array(sorted(px), dtype=np.int64)
    p = np.array([px[k] for k in t], dtype=np.float64)
    full = np.arange(t[0], t[-1] + 1, 3600, dtype=np.int64)
    idx = np.searchsorted(t, full, side="right") - 1
    return full, p[idx]


_W_GEN = None
_W_ST = None
_W_NSTEPS = None
_W_MODEL = "v17"
_W_P_HIST = None
_W_END_UTC = None


def _init_worker(model_name, h5_utc, st, n_steps, p_hist, end_utc):
    global _W_GEN, _W_ST, _W_NSTEPS, _W_MODEL, _W_P_HIST, _W_END_UTC
    fut = (h5_utc,) if h5_utc else None
    _W_MODEL = model_name
    if model_name == "synont":
        _W_GEN = SynontCorridorGenerator(future_halving_times_utc=fut)
    else:
        _W_GEN = F4StepOscillatorGenerator(future_halving_times_utc=fut)
    _W_ST = st
    _W_NSTEPS = n_steps
    _W_P_HIST = p_hist
    _W_END_UTC = end_utc


def _run_one(seed):
    st_use = _W_ST
    if _W_MODEL == "synont":
        # Sample macro discrete Markov-eversion burnin posterior per path for full epistemic spread
        st_use = _W_GEN.infer_state_from_history(_W_P_HIST, history_end_utc=_W_END_UTC, seed=int(seed) + 90000)
    out = _W_GEN.generate(
        n_steps=_W_NSTEPS,
        initial_price=float(st_use["initial_price"]),
        seed=int(seed),
        hours_into_cycle=float(st_use["start_hours_into_cycle"]),
        initial_state=st_use,
    )
    return out["prices"][::6].astype(np.float64)


def fmt_usd(x, _pos=None):
    if x >= 1e6:
        return f"${x/1e6:.1f}M"
    if x >= 1e3:
        return f"${x/1e3:.0f}k"
    return f"${x:.0f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=500, help="Number of continuation paths")
    ap.add_argument("--years", type=float, default=4.0, help="Years forward to simulate")
    ap.add_argument("--procs", type=int, default=8, help="Parallel worker processes")
    ap.add_argument("--seed", type=int, default=2026, help="Base random seed")
    ap.add_argument("--h5-utc", type=str, default=None, help="Optional Halving 5 UTC override (ISO-8601)")
    ap.add_argument("--model", type=str, default="synont", choices=["synont", "v17"],
                    help="Generator backend: 'synont' (strict discrete corridor) or 'v17' (F4 ODE)")
    ap.add_argument("--as-of", type=str, default=None,
                    help="Optional historical cutoff UTC (ISO-8601, e.g. 2026-08-22T00:00:00Z) to test hindcast vs realized tape")
    ap.add_argument("--no-live", action="store_true", help="Do not query Binance API for latest hours")
    ap.add_argument("--out", type=str, default=str(ROOT / "btc_future_probability_shadow"),
                    help="Output path prefix (.png and .pdf)")
    args = ap.parse_args()

    t_full, p_full = load_real_btc_up_to_now(fetch_live=(not args.no_live))
    if args.as_of:
        dt_cut = datetime.fromisoformat(args.as_of.replace("Z", "+00:00")).astimezone(timezone.utc)
        t_cut = int(dt_cut.timestamp())
        m_pre = t_full <= t_cut
        t_all, p_all = t_full[m_pre], p_full[m_pre]
        m_post = t_full >= t_all[-1]
        t_real_post, p_real_post = t_full[m_post], p_full[m_post]
    else:
        t_all, p_all = t_full, p_full
        t_real_post, p_real_post = None, None

    t_now = int(t_all[-1])
    dt_now = datetime.fromtimestamp(t_now, timezone.utc)
    end_utc = dt_now.strftime("%Y-%m-%dT%H:%M:%SZ")
    p_now = float(p_all[-1])

    fut_override = (args.h5_utc,) if args.h5_utc else None
    model_lbl = "SYNONT Corridor" if args.model == "synont" else "F4 v17"
    if args.model == "synont":
        gen = SynontCorridorGenerator(future_halving_times_utc=fut_override)
    else:
        gen = F4StepOscillatorGenerator(future_halving_times_utc=fut_override)
    st = gen.infer_state_from_history(p_all, history_end_utc=end_utc)

    n_steps = int(round(args.years * 8766.0))
    n_steps = (n_steps // 6) * 6

    if args.model == "synont":
        print(f"[{model_lbl}] Conditioned at {end_utc} | Spot=${p_now:,.0f} | "
              f"30d dd={st['trailing_30d_dd_pct']:.1f}% | 30d rng={st['trailing_30d_range_pct']:.1f}% | Q_bar={st['Q_bar']:.2f}")
    else:
        print(f"[{model_lbl}] Conditioned at {end_utc} | Spot=${p_now:,.0f} | Inferred vol={st['inferred_ann_vol_pct']:.1f}% | "
              f"30d dd={st['trailing_30d_dd_pct']:.1f}% | purge={st['purge_rem_h']}h | g_long={st['inferred_g_long']:+.2f}")
    print(f"Simulating {args.n} {model_lbl} continuations for {args.years:.1f} years ({n_steps:,} hours)...")

    with Pool(args.procs, initializer=_init_worker, initargs=(args.model, args.h5_utc, st, n_steps, p_all, end_utc)) as pool:
        P6 = np.array(pool.map(_run_one, range(args.seed, args.seed + args.n)))

    t6_fut = t_now + np.arange(P6.shape[1], dtype=np.int64) * (6 * 3600)
    dt_fut = [datetime.fromtimestamp(int(x), timezone.utc) for x in t6_fut]

    # Halving 5 timestamp & F4 equilibrium staircase across plotting range
    bounds_h = gen.get_halving_boundaries_hours(min_end_hour=st["start_hours_into_cycle"] + n_steps + 100.0)
    h5_dt = HALVING2_UTC + timedelta(hours=float(bounds_h[3]))
    h4_dt = HALVING2_UTC + timedelta(hours=float(bounds_h[2]))

    t_plot_start = int(datetime(2024, 1, 1, tzinfo=timezone.utc).timestamp())
    i_start = int(np.searchsorted(t_all, t_plot_start))
    t_hist_6 = t_all[i_start::6]
    p_hist_6 = p_all[i_start::6]
    if t_hist_6[-1] != t_all[-1]:
        t_hist_6 = np.append(t_hist_6, t_all[-1])
        p_hist_6 = np.append(p_hist_6, p_all[-1])
    dt_hist = [datetime.fromtimestamp(int(x), timezone.utc) for x in t_hist_6]

    h_eq_all = (np.concatenate([t_hist_6, t6_fut[1:]]) - HALVING2_UTC.timestamp()) / 3600.0
    eq_ref_gen = F4StepOscillatorGenerator(future_halving_times_utc=fut_override)
    eq_all, _, _, _ = eq_ref_gen.compute_equilibrium_staircase(h_eq_all, initial_price=650.0)
    dt_eq_all = dt_hist + dt_fut[1:]

    # Print milestone table
    milestones = [
        ("3m  (Mar 2027)", datetime(2027, 3, 20, tzinfo=timezone.utc)),
        ("6m  (Jun 2027)", datetime(2027, 6, 20, tzinfo=timezone.utc)),
        ("1y  (Dec 2027)", datetime(2027, 12, 20, tzinfo=timezone.utc)),
        ("H5  (Apr 2028)", h5_dt),
        ("2y  (Dec 2028)", datetime(2028, 12, 20, tzinfo=timezone.utc)),
        ("Peak(Oct 2029)", datetime(2029, 10, 15, tzinfo=timezone.utc)),
        ("4y  (Dec 2030)", datetime(2030, 12, 15, tzinfo=timezone.utc)),
    ]
    print(f"\nFuture BTC Price Probability Shadow (USD, N={args.n} {model_lbl} paths from ${p_now:,.0f}):")
    print(f"{'Horizon':16s} {'p05':>9s} {'p10':>9s} {'p25':>9s} {'MEDIAN':>10s} {'p75':>9s} {'p90':>9s} {'p95':>9s} | {'P>100k':>6s} {'P>150k':>6s} {'P<35k':>6s}")
    print("-" * 106)
    ms_pts = []
    for lbl, mdt in milestones:
        mts = int(mdt.timestamp())
        if mts <= t6_fut[-1]:
            j = int(np.argmin(np.abs(t6_fut - mts)))
            col = P6[:, j]
            q = np.percentile(col, [5, 10, 25, 50, 75, 90, 95])
            p100 = 100.0 * np.mean(col >= 100000.0)
            p150 = 100.0 * np.mean(col >= 150000.0)
            p35 = 100.0 * np.mean(col <= 35000.0)
            print(f"{lbl:16s} ${q[0]:8,.0f} ${q[1]:8,.0f} ${q[2]:8,.0f} ${q[3]:9,.0f} ${q[4]:8,.0f} ${q[5]:8,.0f} ${q[6]:8,.0f} | {p100:5.1f}% {p150:5.1f}% {p35:5.1f}%")
            ms_pts.append((mdt, q))

    # Peak price stats over 2027-2030
    m_2027 = (t6_fut >= int(datetime(2027, 1, 1, tzinfo=timezone.utc).timestamp())) & (
        t6_fut <= int(datetime(2028, 1, 1, tzinfo=timezone.utc).timestamp())
    )
    max_2027 = np.max(P6[:, m_2027], axis=1)
    min_2027 = np.min(P6[:, m_2027], axis=1)
    max_all = np.max(P6, axis=1)
    print(f"\n2027 High median: ${np.median(max_2027):,.0f} [10-90%: ${np.percentile(max_2027,10):,.0f} - ${np.percentile(max_2027,90):,.0f}]")
    print(f"2027 Low  median: ${np.median(min_2027):,.0f} [10-90%: ${np.percentile(min_2027,10):,.0f} - ${np.percentile(min_2027,90):,.0f}]")
    print(f"Cycle Peak median: ${np.median(max_all):,.0f} [10-90%: ${np.percentile(max_all,10):,.0f} - ${np.percentile(max_all,90):,.0f}]")

    # If hindcast mode (--as-of), compute realized path percentiles vs ensemble
    real_eval = None
    if t_real_post is not None and len(t_real_post) > 1:
        t_rend = int(t_real_post[-1])
        m_ov = t6_fut <= t_rend
        P_ov = P6[:, m_ov]
        t_ov = t6_fut[m_ov]
        # Interpolate real hourly onto 6h grid
        r_ov = np.interp(t_ov, t_real_post, p_real_post)
        pct_series = np.array([100.0 * np.mean(P_ov[:, j] <= r_ov[j]) for j in range(len(t_ov))])
        # Pathwise max/min over the realized window
        imax_r = int(np.argmax(p_real_post))
        imin_r = int(np.argmin(p_real_post))
        r_hi, dt_rhi = float(p_real_post[imax_r]), datetime.fromtimestamp(int(t_real_post[imax_r]), timezone.utc)
        r_lo, dt_rlo = float(p_real_post[imin_r]), datetime.fromtimestamp(int(t_real_post[imin_r]), timezone.utc)
        r_end, dt_rend = float(p_real_post[-1]), datetime.fromtimestamp(int(t_real_post[-1]), timezone.utc)
        sim_hi = np.max(P_ov, axis=1)
        sim_lo = np.min(P_ov, axis=1)
        sim_end = P_ov[:, -1]
        pct_hi = float(100.0 * np.mean(sim_hi <= r_hi))
        pct_lo = float(100.0 * np.mean(sim_lo <= r_lo))
        pct_end = float(100.0 * np.mean(sim_end <= r_end))
        # Point-in-time percentile at the exact date of the high and low
        j_hi = int(np.argmin(np.abs(t_ov - t_real_post[imax_r])))
        j_lo = int(np.argmin(np.abs(t_ov - t_real_post[imin_r])))
        pit_hi = float(100.0 * np.mean(P_ov[:, j_hi] <= r_hi))
        pit_lo = float(100.0 * np.mean(P_ov[:, j_lo] <= r_lo))
        frac_in_10_90 = float(100.0 * np.mean((pct_series >= 10.0) & (pct_series <= 90.0)))
        frac_in_5_95 = float(100.0 * np.mean((pct_series >= 5.0) & (pct_series <= 95.0)))
        frac_in_1_99 = float(100.0 * np.mean((pct_series >= 1.0) & (pct_series <= 99.0)))

        print(f"\n=== Realized Out-of-Sample Tape ({dt_now:%Y-%m-%d} -> {dt_rend:%Y-%m-%d}) vs {model_lbl} Shadow ===")
        print(f"Window High: ${r_hi:,.0f} on {dt_rhi:%Y-%m-%d %H:%M}Z  | sim window-max med ${np.median(sim_hi):,.0f} [10-90%: ${np.percentile(sim_hi,10):,.0f}-${np.percentile(sim_hi,90):,.0f}] | rank={pct_hi:.1f}th (point-in-time {pit_hi:.1f}th)")
        print(f"Window Low:  ${r_lo:,.0f} on {dt_rlo:%Y-%m-%d %H:%M}Z  | sim window-min med ${np.median(sim_lo):,.0f} [10-90%: ${np.percentile(sim_lo,10):,.0f}-${np.percentile(sim_lo,90):,.0f}] | rank={pct_lo:.1f}th (point-in-time {pit_lo:.1f}th)")
        print(f"Window End:  ${r_end:,.0f} on {dt_rend:%Y-%m-%d %H:%M}Z  | sim end med ${np.median(sim_end):,.0f} [10-90%: ${np.percentile(sim_end,10):,.0f}-${np.percentile(sim_end,90):,.0f}] | rank={pct_end:.1f}th")
        print(f"Time inside 10-90% band: {frac_in_10_90:.1f}% | inside 5-95%: {frac_in_5_95:.1f}% | inside 1-99%: {frac_in_1_99:.1f}%")
        print("\nMonthly checkpoints (realized vs F4 shadow):")
        print(f"{'Date':12s} {'Realized':>10s} {'p05':>9s} {'p10':>9s} {'MEDIAN':>10s} {'p90':>9s} {'p95':>9s} {'Rank':>7s}")
        for days in (14, 30, 60, 90, 105, 120):
            ts_c = t_now + days * 86400
            if ts_c <= t_rend:
                j = int(np.argmin(np.abs(t_ov - ts_c)))
                dtc = datetime.fromtimestamp(int(t_ov[j]), timezone.utc)
                rc = float(np.interp(t_ov[j], t_real_post, p_real_post))
                col = P_ov[:, j]
                qq = np.percentile(col, [5, 10, 50, 90, 95])
                rk = 100.0 * np.mean(col <= rc)
                print(f"{dtc:%Y-%m-%d}  ${rc:9,.0f} ${qq[0]:8,.0f} ${qq[1]:8,.0f} ${qq[2]:9,.0f} ${qq[3]:8,.0f} ${qq[4]:8,.0f} {rk:6.1f}%")
        real_eval = dict(
            r_hi=r_hi, dt_rhi=dt_rhi, pct_hi=pct_hi, pit_hi=pit_hi,
            r_lo=r_lo, dt_rlo=dt_rlo, pct_lo=pct_lo, pit_lo=pit_lo,
            r_end=r_end, dt_rend=dt_rend, pct_end=pct_end,
            frac_in_10_90=frac_in_10_90, frac_in_5_95=frac_in_5_95,
        )

    # ------------------------------------------------------------------
    # Build smooth probability-shadow fan plot (2 panels)
    # ------------------------------------------------------------------
    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(14.5, 10.2), dpi=200,
        gridspec_kw={"height_ratios": [1.35, 1.0], "hspace": 0.28},
    )

    # Smooth nested quantile layers for continuous "probability shadow" appearance
    bands = [
        (1, 99, 0.06, "1–99% shadow"),
        (3, 97, 0.07, None),
        (5, 95, 0.09, "5–95% shadow"),
        (10, 90, 0.11, "10–90% shadow"),
        (15, 85, 0.12, None),
        (25, 75, 0.16, "25–75% core"),
        (35, 65, 0.18, None),
    ]
    q_levels = sorted({p for lo, hi, _, _ in bands for p in (lo, hi)} | {50})
    Q = {lv: np.percentile(P6, lv, axis=0) for lv in q_levels}

    # --- Top Panel: 2024 -> 2030 Full Cycle Probability Shadow ---
    for lo, hi, al, _lbl in bands:
        ax1.fill_between(dt_fut, Q[lo], Q[hi], color="#1d4ed8", alpha=al, lw=0)
    # Subtle sample trajectories spanning lower/mid/upper paths
    order_end = np.argsort(P6[:, -1])
    sample_picks = [order_end[int(f * (args.n - 1))] for f in (0.12, 0.32, 0.52, 0.72, 0.88)]
    for idx_s, kp in enumerate(sample_picks):
        l_samp, = ax1.plot(dt_fut, P6[kp], color="#0f172a", lw=0.55, alpha=0.22)
    l_med, = ax1.plot(dt_fut, Q[50], color="#1e3a8a", lw=2.3)
    l_eq, = ax1.plot(dt_eq_all, eq_all, color="#15803d", lw=1.5, ls="--", alpha=0.80)
    l_real, = ax1.plot(dt_hist, p_hist_6, color="#111827", lw=1.9)
    l_post = None
    if t_real_post is not None:
        dt_post_6 = [datetime.fromtimestamp(int(x), timezone.utc) for x in t_real_post[::6]]
        p_post_6 = p_real_post[::6]
        if t_real_post[-1] != t_real_post[::6][-1]:
            dt_post_6.append(datetime.fromtimestamp(int(t_real_post[-1]), timezone.utc))
            p_post_6 = np.append(p_post_6, p_real_post[-1])
        l_post, = ax1.plot(dt_post_6, p_post_6, color="#dc2626", lw=2.1, zorder=8)

    ax1.axvline(dt_now, color="#dc2626", ls="--", lw=1.3, alpha=0.85)
    cut_tag = "CUTOFF" if args.as_of else "NOW"
    if args.as_of:
        ax1.text(dt_now + timedelta(days=12), 2.55e4, f"{cut_tag}\n{dt_now:%d %b %Y}\n${p_now:,.0f}",
                 color="#b91c1c", fontsize=8.2, fontweight="bold", va="bottom")
    else:
        ax1.text(dt_now + timedelta(days=14), 2.55e5, f"{cut_tag}\n{dt_now:%d %b %Y}\n${p_now:,.0f}",
                 color="#b91c1c", fontsize=8.3, fontweight="bold", va="top")
    ax1.axvline(h4_dt, color="#64748b", ls=":", lw=1.1)
    ax1.text(h4_dt + timedelta(days=10), 2.6e4, "Halving 4\nApr 2024", color="#475569", fontsize=7.8, va="bottom")
    ax1.axvline(h5_dt, color="#7c3aed", ls=":", lw=1.4)
    if args.model == "synont" and not args.as_of:
        ax1.text(h5_dt + timedelta(days=12), 4.8e5, f"Halving 5\n{h5_dt:%b %Y}", color="#6d28d9", fontsize=8.2, fontweight="bold", va="top")
    else:
        ax1.text(h5_dt + timedelta(days=12), 2.6e4, f"Halving 5\n{h5_dt:%b %Y}", color="#6d28d9", fontsize=8.2, fontweight="bold", va="bottom")

    # Annotate key medians cleanly with non-overlapping offsets and leader arrows
    ann_offsets = {
        datetime(2027, 12, 20, tzinfo=timezone.utc): (-42, 42),
        h5_dt: (36, -54),
        datetime(2029, 10, 15, tzinfo=timezone.utc): (0, 34),
    }
    for mdt, q in ms_pts:
        if mdt in ann_offsets:
            dx, dy = ann_offsets[mdt]
            ax1.scatter([mdt], [q[3]], color="#1e3a8a", s=28, zorder=6)
            ax1.annotate(
                f"{mdt:%b '%y}\nmed ${q[3]/1e3:.0f}k\n[${q[1]/1e3:.0f}k–${q[5]/1e3:.0f}k]",
                xy=(mdt, q[3]), xytext=(dx, dy), textcoords="offset points",
                ha="center", va="center", fontsize=7.6, fontweight="bold", color="#1e3a8a",
                bbox=dict(boxstyle="round,pad=0.24", fc="white", ec="#93c5fd", alpha=0.94),
                arrowprops=dict(arrowstyle="-", color="#60a5fa", lw=0.9),
                zorder=7,
            )

    ax1.set_yscale("log")
    ax1.set_ylim(1.8e4 if args.model == "synont" else 2.2e4, 6.0e5 if args.model == "synont" else 3.2e5)
    ax1.yaxis.set_major_formatter(mticker.FuncFormatter(fmt_usd))
    ax1.yaxis.set_minor_formatter(mticker.NullFormatter())
    ax1.set_yticks([20000, 35000, 50000, 75000, 100000, 150000, 250000, 450000] if args.model == "synont" else [25000, 35000, 50000, 75000, 100000, 150000, 200000, 300000])
    ax1.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 7)))
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%b '%y"))
    ax1.set_ylabel("BTC Price (USD, log scale)", fontsize=10)
    if args.model == "synont":
        state_str = f"spot ${p_now:,.0f}, 30d drawdown {st['trailing_30d_dd_pct']:.0f}%, 30d range {st['trailing_30d_range_pct']:.0f}%, barrier charge Q_bar={st['Q_bar']:.2f} (zero ODE / zero S2F rail)"
    else:
        state_str = f"spot ${p_now:,.0f}, ann. vol {st['inferred_ann_vol_pct']:.0f}%, 30d drawdown {st['trailing_30d_dd_pct']:.0f}%, post-climax floor {st['purge_rem_h']}h"
    if args.as_of:
        ax1.set_title(
            f"A. Causal Hindcast Probability Shadow from {dt_now:%Y-%m-%d %H:%M} UTC (Post-Aug Rally) vs Realized Tape — {args.n} {model_lbl} Paths\n"
            f"Inferred state at cutoff: {state_str}",
            fontsize=10.5, fontweight="bold",
        )
    else:
        ax1.set_title(
            f"A. Macro 4-Year BTC Probability Shadow (2024–2030) — {args.n} {model_lbl} Paths Conditioned on Live Tape to {dt_now:%Y-%m-%d %H:%M} UTC\n"
            f"Inferred current state: {state_str}",
            fontsize=10.5, fontweight="bold",
        )
    ax1.grid(True, which="both", ls=":", alpha=0.35)
    leg_handles = [
        mpatches.Patch(color="#1d4ed8", alpha=0.12),
        mpatches.Patch(color="#1d4ed8", alpha=0.25),
        mpatches.Patch(color="#1d4ed8", alpha=0.40),
        mpatches.Patch(color="#1d4ed8", alpha=0.60),
        l_samp, l_med, l_eq, l_real,
    ]
    leg_labels = [
        "1–99% shadow",
        "5–95% shadow",
        "10–90% shadow",
        "25–75% core",
        f"5 sample {model_lbl} trajectories",
        "Probability median (p50)",
        "v17 S2F ref. ($74.9k → $128.5k)",
        f"Conditioning tape (to {dt_now:%Y-%m-%d})",
    ]
    if l_post is not None:
        leg_handles.append(l_post)
        leg_labels.append(f"Realized post-cutoff ({dt_now:%b %d} – {real_eval['dt_rend']:%b %d %Y})")
    ax1.legend(leg_handles, leg_labels, loc="upper left", ncol=2, fontsize=7.9, framealpha=0.93)

    # --- Bottom Panel: Near-Term Zoom ---
    if args.as_of and real_eval is not None:
        t_z0 = t_now - 60 * 86400
        t_z1 = max(int(t_real_post[-1]) + 45 * 86400, t_now + 180 * 86400)
    else:
        t_z0 = int(datetime(2026, 10, 1, tzinfo=timezone.utc).timestamp())
        t_z1 = int(datetime(2027, 12, 31, tzinfo=timezone.utc).timestamp())
    iz0 = int(np.searchsorted(t_all, t_z0))
    dt_zh = [datetime.fromtimestamp(int(x), timezone.utc) for x in t_all[iz0:]]
    p_zh = p_all[iz0:]
    m_zf = t6_fut <= t_z1
    dt_zf = [dt_fut[j] for j in range(len(dt_fut)) if m_zf[j]]

    for lo, hi, al, _lbl in bands:
        ax2.fill_between(dt_zf, Q[lo][m_zf], Q[hi][m_zf], color="#0284c7", alpha=al, lw=0)
    for kp in sample_picks:
        ax2.plot(dt_zf, P6[kp, m_zf], color="#0f172a", lw=0.75, alpha=0.28)
    ax2.plot(dt_zf, Q[50][m_zf], color="#0369a1", lw=2.3, label=f"{model_lbl} median (p50)")
    ax2.plot(dt_zf, Q[10][m_zf], color="#0369a1", lw=1.0, ls="--", alpha=0.75, label="p10 / p90")
    ax2.plot(dt_zf, Q[90][m_zf], color="#0369a1", lw=1.0, ls="--", alpha=0.75)
    ax2.plot(dt_zh, p_zh, color="#111827", lw=2.0, label=f"Conditioning tape (to {dt_now:%b %d %Y})")
    if t_real_post is not None and real_eval is not None:
        dt_rfull = [datetime.fromtimestamp(int(x), timezone.utc) for x in t_real_post]
        ax2.plot(dt_rfull, p_real_post, color="#dc2626", lw=2.3, zorder=8,
                 label=f"Realized BTCUSDT ({dt_now:%b %d} – {real_eval['dt_rend']:%b %d %Y})")
        # Annotate realized High, Low, and Latest with their exact percentile ranks
        ax2.scatter([real_eval["dt_rhi"], real_eval["dt_rlo"], real_eval["dt_rend"]],
                    [real_eval["r_hi"], real_eval["r_lo"], real_eval["r_end"]],
                    color="#b91c1c", s=34, zorder=9)
        ax2.annotate(
            f"Real High {real_eval['dt_rhi']:%b %d}\n${real_eval['r_hi']/1e3:.1f}k ({real_eval['pit_hi']:.0f}th pct)",
            xy=(real_eval["dt_rhi"], real_eval["r_hi"]), xytext=(58, 24), textcoords="offset points",
            ha="center", fontsize=7.8, fontweight="bold", color="#991b1b",
            bbox=dict(boxstyle="round,pad=0.22", fc="white", ec="#fca5a5", alpha=0.94),
            arrowprops=dict(arrowstyle="-", color="#ef4444", lw=0.9), zorder=10,
        )
        ax2.annotate(
            f"Real Low {real_eval['dt_rlo']:%b %d}\n${real_eval['r_lo']/1e3:.1f}k ({real_eval['pit_lo']:.1f}th pct;\nwindow-min {real_eval['pct_lo']:.1f}th)",
            xy=(real_eval["dt_rlo"], real_eval["r_lo"]), xytext=(-58, -32), textcoords="offset points",
            ha="center", fontsize=7.6, fontweight="bold", color="#991b1b",
            bbox=dict(boxstyle="round,pad=0.22", fc="white", ec="#fca5a5", alpha=0.94),
            arrowprops=dict(arrowstyle="-", color="#ef4444", lw=0.9), zorder=10,
        )
        ax2.annotate(
            f"Now {real_eval['dt_rend']:%b %d}\n${real_eval['r_end']/1e3:.1f}k ({real_eval['pct_end']:.1f}th pct)",
            xy=(real_eval["dt_rend"], real_eval["r_end"]), xytext=(36, -24), textcoords="offset points",
            ha="center", fontsize=7.8, fontweight="bold", color="#991b1b",
            bbox=dict(boxstyle="round,pad=0.22", fc="white", ec="#fca5a5", alpha=0.94),
            arrowprops=dict(arrowstyle="-", color="#ef4444", lw=0.9), zorder=10,
        )
    ax2.axvline(dt_now, color="#dc2626", ls="--", lw=1.3, alpha=0.85)
    ax2.axhline(74904.0, color="#15803d", ls="--", lw=1.2, alpha=0.7, label="Epoch-2 F4 Equilibrium ($74.9k)")

    ax2.set_yscale("log")
    ax2.set_ylim(2.2e4, 1.45e5)
    ax2.yaxis.set_major_formatter(mticker.FuncFormatter(fmt_usd))
    ax2.yaxis.set_minor_formatter(mticker.NullFormatter())
    ax2.set_yticks([25000, 35000, 45000, 60000, 75000, 100000, 130000])
    ax2.xaxis.set_major_locator(mdates.MonthLocator(interval=1 if args.as_of else 2))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b '%y"))
    ax2.set_ylabel("BTC Price (USD, log scale)", fontsize=10)
    if args.as_of and real_eval is not None:
        ax2.set_title(
            f"B. Out-of-Sample Zoom ({datetime.fromtimestamp(t_z0, timezone.utc):%b %Y} – {datetime.fromtimestamp(t_z1, timezone.utc):%b %Y}): "
            f"Realized Path vs Causal {model_lbl} Shadow from {dt_now:%d %b %Y}\n"
            f"Realized stays inside 10–90% shadow {real_eval['frac_in_10_90']:.0f}% of time, inside 5–95% shadow {real_eval['frac_in_5_95']:.0f}% of time",
            fontsize=10.3, fontweight="bold",
        )
    else:
        ax2.set_title(
            f"B. Near-Term 12-Month {model_lbl} Probability Shadow (Oct 2026 – Dec 2027) — Seam Continuity & 2027 Distribution\n"
            f"2027 High med ${np.median(max_2027)/1e3:.0f}k [${np.percentile(max_2027,10)/1e3:.0f}k–${np.percentile(max_2027,90)/1e3:.0f}k]  |  "
            f"2027 Low med ${np.median(min_2027)/1e3:.0f}k [${np.percentile(min_2027,10)/1e3:.0f}k–${np.percentile(min_2027,90)/1e3:.0f}k]",
            fontsize=10.5, fontweight="bold",
        )
    ax2.grid(True, which="both", ls=":", alpha=0.35)
    ax2.legend(loc="upper left", ncol=2, fontsize=8.0, framealpha=0.92)

    out_prefix = Path(args.out)
    for ext in ("png", "pdf"):
        out_file = out_prefix.with_suffix(f".{ext}")
        fig.savefig(out_file, bbox_inches="tight", dpi=200)
        print(f"Saved {out_file}")
    plt.close(fig)


if __name__ == "__main__":
    main()
