"""
Generates Figure 13 (fig13_short_squeezes_and_fast_moves.png / .pdf)
and data/fast_move_squeeze_audit.csv comparing Real BTC (2017-08..2026-12-05)
against F4 (Baseline, Down-Only, and Bidirectional Cascade + Calm-Compression Squeeze).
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

btc_path = "/home/michwill/.gemini/antigravity-cli/brain/8292a9a2-1afd-4be4-b6c0-0d3e63ee3325/scratch/btc_1h_2017_20261210.parquet"
df_real = pd.read_parquet(btc_path)
ts_all = pd.to_datetime(df_real["dt"], utc=True)
mask_1205 = ts_all <= pd.Timestamp("2026-12-05 23:00:00", tz="UTC")
ts_full = ts_all[mask_1205].reset_index(drop=True)
p_real_full = df_real["close"].to_numpy(dtype=np.float64)[mask_1205]

idx_2024 = int(np.searchsorted(ts_full, pd.Timestamp("2024-01-01 00:00:00", tz="UTC")))
idx_2026 = int(np.searchsorted(ts_full, pd.Timestamp("2026-01-01 00:00:00", tz="UTC")))
p_real_2426 = p_real_full[idx_2024:]
p_real_2026 = p_real_full[idx_2026:]

def count_events(p, horizon_h, thresh, direction="up", calm_month=False, cooldown_h=14*24):
    n = len(p)
    if n <= horizon_h:
        return []
    ret = p[horizon_h:] / p[:-horizon_h] - 1.0
    hits = np.where(ret >= thresh)[0] if direction == "up" else np.where(ret <= -thresh)[0]
    events = []
    last_t = -cooldown_h - 1
    for t in hits:
        if t - last_t < cooldown_h:
            continue
        if calm_month:
            if t < 720:
                continue
            win = p[t - 720 : t + 1]
            if np.max(win) / np.min(win) - 1.0 > 0.15:
                continue
        events.append((int(t), float(ret[t])))
        last_t = t
    return events

def real_row(name, p_full, start_idx):
    p = p_full[start_idx:]
    yrs = (len(p) - 1) / 8766.0
    ann_vol = float(np.std(np.diff(np.log(p))) * np.sqrt(8766.0) * 100.0)
    e6u = count_events(p, 6, 0.05, "up")
    e6d = count_events(p, 6, 0.05, "down")
    e72u = count_events(p, 72, 0.20, "up")
    e72uc = [e for e in count_events(p_full, 72, 0.20, "up", calm_month=True) if e[0] >= start_idx]
    e72d = count_events(p, 72, 0.20, "down")
    e72dc = [e for e in count_events(p_full, 72, 0.20, "down", calm_month=True) if e[0] >= start_idx]
    return {
        "Series": name,
        "AnnVol_pct": ann_vol,
        "r6h_up5_yr": len(e6u) / yrs,
        "r6h_up5_share": np.nan,
        "r6h_dn5_yr": len(e6d) / yrs,
        "r72h_up20_yr": len(e72u) / yrs,
        "r72h_up20_share": np.nan,
        "r72h_up20_calm_yr": len(e72uc) / yrs,
        "r72h_up20_calm_share": np.nan,
        "r72h_dn20_yr": len(e72d) / yrs,
        "r72h_dn20_share": np.nan,
        "r72h_dn20_calm_yr": len(e72dc) / yrs,
    }

# Real BTC upward 72h >= +20% VR72 and 7-day post-peak pullbacks
real_up_vrs = []
real_up_pullbacks = []
for t_e, _ in count_events(p_real_full, 72, 0.20, "up"):
    lr = np.diff(np.log(p_real_full[t_e:t_e+73]))
    real_up_vrs.append((np.log(p_real_full[t_e+72]/p_real_full[t_e])**2) / np.sum(lr**2))
    if t_e >= 720 and (p_real_full[t_e-720:t_e+1].max()/p_real_full[t_e-720:t_e+1].min() - 1.0) <= 0.35:
        pk_off = int(np.argmax(p_real_full[t_e:min(len(p_real_full), t_e+121)]))
        pk_p = p_real_full[t_e + pk_off]
        post = p_real_full[t_e+pk_off:min(len(p_real_full), t_e+pk_off+168)]
        if len(post) > 12 and pk_p > p_real_full[t_e]:
            real_up_pullbacks.append((pk_p - post.min()) / (pk_p - p_real_full[t_e]) * 100.0)

# Real Aug 18-28, 2026 curve (10 days = 241h)
idx_aug = int(np.searchsorted(ts_full, pd.Timestamp("2026-08-18 08:00:00", tz="UTC")))
aug_curve = (p_real_full[idx_aug:idx_aug+241] / p_real_full[idx_aug] - 1.0) * 100.0
aug_days = np.arange(len(aug_curve)) / 24.0

# Evaluate 400 paths on 2026-01-01 .. 2026-12-05 for 3 configs
h_2026_start = (pd.Timestamp("2026-01-01 00:00:00", tz="UTC") - pd.Timestamp("2016-07-09 16:46:00", tz="UTC")).total_seconds() / 3600.0
n_2026 = len(p_real_2026) - 1
p0_2026 = float(p_real_2026[0])
burn_in = 720
yrs_26 = n_2026 / 8766.0

def eval_2026(label, cfg, n_paths=400, collect_anatomy=False):
    gen = F4StepOscillatorGenerator(cfg)
    cols = {k: [] for k in ["6u", "6d", "72u", "72uc", "72d", "72dc", "vol"]}
    vrs, pullbacks, sample_curves = [], [], []
    for s in range(n_paths):
        out = gen.generate(n_steps=n_2026 + burn_in, initial_price=p0_2026, hours_into_cycle=h_2026_start - burn_in, seed=1000 + s)
        pf = out["prices"]
        p = pf[burn_in:]
        e6u = count_events(p, 6, 0.05, "up")
        e6d = count_events(p, 6, 0.05, "down")
        e72u = count_events(p, 72, 0.20, "up")
        e72d = count_events(p, 72, 0.20, "down")
        e72uc = [e for e in count_events(pf, 72, 0.20, "up", calm_month=True) if e[0] >= burn_in]
        e72dc = [e for e in count_events(pf, 72, 0.20, "down", calm_month=True) if e[0] >= burn_in]
        cols["6u"].append(len(e6u))
        cols["6d"].append(len(e6d))
        cols["72u"].append(len(e72u))
        cols["72uc"].append(len(e72uc))
        cols["72d"].append(len(e72d))
        cols["72dc"].append(len(e72dc))
        cols["vol"].append(np.std(np.diff(np.log(p))) * np.sqrt(8766.0) * 100.0)
        if collect_anatomy:
            for t_e, _ in e72u:
                t_g = t_e + burn_in
                lr = np.diff(np.log(pf[t_g:t_g+73]))
                vrs.append((np.log(pf[t_g+72]/pf[t_g])**2) / np.sum(lr**2))
            for t_e, _ in e72uc:
                pk_off = int(np.argmax(pf[t_e:min(len(pf), t_e+121)]))
                pk_p = pf[t_e + pk_off]
                post = pf[t_e+pk_off:min(len(pf), t_e+pk_off+168)]
                if len(post) > 12 and pk_p > pf[t_e]:
                    pullbacks.append((pk_p - post.min()) / (pk_p - pf[t_e]) * 100.0)
                if len(sample_curves) < 6 and t_e + 241 < len(pf):
                    seg = (pf[t_e:t_e+241] / pf[t_e] - 1.0) * 100.0
                    if 18.0 <= seg[72] <= 34.0:
                        sample_curves.append(seg)
    row = {
        "Series": label,
        "AnnVol_pct": float(np.mean(cols["vol"])),
        "r6h_up5_yr": float(np.mean(cols["6u"]) / yrs_26),
        "r6h_up5_share": float(np.mean(np.array(cols["6u"]) >= 1) * 100.0),
        "r6h_dn5_yr": float(np.mean(cols["6d"]) / yrs_26),
        "r72h_up20_yr": float(np.mean(cols["72u"]) / yrs_26),
        "r72h_up20_share": float(np.mean(np.array(cols["72u"]) >= 1) * 100.0),
        "r72h_up20_calm_yr": float(np.mean(cols["72uc"]) / yrs_26),
        "r72h_up20_calm_share": float(np.mean(np.array(cols["72uc"]) >= 1) * 100.0),
        "r72h_dn20_yr": float(np.mean(cols["72d"]) / yrs_26),
        "r72h_dn20_share": float(np.mean(np.array(cols["72d"]) >= 1) * 100.0),
        "r72h_dn20_calm_yr": float(np.mean(cols["72dc"]) / yrs_26),
    }
    return row, vrs, pullbacks, sample_curves

row_base26, vrs_base, _, _ = eval_2026(
    "F4 Baseline (OFF/OFF) 2026",
    F4OscillatorConfig(enable_deleveraging_cascade=False, enable_squeeze_cascade=False),
    n_paths=400,
    collect_anatomy=True,
)
row_down26, _, _, _ = eval_2026(
    "F4 Down-Only (ON/OFF) 2026",
    F4OscillatorConfig(enable_deleveraging_cascade=True, enable_squeeze_cascade=False, cascade_hazard_per_yr=0.50, cascade_drift_med=0.16),
    n_paths=400,
    collect_anatomy=False,
)
row_bidi26, vrs_bidi, pb_bidi, sample_curves = eval_2026(
    "F4 Bidirectional (ON/ON) 2026",
    F4OscillatorConfig(enable_deleveraging_cascade=True, enable_squeeze_cascade=True),
    n_paths=400,
    collect_anatomy=True,
)

# Also 40 full 2017-2026 paths for F4 Bidirectional
h_2017_start = (ts_full.iloc[0] - pd.Timestamp("2016-07-09 16:46:00", tz="UTC")).total_seconds() / 3600.0
n_full = len(p_real_full) - 1
yrs_full = n_full / 8766.0
yrs_2426 = (len(p_real_2426) - 1) / 8766.0
gen_bi = F4StepOscillatorGenerator(F4OscillatorConfig(enable_deleveraging_cascade=True, enable_squeeze_cascade=True))
f_full = {k: [] for k in ["6u", "6d", "72u", "72uc", "72d", "72dc", "vol"]}
f_2426 = {k: [] for k in ["6u", "6d", "72u", "72uc", "72d", "72dc", "vol"]}
for s in range(40):
    out = gen_bi.generate(n_steps=n_full + burn_in, initial_price=float(p_real_full[0]), hours_into_cycle=h_2017_start - burn_in, seed=2000 + s)
    pf = out["prices"]
    p = pf[burn_in:]
    p24 = p[idx_2024:]
    f_full["6u"].append(len(count_events(p, 6, 0.05, "up")))
    f_full["6d"].append(len(count_events(p, 6, 0.05, "down")))
    f_full["72u"].append(len(count_events(p, 72, 0.20, "up")))
    f_full["72uc"].append(len([e for e in count_events(pf, 72, 0.20, "up", calm_month=True) if e[0] >= burn_in]))
    f_full["72d"].append(len(count_events(p, 72, 0.20, "down")))
    f_full["72dc"].append(len([e for e in count_events(pf, 72, 0.20, "down", calm_month=True) if e[0] >= burn_in]))
    f_full["vol"].append(np.std(np.diff(np.log(p))) * np.sqrt(8766.0) * 100.0)

    f_2426["6u"].append(len(count_events(p24, 6, 0.05, "up")))
    f_2426["6d"].append(len(count_events(p24, 6, 0.05, "down")))
    f_2426["72u"].append(len(count_events(p24, 72, 0.20, "up")))
    f_2426["72uc"].append(len([e for e in count_events(pf, 72, 0.20, "up", calm_month=True) if e[0] >= burn_in + idx_2024]))
    f_2426["72d"].append(len(count_events(p24, 72, 0.20, "down")))
    f_2426["72dc"].append(len([e for e in count_events(pf, 72, 0.20, "down", calm_month=True) if e[0] >= burn_in + idx_2024]))
    f_2426["vol"].append(np.std(np.diff(np.log(p24))) * np.sqrt(8766.0) * 100.0)

def agg_row(label, d, yrs):
    return {
        "Series": label,
        "AnnVol_pct": float(np.mean(d["vol"])),
        "r6h_up5_yr": float(np.mean(d["6u"]) / yrs),
        "r6h_up5_share": np.nan,
        "r6h_dn5_yr": float(np.mean(d["6d"]) / yrs),
        "r72h_up20_yr": float(np.mean(d["72u"]) / yrs),
        "r72h_up20_share": np.nan,
        "r72h_up20_calm_yr": float(np.mean(d["72uc"]) / yrs),
        "r72h_up20_calm_share": np.nan,
        "r72h_dn20_yr": float(np.mean(d["72d"]) / yrs),
        "r72h_dn20_share": np.nan,
        "r72h_dn20_calm_yr": float(np.mean(d["72dc"]) / yrs),
    }

rows = [
    real_row("Real BTC 2017–26", p_real_full, 0),
    agg_row("F4 Bidirectional 2017–26 (40p)", f_full, yrs_full),
    real_row("Real BTC 2024–26", p_real_full, idx_2024),
    agg_row("F4 Bidirectional 2024–26 (40p)", f_2426, yrs_2426),
    real_row("Real BTC 2026", p_real_full, idx_2026),
    row_base26,
    row_down26,
    row_bidi26,
]
df_out = pd.DataFrame(rows)
csv_out = os.path.join(DATA_DIR, "fast_move_squeeze_audit.csv")
df_out.to_csv(csv_out, index=False)

# Plot 4-panel Figure 13
fig, axes = plt.subplots(2, 2, figsize=(13.5, 8.8), dpi=220)

# Panel A: Aug 18-28, 2026 Calm-Compression Short Squeeze vs F4 Simulated Calm Squeezes
ax = axes[0, 0]
for k, seg in enumerate(sample_curves):
    ax.plot(aug_days, seg, color="#1565C0", alpha=0.45, linewidth=1.35,
            label="F4 Calm-Compression Squeezes (Epoch 2)" if k == 0 else None)
ax.plot(aug_days, aug_curve, color="#2E7D32", linewidth=2.5,
        label="Real BTC (Aug 18–28, 2026: +23.3%/72h, VR=8.4, 6.9% prior 30d)")
ax.axhline(20.0, color="#6A1B9A", linestyle="--", linewidth=1.0, alpha=0.75, label="+20% Fast-Breakout Threshold")
ax.set_title("(A) Aug 2026 Calm-Month Short Squeeze vs. F4 Simulated Breakouts")
ax.set_xlabel("Days from Breakout Onset (after ≤15% 30-Day Range)")
ax.set_ylabel("Cumulative Price Change (%)")
ax.grid(alpha=0.25)
ax.legend(fontsize=7.6, loc="lower right")

# Panel B: 2024-26 / 2026 Fast-Move Rates (Events / Year)
ax = axes[0, 1]
labels_b = ["6h ≥ +5%", "72h ≥ +20%", "72h +20%\n(Calm 30d)", "72h ≤ −20%"]
x = np.arange(len(labels_b))
w = 0.20
r24 = df_out.loc[df_out["Series"] == "Real BTC 2024–26"].iloc[0]
r26 = df_out.loc[df_out["Series"] == "Real BTC 2026"].iloc[0]
v_r24 = [r24["r6h_up5_yr"], r24["r72h_up20_yr"], r24["r72h_up20_calm_yr"], r24["r72h_dn20_yr"]]
v_r26 = [r26["r6h_up5_yr"], r26["r72h_up20_yr"], r26["r72h_up20_calm_yr"], r26["r72h_dn20_yr"]]
v_old = [row_down26["r6h_up5_yr"], row_down26["r72h_up20_yr"], row_down26["r72h_up20_calm_yr"], row_down26["r72h_dn20_yr"]]
v_new = [row_bidi26["r6h_up5_yr"], row_bidi26["r72h_up20_yr"], row_bidi26["r72h_up20_calm_yr"], row_bidi26["r72h_dn20_yr"]]

ax.bar(x - 1.5*w, v_r24, width=w, color="#E65100", alpha=0.88, label="Real BTC 2024–26 (48% vol)")
ax.bar(x - 0.5*w, v_r26, width=w, color="#2E7D32", alpha=0.85, label="Real BTC 2026 (46% vol)")
ax.bar(x + 0.5*w, v_old, width=w, color="#90A4AE", alpha=0.85, label="F4 Prior Down-Only (400p)")
ax.bar(x + 1.5*w, v_new, width=w, color="#1976D2", alpha=0.90, label="F4 Bidirectional (400p)")
for xi, vo, vn in zip(x, v_old, v_new):
    ax.text(xi + 1.5*w, vn + 0.08, f"{vn:.2f}", ha="center", va="bottom", fontsize=7.2, color="#0D47A1", fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(labels_b)
ax.set_ylabel("Debounced Events per Year (14d Cooldown)")
ax.set_title("(B) Epoch-2 / 2026 Fast-Move Frequency Audit (400 Paths)")
ax.grid(axis="y", alpha=0.25)
ax.legend(fontsize=7.6, loc="upper right")

# Panel C: 72h Squeeze Directionality VR72 Distribution
ax = axes[1, 0]
bins_vr = np.linspace(0, 12, 25)
ax.hist(vrs_bidi, bins=bins_vr, density=True, alpha=0.60, color="#1976D2", edgecolor="#0D47A1",
        label=f"F4 Bidirectional 72h ≥ +20% (n={len(vrs_bidi)}, med={np.median(vrs_bidi):.2f})")
ax.hist(real_up_vrs, bins=bins_vr, density=True, alpha=0.50, color="#2E7D32", edgecolor="#1B5E20",
        label=f"Real BTC 2017–26 72h ≥ +20% (n={len(real_up_vrs)}, med={np.median(real_up_vrs):.2f})")
for val, lbl, col in [(4.47, "Apr19 (4.5)", "#6A1B9A"), (5.71, "Jan23 (5.7)", "#00838F"), (8.41, "Aug26 (8.4)", "#E65100")]:
    ax.axvline(val, color=col, linestyle="--", linewidth=1.2, alpha=0.85)
    ax.text(val + 0.12, ax.get_ylim()[1] * 0.90, lbl, rotation=90, fontsize=7.3, color=col, va="top", fontweight="bold")
ax.set_title("(C) 72-Hour Directionality VR(72h) of Fast +20% Rallies")
ax.set_xlabel("72-Hour Variance Ratio VR(72h) = (Net Move)² / Realized Variance")
ax.set_ylabel("Density")
ax.grid(alpha=0.25)
ax.legend(fontsize=7.6, loc="upper right")

# Panel D: Post-Squeeze 7-Day Peak Giveback (Shelf-Hold vs Down-Crash 53% Bounce)
ax = axes[1, 1]
bins_pb = np.linspace(0, 90, 19)
ax.hist(pb_bidi, bins=bins_pb, density=True, alpha=0.60, color="#1976D2", edgecolor="#0D47A1",
        label=f"F4 Calm Squeezes (n={len(pb_bidi)}, med={np.median(pb_bidi):.1f}%)")
ax.hist(real_up_pullbacks, bins=bins_pb, density=True, alpha=0.50, color="#2E7D32", edgecolor="#1B5E20",
        label=f"Real BTC Quiet-Base Rallies (n={len(real_up_pullbacks)}, med={np.median(real_up_pullbacks):.1f}%)")
ax.axvline(26.78, color="#455A64", linestyle="--", linewidth=1.2, label=r"$x_* = 26.8\%$ Giveback")
ax.axvline(53.1, color="#E65100", linestyle=":", linewidth=1.4, label="Down-Crash 5d Bounce Med (53.1%)")
ax.set_title("(D) Post-Squeeze 7-Day Giveback (Upward Shelf-Hold Asymmetry)")
ax.set_xlabel("7-Day Max Pullback Share of Breakout Gain (%)")
ax.set_ylabel("Density")
ax.grid(alpha=0.25)
ax.legend(fontsize=7.5, loc="upper right")

plt.tight_layout()
fig.savefig(os.path.join(PLOTS_DIR, "fig13_short_squeezes_and_fast_moves.png"), dpi=220)
fig.savefig(os.path.join(PLOTS_DIR, "fig13_short_squeezes_and_fast_moves.pdf"))
plt.close(fig)
print("Saved fig13_short_squeezes_and_fast_moves.{png,pdf} and data/fast_move_squeeze_audit.csv")
print(df_out.to_string(index=False))
print(f"F4 Bidirectional VR72 med={np.median(vrs_bidi):.2f}, Calm 7d pullback med={np.median(pb_bidi):.1f}%")
