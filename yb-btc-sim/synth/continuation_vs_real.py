"""The F4 v15.1 continuation fan from the real tape's end (2026-12-05 20:00 UTC) against what BTC actually did since
(user request, 2026-12-18): hourly BTCUSDT closes fetched from Binance's public API (results/continuations/
btcusdt-1h-since-tape.csv; the close of the candle opening at H - 1 h is the price at H, as the kline cache's), the
same 500 continuations as continuation_demo.py (base seed 1). Top: 2026 and the fan through 2027; bottom: the weeks
around the seam. Writes results/continuations/{continuation-vs-real.png,vs-real.txt}.

    cd yb-btc-sim && YB_HOURLY=/path/to/yb-correlations uv run python synth/continuation_vs_real.py
"""
import csv
import os
from datetime import datetime, timezone

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

import continuation_demo as CD  # noqa: E402

INK, INK2, GRID = CD.INK, CD.INK2, CD.GRID
FAN = "#2b63ad"
REAL_AFTER = "#e8772e"
TAG = os.environ.get("F4_TAG", "v15.1")  # the generator version (f4_oscillator_generator.py in the repo); names the outputs


def realised():
    rows = list(csv.reader(open(CD.OUT / "btcusdt-1h-since-tape.csv")))[1:]
    t = np.array([int(r[0]) for r in rows])
    p = np.array([float(r[1]) for r in rows])
    return t, p


def main() -> None:
    t0, lp = CD.history()
    end_utc = datetime.fromtimestamp(CD.T_END, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    g = CD.F4StepOscillatorGenerator()
    st = g.infer_state_from_history(np.exp(lp), history_end_utc=end_utc)
    c = g.generate_continuations(np.exp(lp), n_steps=CD.STEPS, n_paths=CD.N, history_end_utc=end_utc, base_seed=1,
                                 initial_state=st, return_stitched=False)
    P = c["continuation_prices"] / 1000  # paths x hours from the seam, $k
    tr, pr = realised()
    assert abs(pr[0] - np.exp(lp[-1])) < 1e-6 and tr[0] == CD.T_END, "the fetched closes do not join the tape"
    k = (tr - CD.T_END) // 3600
    pct = np.array([np.mean(P[:, j] < p / 1000) for j, p in zip(k, pr)])
    days = lambda j: f"{j / 24:.1f} d"  # noqa: E731
    L = [f"real BTCUSDT after the tape's end ({end_utc}, ${pr[0]:,.0f}) to "
         f"{datetime.fromtimestamp(tr[-1], timezone.utc):%Y-%m-%d %H:%M} UTC ({len(tr) - 1} hours), against {CD.N} F4 {TAG} "
         f"continuations", "", f"{'after':>8s} {'real':>9s} {'fan median':>11s} {'fan 5-95%':>17s} {'real at percentile':>19s}"]
    for j in sorted(set([24, 72, 168, 240, int(k[-1])]) & set(k.tolist())):
        i = int(np.where(k == j)[0][0])
        L.append(f"{days(j):>8s} {pr[i]:9,.0f} {np.median(P[:, j]) * 1000:11,.0f} "
                 f"{np.percentile(P[:, j], 5) * 1000:8,.0f}-{np.percentile(P[:, j], 95) * 1000:,.0f} {pct[i]:19.0%}")
    L.append(f"\nthe real path's percentile in the fan over its {len(tr) - 1} hours: min {pct[1:].min():.0%}, median "
             f"{np.median(pct[1:]):.0%}, max {pct[1:].max():.0%}")
    rv = np.diff(np.log(pr)).std() * CD.ANN
    cv = np.diff(np.log(P[:, :int(k[-1]) + 1]), axis=1).std(axis=1) * CD.ANN
    L.append(f"realised vol since the seam: real {rv:.0%}; continuations over the same hours median {np.median(cv):.0%} "
             f"[5-95% {np.percentile(cv, 5):.0%}-{np.percentile(cv, 95):.0%}]")
    (CD.OUT / ("vs-real.txt" if TAG == "v15.1" else f"vs-real-{TAG}.txt")).write_text("\n".join(L) + "\n")
    print("\n".join(L))

    dt = lambda s: datetime.fromtimestamp(s, timezone.utc)  # noqa: E731
    r0 = int((1767225600 - t0) // 3600)
    th = [dt(t0 + 3600 * j) for j in range(r0, len(lp))]
    tc = [dt(CD.T_END + 3600 * j) for j in range(P.shape[1])]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(13, 9.4), gridspec_kw={"height_ratios": [1, 1.15], "hspace": 0.22})
    for ax, step in ((a1, 6), (a2, 1)):
        s = slice(None, None, step)
        tcs = tc[s]
        for lo, hi, al in ((1, 99, 0.10), (5, 95, 0.16), (25, 75, 0.24)):
            ax.fill_between(tcs, np.percentile(P[:, s], lo, axis=0), np.percentile(P[:, s], hi, axis=0), color=FAN,
                            alpha=al, lw=0, label=f"continuations {lo}-{hi}%")
        ax.plot(tcs, np.median(P[:, s], axis=0), color=FAN, lw=1.8, label="continuations, median")
        ax.plot(th[::step], np.exp(lp[r0::step]) / 1000, color=INK, lw=1.3, label="real BTC to the seam (the conditioning)")
        ax.plot([dt(t) for t in tr], pr / 1000, color=REAL_AFTER, lw=2.0, label="real BTC since (not seen by the model)")
        ax.axvline(dt(CD.T_END), color=INK2, lw=1, ls=(0, (4, 3)))
        ax.grid(color=GRID, lw=0.8)
        ax.tick_params(colors=INK2, labelsize=9)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        for sp in ("left", "bottom"):
            ax.spines[sp].set_color(GRID)
        ax.set_yscale("log")
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v:.0f}k"))
        ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.set_ylabel("BTC price (log scale)", fontsize=10, color=INK2)
    a1.set_yticks([30, 40, 60, 80, 100, 150])
    a1.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    a1.legend(loc="upper left", fontsize=8.8, frameon=False, ncol=2)
    z0, z1 = dt(CD.T_END - 21 * 86400), dt(CD.T_END + 35 * 86400)
    a2.set_xlim(z0, z1)
    lo = np.percentile(P[:, :35 * 24], 1, axis=0).min()
    a2.set_ylim(min(30, 5 * np.floor(lo / 5)), 72)
    a2.set_yticks([v for v in (25, 30, 35, 40, 45, 50, 55, 60, 70) if v >= min(30, 5 * np.floor(lo / 5))])
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    a2.set_title("the five weeks around the seam, hourly", fontsize=10, color=INK2, loc="left")
    i = len(tr) - 1
    a2.annotate(f"now: ${pr[i]:,.0f}, at the fan's {pct[i]:.0%} percentile", (dt(tr[i]), pr[i] / 1000), xytext=(14, -26),
                textcoords="offset points", fontsize=9.5, color=INK, arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
    a1.text(dt(CD.T_END), 150, "  end of the tape the model saw, 5 Dec 2026 20:00 UTC", fontsize=9, color=INK2, va="top")
    fig.suptitle(f"F4 {TAG} continuations from the real tape (5 Dec 2026, post-crash) and what BTC did since\n"
                 f"over {len(tr) - 1} hours the real path sat at the fan's {100 * np.median(pct[1:]):.0f}th percentile on "
                 f"median (highest {100 * pct[1:].max():.0f}th), above its 95th {np.mean(pct[1:] > .95):.0%} of the time\n"
                 f"{CD.N} continuations, bands 1-99%, 5-95%, 25-75% and the median; hourly BTCUSDT closes from Binance",
                 x=0.06, ha="left", fontsize=11, color=INK, y=1.0)
    out = CD.OUT / ("continuation-vs-real.png" if TAG == "v15.1" else f"continuation-vs-real-{TAG}.png")
    fig.savefig(out, dpi=130, bbox_inches="tight")
    print(out)


if __name__ == "__main__":
    main()
