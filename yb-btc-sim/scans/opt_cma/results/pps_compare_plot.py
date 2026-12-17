"""Two picks on the real 2026 tape, side by side (user request, 2026-12-17): the price with each pick's price_scale,
pricePerShare and redemption value, and TRD, from their pps_trace.py traces (results/pps-trace/). Default: the
low-fee worst-25% pick g23c13 against the high-fee mixed-metric pick g40c11 on the real Pyth feed.

    python3 scans/opt_cma/results/pps_compare_plot.py [--feed real-pyth|real]
"""
import argparse
import datetime as dt
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
INK, INK2, GRID, PRICE = "#191919", "#666666", "#e4e3df", "#9aa0a6"
PICKS = [("minhold-w25-y2026-v14-f25w-live", "g23c13: worst 25%, 47 bp base fee, LevAMM fee 3.76%", "#f47230"),
         ("minhold-mix-y2026-v14-f25w-live", "g40c11: mixed metric, 127 bp base fee, LevAMM fee 1.17%", "#257de0")]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--feed", default="real-pyth", choices=["real-pyth", "real"])
    a = ap.parse_args()
    Z = [np.load(HERE / "pps-trace" / f"pps-{run}-chosen-y2026-{a.feed}.npz") for run, _, _ in PICKS]
    d = lambda z: [dt.datetime.fromtimestamp(x, dt.UTC) for x in z["c0_t"]]  # noqa: E731
    fig, ax = plt.subplots(3, 1, figsize=(13, 11), sharex=True, gridspec_kw={"height_ratios": [1.3, 1.4, 0.9]})
    feed = "the real Pyth feed" if a.feed == "real-pyth" else "Binance as the feed"
    ax[0].plot(d(Z[0]), Z[0]["c0_price"] / 1e3, color=PRICE, lw=1.3, label="BTC price")
    for z, (_, lab, col) in zip(Z, PICKS):
        ax[0].plot(d(z), z["c0_scale"] / 1e3, color=col, lw=1.8, label=f"price_scale, {lab.split(':')[0]}")
    ax[0].set_title(f"BTC price and each pick's price_scale, $k (real 2026 tape, {feed})", loc="left", fontsize=11,
                    color=INK)
    ax[0].legend(frameon=False, fontsize=9, loc="upper right", ncol=3)
    for z, (_, lab, col) in zip(Z, PICKS):
        who = lab.split(":")[0]
        ax[1].plot(d(z), z["c0_pps"], color=col, lw=2.0, label=f"{who} pricePerShare, end {z['c0_pps'][-1]:.4f}")
        ax[1].plot(d(z), z["c0_redeem"], color=col, lw=1.2, ls=(0, (3, 2)),
                   label=f"{who} redemption value, end {z['c0_redeem'][-1]:.4f}")
    ax[1].legend(frameon=False, fontsize=9.5, loc="upper left")
    ax[1].axhline(1, color=INK2, lw=0.8)
    ax[1].set_title("Per LT share in BTC (1 = the BTC deposited on 1 January): pricePerShare solid, redemption value "
                    "dashed", loc="left", fontsize=11, color=INK)
    for z, (_, lab, col) in zip(Z, PICKS):
        trd = (1 - z["c0_redeem"] / z["c0_pps"]) * 100
        ax[2].plot(d(z), trd, color=col, lw=1.6,
                   label=f"{lab.split(':')[0]}: peak {trd.max():.1f}%, {np.sum(trd > 2) / 24:.0f} days above 2%")
    live = (1 - Z[0]["c1_redeem"] / Z[0]["c1_pps"]) * 100
    ax[2].set_ylim(-0.5, 12)
    ax[2].axhline(0, color=INK2, lw=0.8)
    ax[2].set_title(f"Redemption discount (TRD), % (live, for reference: peak {live.max():.0f}% in December, off the "
                    "chart)", loc="left", fontsize=11, color=INK)
    ax[2].legend(frameon=False, fontsize=9.5, loc="upper left")
    ax[2].xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    for x in ax:
        x.grid(color=GRID, lw=0.7)
        x.tick_params(colors=INK2, labelsize=9)
        for s in ("top", "right"):
            x.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            x.spines[s].set_color(GRID)
    fig.suptitle("Low base fee (g23c13) against high base fee (g40c11): both trail rallies and follow falls; the "
                 "low-fee pick trails further and earns more", x=0.01, ha="left", fontsize=12.5, color=INK)
    fig.tight_layout()
    out = HERE / f"pps-compare-g23c13-g40c11-{a.feed}.png"
    fig.savefig(out, dpi=130)
    print(out)


if __name__ == "__main__":
    main()
