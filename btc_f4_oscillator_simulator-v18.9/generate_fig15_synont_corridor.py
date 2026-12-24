"""
Generate Figure 15: Strict SYNONT Discrete Protected-Route Corridor vs. F4 v17 & Real BTC
=========================================================================================
4-panel publication-grade comparison for the `synont-discrete-corridor` branch:
  Panel A: Macro 2016-2030 Emergent Ladder (SYNONT zero-S2F 12-step Markov-eversion
           ratchet + 10-90% fan vs. v17 postulated S2F staircase vs. Real BTCUSDT).
  Panel B: Multi-Horizon Microstructure (VR 6h..1mo, ACF(|r|) 24h/1w, Kurtosis 1h/24h/1w).
  Panel C: Yearly 30-Day Drawdown Distribution & Crash-vs-Calm Year Spread (2018-2026).
  Panel D: Causal Out-of-Sample Hindcast from Aug 22, 2026 ($78.4k) -> Dec 20, 2026 ($46.4k)
           comparing Strict SYNONT (p10=$46.9k, 10.0% rank) vs. F4 v17 (0.6% rank).
"""
from datetime import datetime, timedelta, timezone
from multiprocessing import Pool
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
from scipy.stats import kurtosis

plt.rcParams["text.parse_math"] = False

from f4_oscillator_generator import F4StepOscillatorGenerator
from synont_corridor_generator import SynontCorridorGenerator, HALVING2_UTC
from future_btc_shadow import load_real_btc_up_to_now

ROOT = Path(__file__).resolve().parent
PLOTS = ROOT / "plots"
PLOTS.mkdir(exist_ok=True)


def fmt_usd(x, _pos=None):
    if x >= 1e6:
        return f"${x/1e6:.1f}M"
    if x >= 1e3:
        return f"${x/1e3:.0f}k"
    return f"${x:.0f}"


def _compute_stats(p):
    lp = np.log(np.maximum(p, 1e-12))
    r1 = np.diff(lp)
    v1 = float(np.var(r1))
    r6, r24, r72, r168, r720 = lp[6:]-lp[:-6], lp[24:]-lp[:-24], lp[72:]-lp[:-72], lp[168:]-lp[:-168], lp[720:]-lp[:-720]
    a = np.abs(r1) - np.mean(np.abs(r1))
    den = float(np.dot(a, a))
    n_yrs = int(len(p) // 8766)
    dd_y = []
    for y in range(n_yrs):
        seg = p[y*8766:(y+1)*8766]
        hi30 = np.array([seg[max(0, j-720):j+1].max() for j in range(0, len(seg), 6)])
        dd_y.append(float(np.max(1.0 - seg[::6] / hi30)) * 100.0)
    return dict(
        vr=[float(np.var(arr)/(k*v1)) for k, arr in [(6,r6),(24,r24),(72,r72),(168,r168),(720,r720)]],
        acf=[float(np.dot(a[:-24], a[24:])/den), float(np.dot(a[:-168], a[168:])/den)],
        kurt=[float(kurtosis(r1)), float(kurtosis(r24[::24])), float(kurtosis(r168[::168]))],
        dd_min=float(np.min(dd_y)), dd_med=float(np.median(dd_y)), dd_max=float(np.max(dd_y)),
        dd_spread=float(np.max(dd_y) - np.min(dd_y)),
    )


_N_FULL = 0
_I0 = 0
_I1 = 0


def _init_w(n_full, i0, i1):
    global _N_FULL, _I0, _I1
    _N_FULL, _I0, _I1 = n_full, i0, i1


def _run_syn(seed):
    g = SynontCorridorGenerator()
    p = g.generate(n_steps=_N_FULL, seed=seed)["prices"]
    return p[::24].astype(np.float64), _compute_stats(p[_I0:_I1+1])


def _run_v17(seed):
    g = F4StepOscillatorGenerator()
    p = g.generate(n_steps=_N_FULL, seed=seed)["prices"]
    return p[::24].astype(np.float64), _compute_stats(p[_I0:_I1+1])


_P_PRE = None


def _init_aug(p_pre):
    global _P_PRE
    _P_PRE = p_pre


def _run_aug_syn(seed):
    g = SynontCorridorGenerator()
    st = g.infer_state_from_history(_P_PRE, history_end_utc="2026-08-22T00:00:00Z", seed=seed)
    return g.generate(n_steps=120*24, initial_price=st["initial_price"], seed=seed+5000,
                      hours_into_cycle=st["start_hours_into_cycle"], initial_state=st)["prices"][::6]


def _run_aug_v17(seed):
    g = F4StepOscillatorGenerator()
    st = g.infer_state_from_history(_P_PRE, history_end_utc="2026-08-22T00:00:00Z")
    return g.generate(n_steps=120*24, initial_price=st["initial_price"], seed=seed+5000,
                      hours_into_cycle=st["start_hours_into_cycle"], initial_state=st)["prices"][::6]


def main():
    t_real, p_real = load_real_btc_up_to_now(fetch_live=True)
    i0 = int(round((t_real[0] - HALVING2_UTC.timestamp()) / 3600.0))
    i1 = int(round((t_real[-1] - HALVING2_UTC.timestamp()) / 3600.0))
    # Simulate from H2 (2016-07-09) through Dec 2030 (~14.5 years = 127,000 h)
    n_full = 127008

    N_PATHS = 48
    with Pool(8, initializer=_init_w, initargs=(n_full, i0, i1)) as pool:
        syn_res = pool.map(_run_syn, range(100, 100 + N_PATHS))
        v17_res = pool.map(_run_v17, range(100, 100 + N_PATHS))

    P_syn = np.array([r[0] for r in syn_res])
    S_syn = [r[1] for r in syn_res]
    P_v17 = np.array([r[0] for r in v17_res])
    S_v17 = [r[1] for r in v17_res]
    S_real = _compute_stats(p_real)

    # Deterministic mean-field emergent ladder of SYNONT (zero S2F!) vs v17 S2F staircase
    dt_daily = [HALVING2_UTC + timedelta(days=d) for d in range(P_syn.shape[1])]
    h_daily = np.arange(P_syn.shape[1], dtype=np.float64) * 24.0
    fg = F4StepOscillatorGenerator()
    eq_v17, _, _, _ = fg.compute_equilibrium_staircase(h_daily, initial_price=650.0)

    # Aug 22 -> Dec 20, 2026 causal hindcast (200 paths each)
    t_cut = int(datetime(2026, 8, 22, tzinfo=timezone.utc).timestamp())
    p_pre = p_real[t_real <= t_cut]
    m_post = t_real >= t_cut
    t_post, p_post = t_real[m_post], p_real[m_post]
    with Pool(8, initializer=_init_aug, initargs=(p_pre,)) as pool:
        A_syn = np.array(pool.map(_run_aug_syn, range(500, 700)))
        A_v17 = np.array(pool.map(_run_aug_v17, range(500, 700)))

    # ------------------------------------------------------------------
    # Build 2x2 publication figure
    # ------------------------------------------------------------------
    fig, axes = plt.subplots(2, 2, figsize=(15.2, 10.6), dpi=200)
    plt.subplots_adjust(hspace=0.33, wspace=0.22)
    axA, axB, axC, axD = axes.ravel()

    # --- Panel A: Emergent Macro Ladder (2016-2030) ---
    q10_s, q50_s, q90_s = np.percentile(P_syn, [10, 50, 90], axis=0)
    q50_v = np.percentile(P_v17, 50, axis=0)
    axA.fill_between(dt_daily, q10_s, q90_s, color="#2563eb", alpha=0.18, label="SYNONT 10–90% corridor")
    axA.plot(dt_daily, q50_s, color="#1d4ed8", lw=2.1, label="SYNONT median (zero S2F)")
    axA.plot(dt_daily, eq_v17, color="#15803d", lw=1.4, ls="--", alpha=0.85, label="v17 postulated S2F eq.")
    axA.plot(dt_daily, q50_v, color="#64748b", lw=1.3, ls="-.", alpha=0.85, label="v17 median (ODE)")
    dt_r_d = [datetime.fromtimestamp(int(x), timezone.utc) for x in t_real[::24]]
    axA.plot(dt_r_d, p_real[::24], color="#111827", lw=1.8, label="Real BTCUSDT (2017–2026)")
    for hdt, lbl in [
        (datetime(2020, 5, 11, tzinfo=timezone.utc), "H3"),
        (datetime(2024, 4, 20, tzinfo=timezone.utc), "H4"),
        (datetime(2028, 4, 17, tzinfo=timezone.utc), "H5"),
    ]:
        axA.axvline(hdt, color="#7c3aed", ls=":", lw=1.0, alpha=0.7)
        axA.text(hdt + timedelta(days=35), 750, lbl, color="#6d28d9", fontsize=8, fontweight="bold")
    axA.set_yscale("log")
    axA.set_ylim(500, 1.5e6)
    axA.yaxis.set_major_formatter(mticker.FuncFormatter(fmt_usd))
    axA.yaxis.set_minor_formatter(mticker.NullFormatter())
    axA.xaxis.set_major_locator(mdates.YearLocator(2))
    axA.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    axA.set_ylabel("BTC Price (USD, log scale)", fontsize=9.5)
    axA.set_title("A. Emergent Macro Ratchet Ladder (2016–2030, Zero S2F Target)", fontsize=10.5, fontweight="bold")
    axA.grid(True, which="both", ls=":", alpha=0.35)
    axA.legend(loc="upper left", fontsize=7.6, framealpha=0.92)

    # --- Panel B: Multi-Horizon VR & Volatility Clustering ACF(|r|) ---
    x_vr = np.arange(5)
    vr_labels = ["VR 6h", "VR 24h", "VR 72h", "VR 1w", "VR 1mo"]
    syn_vr = np.array([s["vr"] for s in S_syn])
    v17_vr = np.array([s["vr"] for s in S_v17])
    axB.fill_between(x_vr, np.percentile(syn_vr, 10, axis=0), np.percentile(syn_vr, 90, axis=0),
                     color="#2563eb", alpha=0.18, label="SYNONT 10–90% band")
    axB.plot(x_vr, np.median(syn_vr, axis=0), "o-", color="#1d4ed8", lw=2.0, label="SYNONT median")
    axB.plot(x_vr, np.median(v17_vr, axis=0), "s--", color="#64748b", lw=1.6, label="F4 v17 median")
    axB.plot(x_vr, S_real["vr"], "D-", color="#dc2626", lw=2.2, ms=6, label="Real BTCUSDT")
    axB.axhline(1.0, color="#94a3b8", ls=":", lw=1.0)
    axB.set_xticks(x_vr)
    axB.set_xticklabels(vr_labels, fontsize=9)
    axB.set_ylim(0.65, 1.25)
    axB.set_ylabel("Variance Ratio VR(τ)", fontsize=9.5)
    # Inset text box with ACF(|r|) & Kurtosis comparison
    acf_s = np.median([s["acf"] for s in S_syn], axis=0)
    acf_v = np.median([s["acf"] for s in S_v17], axis=0)
    k_s = np.median([s["kurt"] for s in S_syn], axis=0)
    k_v = np.median([s["kurt"] for s in S_v17], axis=0)
    box_txt = (
        f"ACF(|r|) 24h / 1w:\n"
        f"  Real  : {S_real['acf'][0]:.3f} / {S_real['acf'][1]:.3f}\n"
        f"  SYNONT: {acf_s[0]:.3f} / {acf_s[1]:.3f}\n"
        f"  F4 v17: {acf_v[0]:.3f} / {acf_v[1]:.3f}\n"
        f"Kurtosis 1h / 24h / 1w:\n"
        f"  Real  : {S_real['kurt'][0]:.1f} / {S_real['kurt'][1]:.1f} / {S_real['kurt'][2]:.1f}\n"
        f"  SYNONT: {k_s[0]:.1f} / {k_s[1]:.1f} / {k_s[2]:.1f}\n"
        f"  F4 v17: {k_v[0]:.1f} / {k_v[1]:.1f} / {k_v[2]:.1f}"
    )
    axB.text(0.03, 0.96, box_txt, transform=axB.transAxes, va="top", ha="left",
             fontsize=7.6, family="monospace",
             bbox=dict(boxstyle="round,pad=0.32", fc="white", ec="#cbd5e1", alpha=0.94))
    axB.set_title("B. Multi-Horizon VR, Volatility Clustering & Tail Kurtosis", fontsize=10.5, fontweight="bold")
    axB.grid(True, ls=":", alpha=0.35)
    axB.legend(loc="lower right", fontsize=7.8, framealpha=0.92)

    # --- Panel C: Yearly 30d Drawdown Distribution (Crash vs Calm Years) ---
    cats = ["Calmest Yr\n(Min 30d DD)", "Median Yr\n(Med 30d DD)", "Crash Yr\n(Max 30d DD)", "Crash−Calm\nSpread"]
    xc = np.arange(4)
    w = 0.25
    real_c = [S_real["dd_min"], S_real["dd_med"], S_real["dd_max"], S_real["dd_spread"]]
    syn_c = [[s["dd_min"], s["dd_med"], s["dd_max"], s["dd_spread"]] for s in S_syn]
    v17_c = [[s["dd_min"], s["dd_med"], s["dd_max"], s["dd_spread"]] for s in S_v17]
    syn_med = np.median(syn_c, axis=0)
    syn_lo = syn_med - np.percentile(syn_c, 10, axis=0)
    syn_hi = np.percentile(syn_c, 90, axis=0) - syn_med
    v17_med = np.median(v17_c, axis=0)

    axC.bar(xc - w, real_c, width=w, color="#dc2626", alpha=0.88, label="Real BTC (2018–26)")
    axC.bar(xc, syn_med, width=w, color="#2563eb", alpha=0.88, label="SYNONT med (10–90% bar)")
    axC.errorbar(xc, syn_med, yerr=[syn_lo, syn_hi], fmt="none", ecolor="#1e3a8a", elinewidth=1.4, capsize=4)
    axC.bar(xc + w, v17_med, width=w, color="#64748b", alpha=0.80, label="F4 v17 med")
    axC.set_xticks(xc)
    axC.set_xticklabels(cats, fontsize=8.8)
    axC.set_ylabel("30-Day Max Drawdown (%)", fontsize=9.5)
    axC.set_ylim(0, 88)
    axC.set_title("C. Yearly Crash-vs-Calm 30d Drawdown Spread (Zero Bolted Cascades)", fontsize=10.5, fontweight="bold")
    axC.grid(True, axis="y", ls=":", alpha=0.35)
    axC.legend(loc="upper left", fontsize=8.0, framealpha=0.92)

    # --- Panel D: Aug 22 -> Dec 20, 2026 Causal Hindcast (SYNONT vs v17 vs Real) ---
    dt_aug = [datetime.fromtimestamp(int(t_cut + k * 6 * 3600), timezone.utc) for k in range(A_syn.shape[1])]
    q05_as, q10_as, q50_as, q90_as = np.percentile(A_syn, [5, 10, 50, 90], axis=0)
    q05_av, q50_av = np.percentile(A_v17, [5, 50], axis=0)
    p_end_syn = 100.0 * np.mean(A_syn[:, -1] <= p_post[-1])
    p_end_v17 = 100.0 * np.mean(A_v17[:, -1] <= p_post[-1])
    p_min_syn = 100.0 * np.mean(A_syn.min(axis=1) <= p_post.min())

    axD.fill_between(dt_aug, q05_as, q90_as, color="#2563eb", alpha=0.14, label="SYNONT 5–90% shadow")
    axD.fill_between(dt_aug, q10_as, q90_as, color="#2563eb", alpha=0.18, label="SYNONT 10–90% shadow")
    axD.plot(dt_aug, q50_as, color="#1d4ed8", lw=2.0, label="SYNONT median")
    axD.plot(dt_aug, q05_av, color="#64748b", lw=1.5, ls="--", label="F4 v17 p05 floor (tethered)")
    axD.plot(dt_aug, q50_av, color="#64748b", lw=1.2, ls=":", alpha=0.8, label="F4 v17 median")
    dt_post_d = [datetime.fromtimestamp(int(x), timezone.utc) for x in t_post[::6]]
    axD.plot(dt_post_d, p_post[::6], color="#dc2626", lw=2.2, label="Real BTCUSDT (Aug 22 – Dec 22)")
    axD.set_yscale("log")
    axD.set_ylim(2.8e4, 1.35e5)
    axD.yaxis.set_major_formatter(mticker.FuncFormatter(fmt_usd))
    axD.yaxis.set_minor_formatter(mticker.NullFormatter())
    axD.set_yticks([30000, 40000, 50000, 65000, 85000, 110000])
    axD.xaxis.set_major_locator(mdates.MonthLocator(interval=1))
    axD.xaxis.set_major_formatter(mdates.DateFormatter("%b '%y"))
    axD.set_ylabel("BTC Price (USD, log scale)", fontsize=9.5)
    axD.text(
        0.03, 0.05,
        f"Dec 22 realized (${p_post[-1]/1e3:.1f}k):\n"
        f"  SYNONT rank: {p_end_syn:.1f}th pct (4m-min {p_min_syn:.1f}th)\n"
        f"  F4 v17 rank: {p_end_v17:.1f}th pct (tether snapback)",
        transform=axD.transAxes, va="bottom", ha="left", fontsize=7.8, fontweight="bold",
        color="#1e293b", bbox=dict(boxstyle="round,pad=0.28", fc="white", ec="#93c5fd", alpha=0.94),
    )
    axD.set_title("D. Out-of-Sample Hindcast from Aug 22, 2026 ($78.4k) vs. Realized Crash", fontsize=10.5, fontweight="bold")
    axD.grid(True, which="both", ls=":", alpha=0.35)
    axD.legend(loc="upper left", fontsize=7.4, framealpha=0.92)

    fig.suptitle(
        "Strict SYNONT Discrete Protected-Route Corridor vs. Phenomenological F4 v17 & Real BTCUSDT\n"
        "Zero ODEs · Zero S2F Equilibrium Staircase · Zero GARCH / Inverse-Gamma · Zero Bolted Cascade/Squeeze Switches",
        fontsize=12.0, fontweight="bold", y=0.985,
    )

    for ext in ("png", "pdf"):
        out = PLOTS / f"fig15_synont_discrete_corridor.{ext}"
        fig.savefig(out, bbox_inches="tight", dpi=200)
        print(f"Saved {out}")
    plt.close(fig)


if __name__ == "__main__":
    main()
