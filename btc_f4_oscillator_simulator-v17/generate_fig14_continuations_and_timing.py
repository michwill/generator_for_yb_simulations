"""
Generate Figure 14: v17 History-Conditioned Continuation Fans (H2 2020 Run-Up & Dec 5 2026
Post-Climax Rebound) and Epoch-Invariant Halving Cycle Timing (2016 / 2020 / 2024).

Outputs:
  - plots/fig14_continuations_and_cycle_timing.png
  - plots/fig14_continuations_and_cycle_timing.pdf
"""
import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np

from f4_oscillator_generator import F4StepOscillatorGenerator, F4OscillatorConfig, HALVING2_UTC

ROOT = Path(__file__).resolve().parent
PLOTS = ROOT / "plots"
YB_DATA = Path("/home/michwill/yb_checks/data")


def load_real_hourly():
    px = {}
    for f in sorted(YB_DATA.glob("btc_1h_binance_*.csv")):
        with open(f) as fh:
            for r in csv.DictReader(fh):
                px.setdefault(int(r["t_unix"]), float(r["price_at_hour"]))
    t = np.array(sorted(px), dtype=np.int64)
    p = np.array([px[k] for k in t], dtype=np.float64)
    full = np.arange(t[0], t[-1] + 1, 3600, dtype=np.int64)
    idx = np.searchsorted(t, full, side="right") - 1
    return full, p[idx]


def main():
    t_all, p_all = load_real_hourly()
    gen = F4StepOscillatorGenerator(F4OscillatorConfig())

    # ------------------------------------------------------------------
    # Panel A: H2 2020 Continuation Fan from 2020-06-24 00:00 UTC (500 paths)
    # ------------------------------------------------------------------
    cut20 = int(datetime(2020, 6, 24, 0, 0, tzinfo=timezone.utc).timestamp())
    end20 = int(datetime(2020, 12, 31, 23, 0, tzinfo=timezone.utc).timestamp())
    i20 = int(np.where(t_all == cut20)[0][0])
    H20 = (end20 - cut20) // 3600
    hist20 = p_all[: i20 + 1]
    real20_fut = p_all[i20 : i20 + H20 + 1]
    st20 = gen.infer_state_from_history(hist20, history_end_utc="2020-06-24T00:00:00Z")
    c20 = gen.generate_continuations(
        hist20, n_steps=H20, n_paths=500, history_end_utc="2020-06-24T00:00:00Z",
        base_seed=1, initial_state=st20, return_stitched=False,
    )
    P20 = c20["continuation_prices"]
    jul1_off = (int(datetime(2020, 7, 1, 0, 0, tzinfo=timezone.utc).timestamp()) - cut20) // 3600
    dec31_off = (int(datetime(2020, 12, 31, 0, 0, tzinfo=timezone.utc).timestamp()) - cut20) // 3600
    mult20_real = real20_fut[dec31_off] / real20_fut[jul1_off]
    mult20_fan = P20[:, dec31_off] / P20[:, jul1_off]
    p_ge_real20 = 100.0 * float(np.mean(mult20_fan >= mult20_real))
    med20 = float(np.median(mult20_fan))
    p90_20 = float(np.percentile(mult20_fan, 90))

    # ------------------------------------------------------------------
    # Panel B: Dec 5 2026 Post-Crash Continuation Fan (500 paths)
    # ------------------------------------------------------------------
    cut26 = int(datetime(2026, 12, 5, 20, 0, tzinfo=timezone.utc).timestamp())
    i26 = int(np.where(t_all == cut26)[0][0])
    H26 = len(p_all) - 1 - i26
    hist26 = p_all[: i26 + 1]
    real26_fut = p_all[i26:]
    st26 = gen.infer_state_from_history(hist26, history_end_utc="2026-12-05T20:00:00Z")
    c26 = gen.generate_continuations(
        hist26, n_steps=H26 + 168, n_paths=500, history_end_utc="2026-12-05T20:00:00Z",
        base_seed=1, initial_state=st26, return_stitched=False,
    )
    P26 = c26["continuation_prices"]
    pct26 = np.array([np.mean(P26[:, j] < real26_fut[j]) for j in range(1, H26 + 1)])

    # ------------------------------------------------------------------
    # Plot 3-panel publication figure
    # ------------------------------------------------------------------
    fig = plt.figure(figsize=(15.5, 9.6), dpi=200)
    gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 1.0], hspace=0.34, wspace=0.22)

    # --- Panel A: H2 2020 Run-Up Fan ---
    axA = fig.add_subplot(gs[0, 0])
    pre20_h = 90 * 24
    dt_pre20 = [datetime.fromtimestamp(int(x), timezone.utc) for x in t_all[i20 - pre20_h : i20 + 1]]
    dt_fut20 = [datetime.fromtimestamp(int(cut20 + 3600 * j), timezone.utc) for j in range(H20 + 1)]
    q20 = np.percentile(P20, [1, 5, 25, 50, 75, 95, 99], axis=0)

    axA.fill_between(dt_fut20, q20[0], q20[6], color="#3b82f6", alpha=0.10, label="v17 1-99%")
    axA.fill_between(dt_fut20, q20[1], q20[5], color="#3b82f6", alpha=0.18, label="v17 5-95%")
    axA.fill_between(dt_fut20, q20[2], q20[4], color="#2563eb", alpha=0.28, label="v17 25-75%")
    axA.plot(dt_fut20, q20[3], color="#1d4ed8", lw=2.0, label="v17 median")
    # Highlight 3 sample top-decile paths showing real-like stacked Q4 runs
    top_idx = np.argsort(mult20_fan)[::-1]
    for rank, k_p in enumerate([top_idx[15], top_idx[45], top_idx[90]]):
        axA.plot(dt_fut20, P20[k_p], color="#10b981", lw=0.85, alpha=0.55,
                 label="Sample upper-quartile v17 paths" if rank == 0 else None)
    axA.plot(dt_pre20, p_all[i20 - pre20_h : i20 + 1], color="#111827", lw=1.6, label="Real BTC (conditioning)")
    axA.plot(dt_fut20, real20_fut, color="#ea580c", lw=2.2, label="Real BTC H2 2020 (unseen)")
    axA.axvline(dt_fut20[0], color="#4b5563", ls="--", lw=1.1)
    axA.set_yscale("log")
    axA.set_title(
        f"A. H2 2020 Conditioned Fan (cut 2020-06-24, 500 paths)\n"
        f"Dec31/Jul1: Real {mult20_real:.2f}x | v17 med {med20:.2f}x, p90 {p90_20:.2f}x, P(>=real)={p_ge_real20:.1f}% (was 0.0% in v16)",
        fontsize=10.2, fontweight="bold",
    )
    axA.set_ylabel("BTC Price (USD, log scale)", fontsize=9.5)
    axA.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    axA.xaxis.set_major_formatter(mdates.DateFormatter("%b '%y"))
    axA.grid(True, which="both", ls=":", alpha=0.35)
    axA.legend(loc="upper left", fontsize=7.6, framealpha=0.90)

    # --- Panel B: Dec 5 2026 Post-Crash Fan ---
    axB = fig.add_subplot(gs[0, 1])
    pre26_h = 21 * 24
    dt_pre26 = [datetime.fromtimestamp(int(x), timezone.utc) for x in t_all[i26 - pre26_h : i26 + 1]]
    dt_fut26 = [datetime.fromtimestamp(int(cut26 + 3600 * j), timezone.utc) for j in range(H26 + 169)]
    dt_real26 = dt_fut26[: H26 + 1]
    q26 = np.percentile(P26, [1, 5, 25, 50, 75, 95, 99], axis=0)

    axB.fill_between(dt_fut26, q26[0], q26[6], color="#3b82f6", alpha=0.10, label="v17 1-99%")
    axB.fill_between(dt_fut26, q26[1], q26[5], color="#3b82f6", alpha=0.18, label="v17 5-95%")
    axB.fill_between(dt_fut26, q26[2], q26[4], color="#2563eb", alpha=0.28, label="v17 25-75%")
    axB.plot(dt_fut26, q26[3], color="#1d4ed8", lw=2.0, label="v17 median")
    axB.plot(dt_pre26, p_all[i26 - pre26_h : i26 + 1], color="#111827", lw=1.6, label="Real BTC (conditioning)")
    axB.plot(dt_real26, real26_fut, color="#ea580c", lw=2.2, label="Real BTC since cut (unseen)")
    axB.axvline(dt_fut26[0], color="#4b5563", ls="--", lw=1.1)
    axB.set_yscale("log")
    axB.set_title(
        f"B. Dec 5 2026 Post-Climax Fan (cut 2026-12-05 20:00 UTC, 500 paths)\n"
        f"Real {H26}h path: median pct {100*np.median(pct26):.0f}%, >95th: {100*np.mean(pct26>0.95):.0f}%, <5th: {100*np.mean(pct26<0.05):.0f}%",
        fontsize=10.2, fontweight="bold",
    )
    axB.set_ylabel("BTC Price (USD, log scale)", fontsize=9.5)
    axB.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    axB.grid(True, which="both", ls=":", alpha=0.35)
    axB.legend(loc="lower left", fontsize=7.6, framealpha=0.90)

    # --- Panel C: Cycle Timing Comparison Across All 3 Halving Cycles ---
    axC = fig.add_subplot(gs[1, :])
    cats = [
        "2016 Cycle\nTop",
        "2020 Cycle\nTop",
        "2024 Cycle\nTop",
        "2020 Cycle\nFirst 2x",
        "2020 Cycle\nSteepest 90d",
        "2018 Bear\nTop -> Bot",
        "2022 Bear\nTop -> Bot",
    ]
    real_v = [526, 548, 535, 190, 242, 363, 376]
    v16_v  = [674, 471, 367, 216, 345, 253, 234]
    v17_v  = [519, 542, 425, 197, 306, 389, 394]
    v17_lo = [458, 451, 306, 139, 222, 284, 276]
    v17_hi = [573, 614, 574, 270, 411, 508, 520]

    x = np.arange(len(cats))
    w = 0.25
    axC.bar(x - w, v16_v, width=w, color="#94a3b8", edgecolor="#475569", lw=0.8, label="v16 (182.6d unnormalized osc)")
    axC.bar(x, v17_v, width=w, color="#2563eb", edgecolor="#1e3a8a", lw=0.8, label="v17 median (epoch-invariant m=103 osc + markup stack)")
    axC.errorbar(
        x, v17_v,
        yerr=[np.array(v17_v) - np.array(v17_lo), np.array(v17_hi) - np.array(v17_v)],
        fmt="none", ecolor="#1e3a8a", elinewidth=1.4, capsize=4, label="v17 25-75% IQR (400 paths)",
    )
    axC.bar(x + w, real_v, width=w, color="#ea580c", edgecolor="#9a3412", lw=0.8, label="Real BTC (Binance)")
    for xi, rv, m17 in zip(x, real_v, v17_v):
        axC.text(xi + w, rv + 12, f"{rv}d", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#9a3412")
        axC.text(xi, v17_hi[xi] + 12, f"{m17}d", ha="center", va="bottom", fontsize=8.0, color="#1e3a8a")

    axC.set_xticks(x)
    axC.set_xticklabels(cats, fontsize=9.2)
    axC.set_ylabel("Days (after halving, or top -> bottom)", fontsize=9.5)
    axC.set_ylim(0, 760)
    axC.set_title(
        "C. Halving Cycle Timing Across All 3 Real Mainnet Halvings (400 full 2016-2026 paths): Real BTC vs. v16 vs. v17",
        fontsize=10.5, fontweight="bold",
    )
    axC.grid(True, axis="y", ls=":", alpha=0.40)
    axC.legend(loc="upper right", ncol=2, fontsize=8.2, framealpha=0.92)

    fig.suptitle(
        "F4 v17: History-Conditioned Continuation Fans & Epoch-Invariant Real-Halving Cycle Timing",
        fontsize=12.5, fontweight="bold", y=0.985,
    )
    for ext in ("png", "pdf"):
        out_p = PLOTS / f"fig14_continuations_and_cycle_timing.{ext}"
        fig.savefig(out_p, bbox_inches="tight", dpi=200)
    plt.close(fig)
    print(f"Saved fig14 to {PLOTS}/fig14_continuations_and_cycle_timing.png/.pdf")


if __name__ == "__main__":
    main()
