"""
Generates Figure 12 (fig12_deleveraging_cascades_and_retraces.png / .pdf)
and data/deleveraging_cascade_audit.csv comparing Real BTC (2017-08..2026-12-10)
against F4 (enable_deleveraging_cascade=True vs False).
"""
import os
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

BASE_DIR = "/home/michwill/btc_f4_oscillator_simulator"
PLOTS_DIR = os.path.join(BASE_DIR, "plots")
DATA_DIR = os.path.join(BASE_DIR, "data")
sys.path.insert(0, BASE_DIR)
from f4_oscillator_generator import F4StepOscillatorGenerator, F4OscillatorConfig

plt.rcParams["font.size"] = 9.5
plt.rcParams["axes.labelsize"] = 10.0
plt.rcParams["axes.titlesize"] = 10.5

# Load continuous Real BTC 2017-08 .. 2026-12-10
btc_path = "/home/michwill/.gemini/antigravity-cli/brain/8292a9a2-1afd-4be4-b6c0-0d3e63ee3325/scratch/btc_1h_2017_20261210.parquet"
df_real = pd.read_parquet(btc_path)
lp_real = np.log(df_real["close"].values)

def crash_stats(lp):
    r1 = np.diff(lp)
    n = len(lp)
    yrs = n / 8766.0
    r24 = lp[24:] - lp[:-24]
    r72 = lp[72:] - lp[:-72]
    r96 = lp[96:] - lp[:-96]
    idx72 = int(np.argmin(r72))
    w72 = float(r72[idx72])
    rv72 = float(np.sum(r1[idx72:idx72+72] ** 2))
    vr72 = (w72 ** 2) / rv72 if rv72 > 0 else 0.0
    def count_ev(arr, thresh):
        order = np.argsort(arr)
        used = np.zeros(len(arr), dtype=bool)
        evs = []
        for idx in order:
            if arr[idx] > thresh: break
            if used[idx]: continue
            evs.append(idx)
            used[max(0, idx - 336):min(len(arr), idx + 336)] = True
        return evs
    ev22 = count_ev(r96, -0.22)
    ev30 = count_ev(r96, -0.30)
    retraces = []
    for idx in ev22:
        tr = idx + 96
        if tr + 120 < n:
            b = np.max(lp[tr:tr+121]) - lp[tr]
            retraces.append(b / abs(r96[idx]) * 100.0)
    return {
        "w24_pct": (np.exp(float(np.min(r24))) - 1) * 100.0,
        "w72_pct": (np.exp(w72) - 1) * 100.0,
        "w72_log": w72,
        "w72_vr": vr72,
        "casc22_yr": len(ev22) / yrs,
        "casc30_yr": len(ev30) / yrs,
        "med_retrace5d": float(np.median(retraces)) if retraces else np.nan,
        "all_retraces5d": retraces,
    }

# 1. Real BTC Dec 1-10, 2026 normalized curve (anchored at Dec 1 10:00 peak = 1.00)
dec = df_real[df_real["dt"] >= "2026-12-01 10:00:00+00:00"].reset_index(drop=True)
dec_rel = dec["close"].values / dec["close"].values[0]
dec_hrs = np.arange(len(dec_rel))

# 2. Run 100 Epoch-2 paths (F4 ON vs F4 OFF)
gen_on = F4StepOscillatorGenerator(F4OscillatorConfig(enable_deleveraging_cascade=True, enable_squeeze_cascade=True))
gen_off = F4StepOscillatorGenerator(F4OscillatorConfig(enable_deleveraging_cascade=False, enable_squeeze_cascade=False))

ep2_on_w72, ep2_off_w72 = [], []
sim_sample_curves = []
sim_retraces = []
for s in range(100):
    r_on = gen_on.generate(n_steps=35064, initial_price=64000.0, hours_into_cycle=2*35064.0, seed=5000 + s)
    lp_on = np.log(r_on["prices"])
    ep2_on_w72.append((np.exp(np.min(lp_on[72:] - lp_on[:-72])) - 1) * 100.0)
    ph = r_on["cascade_phase"]
    starts = np.where((ph[1:] == 1) & (ph[:-1] == 0))[0] + 1
    for st in starts:
        ends = np.where(ph[st:] != 1)[0]
        if len(ends) == 0: continue
        tr = st + int(ends[0])
        if tr + 168 < len(lp_on) and st >= 24:
            drop = lp_on[st - 1] - lp_on[tr]
            if drop > 0.05:
                pk5 = np.max(lp_on[tr:tr+121]) - lp_on[tr]
                sim_retraces.append(pk5 / drop * 100.0)
            if len(sim_sample_curves) < 6 and (-0.45 <= (lp_on[tr] - lp_on[st - 1]) <= -0.25) and (st + len(dec_rel) < len(lp_on)):
                seg = np.exp(lp_on[st - 1 : st - 1 + len(dec_rel)] - lp_on[st - 1])
                sim_sample_curves.append(seg)

    r_off = gen_off.generate(n_steps=35064, initial_price=64000.0, hours_into_cycle=2*35064.0, seed=5000 + s)
    lp_off = np.log(r_off["prices"])
    ep2_off_w72.append((np.exp(np.min(lp_off[72:] - lp_off[:-72])) - 1) * 100.0)

# 3. All-epochs comparison table (30 paths each) & save CSV
eras = [
    ("Ep0 (2017–20)", "2017-08-17", "2020-05-11", 9700.0),
    ("Ep1 (2020–24)", "2020-05-11", "2024-04-20", 35064.0),
    ("Ep2 (2024–26)", "2024-04-20", "2026-12-10", 70128.0),
    ("Full (2017–26)", "2017-08-17", "2026-12-10", 9700.0),
]
audit_csv = os.path.join(DATA_DIR, "deleveraging_cascade_audit.csv")
real_all_retraces = crash_stats(lp_real)["all_retraces5d"]
if False:
    df_audit = pd.read_csv(audit_csv)
else:
    audit_rows = []
    for name, d0, d1, h0 in eras:
        sub = df_real[(df_real["dt"] >= d0) & (df_real["dt"] <= d1)]
        lp_r = np.log(sub["close"].values)
        rs = crash_stats(lp_r)
        n_h = len(lp_r) - 1
        on_s, off_s = [], []
        for s in range(30):
            r1 = gen_on.generate(n_steps=n_h, initial_price=float(sub["close"].iloc[0]), hours_into_cycle=h0, seed=300 + s)
            on_s.append(crash_stats(np.log(r1["prices"])))
            r0 = gen_off.generate(n_steps=n_h, initial_price=float(sub["close"].iloc[0]), hours_into_cycle=h0, seed=300 + s)
            off_s.append(crash_stats(np.log(r0["prices"])))
        df_on, df_off = pd.DataFrame(on_s), pd.DataFrame(off_s)
        audit_rows.append({
            "Window": name,
            "Real_w72_pct": rs["w72_pct"],
            "Real_casc20_yr": rs["casc22_yr"],
            "Real_casc26_yr": rs["casc30_yr"],
            "Real_ret5d_pct": rs["med_retrace5d"],
            "F4_ON_w72_med": df_on["w72_pct"].median(),
            "F4_ON_w72_p10": df_on["w72_pct"].quantile(0.1),
            "F4_ON_w72_p90": df_on["w72_pct"].quantile(0.9),
            "F4_ON_casc20_yr": df_on["casc22_yr"].median(),
            "F4_ON_casc26_yr": df_on["casc30_yr"].median(),
            "F4_ON_ret5d_pct": df_on["med_retrace5d"].median(),
            "F4_OFF_w72_med": df_off["w72_pct"].median(),
            "F4_OFF_w72_p10": df_off["w72_pct"].quantile(0.1),
            "F4_OFF_casc20_yr": df_off["casc22_yr"].median(),
        })
    df_audit = pd.DataFrame(audit_rows)
    df_audit.to_csv(audit_csv, index=False)

# 4. Plot 4-panel Figure 12
fig, axes = plt.subplots(2, 2, figsize=(13.5, 8.8), dpi=220)

# Panel A: Dec 1-10, 2026 drop + 50% bounce vs F4 simulated cascades
ax = axes[0, 0]
for k, seg in enumerate(sim_sample_curves):
    ax.plot(dec_hrs / 24.0, (seg - 1.0) * 100.0, color="#1565C0", alpha=0.42, linewidth=1.3,
            label="F4 Simulated Cascades (Epoch 2)" if k == 0 else None)
ax.plot(dec_hrs / 24.0, (dec_rel - 1.0) * 100.0, color="#E65100", linewidth=2.4, label="Real BTC (Dec 1–10, 2026: -32.6% → +23.2%)")
ax.axhline(-36.61, color="#6A1B9A", linestyle="--", linewidth=1.0, alpha=0.75, label=r"$-b = -36.6\%$ Treatise Attractor")
ax.axhline(-18.3, color="#2E7D32", linestyle=":", linewidth=1.1, alpha=0.8, label=r"50% Retracement Midpoint ($d^*\,\mathrm{mod}\,1 = 1/2$)")
ax.set_title("(A) Dec 2026 Fast Waterfall & Partial Recovery vs. F4 Cascades")
ax.set_xlabel("Days from Cascade Peak")
ax.set_ylabel("Cumulative Price Change (%)")
ax.grid(alpha=0.25)
ax.legend(fontsize=7.8, loc="lower right")

# Panel B: Epoch-2 Worst 72h Drop Distribution (100 4-year paths = 400 sim-years)
ax = axes[0, 1]
bins = np.linspace(-60, -10, 26)
ep2_off_arr = np.array(ep2_off_w72)
ep2_on_arr = np.array(ep2_on_w72)
dec_hit_on = float(np.mean(ep2_on_arr <= -31.15) * 100.0)
dec_hit_off = float(np.mean(ep2_off_arr <= -31.15) * 100.0)
mar_hit_on = float(np.mean(ep2_on_arr <= -45.0) * 100.0)
mar_hit_off = float(np.mean(ep2_off_arr <= -45.0) * 100.0)
ax.hist(ep2_off_arr, bins=bins, alpha=0.55, color="#90A4AE", edgecolor="#455A64",
        label=f"F4 Baseline (OFF): med {np.median(ep2_off_arr):.1f}%")
ax.hist(ep2_on_arr, bins=bins, alpha=0.65, color="#1976D2", edgecolor="#0D47A1",
        label=f"F4 Updated (ON): med {np.median(ep2_on_arr):.1f}%, p01 {np.percentile(ep2_on_arr, 1):.1f}%")
ax.axvline(-31.15, color="#E65100", linewidth=2.2, linestyle="--",
           label=f"Dec 2026 Real (-31.2%/72h; hit: {dec_hit_on:.0f}% vs {dec_hit_off:.0f}%)")
ax.axvline(-47.7, color="#B71C1C", linewidth=2.0, linestyle=":",
           label=f"Mar 2020 Real (-47.7%/72h; hit: {mar_hit_on:.0f}% vs {mar_hit_off:.0f}%)")
print(f"Epoch-2 100x4y summary: OFF med={np.median(ep2_off_arr):.1f}% p10={np.percentile(ep2_off_arr,10):.1f}% | ON med={np.median(ep2_on_arr):.1f}% p10={np.percentile(ep2_on_arr,10):.1f}% p90={np.percentile(ep2_on_arr,90):.1f}% p01={np.percentile(ep2_on_arr,1):.1f}% min={np.min(ep2_on_arr):.1f}% | Dec26={dec_hit_on:.0f}%/{dec_hit_off:.0f}% Mar20={mar_hit_on:.0f}%/{mar_hit_off:.0f}% | retrace med={np.median(sim_retraces):.1f}%")
ax.set_title("(B) Epoch-2 Worst 72h Drop Across 100 Four-Year Paths")
ax.set_xlabel("Worst 72-Hour Percentage Drop (%)")
ax.set_ylabel("Number of 4-Year Paths (out of 100)")
ax.grid(alpha=0.25)
ax.legend(fontsize=7.6, loc="upper left")

# Panel C: All-Epochs Worst 72h Drop [p10, p90] vs Real BTC
ax = axes[1, 0]
x = np.arange(len(df_audit))
w = 0.28
ax.bar(x - w, -df_audit["Real_w72_pct"], width=w, color="#E65100", alpha=0.85, label="Real BTC Worst 72h")
ax.bar(x, -df_audit["F4_OFF_w72_med"], width=w, color="#90A4AE", alpha=0.85, label="F4 Baseline (med)")
y_on = -df_audit["F4_ON_w72_med"].values
y_err_lo = y_on - (-df_audit["F4_ON_w72_p90"].values)
y_err_hi = (-df_audit["F4_ON_w72_p10"].values) - y_on
ax.bar(x + w, y_on, width=w, color="#1976D2", alpha=0.85, label="F4 Updated (med & [p10, p90])")
ax.errorbar(x + w, y_on, yerr=[np.maximum(0, y_err_lo), np.maximum(0, y_err_hi)], fmt="none", ecolor="#0D47A1", capsize=4, linewidth=1.4)
ax.set_xticks(x)
ax.set_xticklabels(df_audit["Window"])
ax.set_title("(C) All-Epochs Worst 72h Crash Coverage (Epoch-0 Cap Fixed)")
ax.set_ylabel("Magnitude of Worst 72h Drop (%)")
ax.set_ylim(0, 66)
ax.grid(axis="y", alpha=0.25)
ax.legend(fontsize=7.8, loc="upper right")

# Panel D: Post-Cascade 5-Day Peak Log Retracement Distribution vs F4 Attractors
ax = axes[1, 1]
rbins = np.linspace(0, 115, 24)
ax.hist(sim_retraces, bins=rbins, density=True, alpha=0.60, color="#1976D2", edgecolor="#0D47A1",
        label=f"F4 Cascades (n={len(sim_retraces)}, med={np.median(sim_retraces):.1f}%)")
ax.hist(real_all_retraces, bins=rbins, density=True, alpha=0.50, color="#E65100", edgecolor="#BF360C",
        label=f"Real BTC 2017–26 (n={len(real_all_retraces)}, med={np.median(real_all_retraces):.1f}%)")
for val, lbl, col in [(26.78, "x* 26.8%", "#455A64"), (36.61, "b 36.6%", "#6A1B9A"), (50.0, "1/2 50%", "#2E7D32"), (63.39, "1-b 63.4%", "#00838F")]:
    ax.axvline(val, color=col, linestyle="--", linewidth=1.2, alpha=0.85)
    ax.text(val + 1.0, ax.get_ylim()[1] * 0.90, lbl, rotation=90, fontsize=7.3, color=col, va="top", fontweight="bold")
ax.set_title("(D) 5-Day Peak Log Retracement vs. F4 Zero-Balance Attractors")
ax.set_xlabel("5-Day Peak Log Retracement of Crash Drop (%)")
ax.set_ylabel("Density")
ax.grid(alpha=0.25)
ax.legend(fontsize=7.8, loc="upper right")

plt.tight_layout()
fig.savefig(os.path.join(PLOTS_DIR, "fig12_deleveraging_cascades_and_retraces.png"), dpi=220)
fig.savefig(os.path.join(PLOTS_DIR, "fig12_deleveraging_cascades_and_retraces.pdf"))
plt.close(fig)
print("Saved fig12_deleveraging_cascades_and_retraces.{png,pdf} and data/deleveraging_cascade_audit.csv")
print(df_audit.to_string(index=False))
