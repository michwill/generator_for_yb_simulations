"""F4 v15.1's history-conditioned continuations (the user's generator update, 2026-12-18) against the unconditioned F4
paths the scans use, from the end of the real tape (2026-12-05 20:00 UTC) through 2027. The real hourly history
(2017-08 .. 2026-12-05 20:00: the Binance 1h files, then the kline cache) conditions generate_continuations(); the
unconditioned paths start at the same price and hour with F4 v15's generate() (as f4_paths.f4_hourly does). Reports the
realised volatility either side of the seam and the 2027 year, and plots both fans with the real 2026.
Writes results/continuations/{summary.txt,continuations-2027.png}.

    cd yb-btc-sim && YB_HOURLY=/path/to/yb-correlations uv run python synth/continuation_demo.py
"""
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import distribution_compare as DC  # noqa: E402

if os.environ.get("YB_HOURLY"):
    DC.YB_CORRELATIONS = Path(os.environ["YB_HOURLY"])
import dec2026_move as DM  # noqa: E402
from f4_oscillator_generator import F4StepOscillatorGenerator  # noqa: E402  (v15.1)
from f4_paths import F4_V15, f4_hourly  # noqa: E402

OUT = HERE.parent / "results" / "continuations"
N = 500
T_END = DM.T_END  # 2026-12-05 20:00
T_2027, T_2028 = 1798761600, 1830297600
STEPS = (T_2028 - T_END) // 3600
INK, INK2, GRID = "#191919", "#666666", "#e4e3df"
COND, UNC = "#2b63ad", "#9a9a9a"
ANN = np.sqrt(24 * 365)


def history():
    t0, lp = DM.real_hourly()
    lp = np.asarray(lp, dtype=float)
    idx = np.where(np.isfinite(lp), np.arange(len(lp)), 0)
    np.maximum.accumulate(idx, out=idx)
    return t0, lp[idx]


def vol(lp, a, b):
    """Annualised realised volatility of hourly log returns over hours [a, b) of each row."""
    r = np.diff(lp[..., a:b + 1], axis=-1)
    return r.std(axis=-1) * ANN


def dd30(lp):
    """The year's largest drawdown from the trailing 30-day high, per row."""
    import pandas as pd
    hi = pd.DataFrame(lp.T).rolling(721, min_periods=1).max().to_numpy().T  # the trailing 30-day high
    return 1 - np.exp((lp - hi).min(axis=1))


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    t0, lp = history()
    end_utc = datetime.fromtimestamp(T_END, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    g = F4StepOscillatorGenerator()
    st = g.infer_state_from_history(np.exp(lp), history_end_utc=end_utc)
    c = g.generate_continuations(np.exp(lp), n_steps=STEPS, n_paths=N, history_end_utc=end_utc, base_seed=1,
                                 initial_state=st, return_stitched=False)
    C = np.log(c["continuation_prices"])
    U = np.array([f4_hourly(T_END, STEPS, float(np.exp(lp[-1])), 1 + k, config=F4_V15)["logp"] for k in range(N)])
    k27 = (T_2027 - T_END) // 3600
    L = [f"F4 v15.1 continuations from the real tape's end ({end_utc}, ${np.exp(lp[-1]):,.0f}) through 2027, {N} paths, "
         f"against {N} unconditioned F4 v15 paths from the same price and hour",
         f"inferred state: annualised vol {st['inferred_ann_vol_pct']:.0f}%, trailing 30-day drawdown "
         f"{st['trailing_30d_dd_pct']:.0f}%, post-climax floor defence {st['purge_rem_h']} h, calm: {st['is_calm_30d']}", "",
         f"real before the seam: annualised vol last 24 h {vol(lp, len(lp) - 25, len(lp) - 1):.0%}, last 7 d "
         f"{vol(lp, len(lp) - 169, len(lp) - 1):.0%}, last 30 d {vol(lp, len(lp) - 721, len(lp) - 1):.0%}", "",
         f"{'after the seam (median [10-90%])':36s} {'conditioned':>24s} {'unconditioned':>24s}"]
    q = lambda x: f"{np.median(x):6.0%} [{np.percentile(x, 10):4.0%}-{np.percentile(x, 90):4.0%}]"  # noqa: E731
    for lab, a, b in (("vol, first 24 h", 0, 24), ("vol, first 7 d", 0, 168), ("vol, first 30 d", 0, 720),
                      ("vol, days 31-90", 720, 2160), ("vol, 2027", k27, STEPS)):
        L.append(f"{lab:36s} {q(vol(C, a, b)):>24s} {q(vol(U, a, b)):>24s}")
    for lab, f in (("2027 return", lambda X: np.exp(X[:, -1] - X[:, k27]) - 1),
                   ("2027 largest 30-day drawdown", lambda X: dd30(X[:, k27:])),
                   ("price at 2027-01-01, $k", lambda X: np.exp(X[:, k27]) / 1000)):
        a, b = f(C), f(U)
        fmt = (lambda x: f"{np.median(x):6.1f} [{np.percentile(x, 10):5.1f}-{np.percentile(x, 90):5.1f}]") if "$k" in lab else q
        L.append(f"{lab:36s} {fmt(a):>24s} {fmt(b):>24s}")
    a, b = dd30(C[:, k27:]), dd30(U[:, k27:])
    L.append(f"{'P(2027 30-day drawdown >= 40%)':36s} {np.mean(a >= .4):>24.1%} {np.mean(b >= .4):>24.1%}")
    (OUT / "summary.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))

    # the figure: prices (log) and the rolling 7-day realised volatility, real 2026 then both fans
    t_real = t0 + 3600 * np.arange(len(lp))
    r0 = int((1767225600 - t0) // 3600)  # 2026-01-01
    tr = [datetime.fromtimestamp(t, timezone.utc) for t in t_real[r0::6]]
    tc = [datetime.fromtimestamp(T_END + 3600 * k, timezone.utc) for k in range(0, STEPS + 1, 6)]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(13, 8.6), sharex=True, gridspec_kw={"height_ratios": [1.6, 1], "hspace": 0.08})
    for X, col, lab in ((U, UNC, "unconditioned F4 v15 (as the scans start a year)"), (C, COND, "F4 v15.1 continuation of the real tape")):
        P = np.exp(X[:, ::6]) / 1000
        a1.fill_between(tc, np.percentile(P, 10, axis=0), np.percentile(P, 90, axis=0), color=col, alpha=0.18, lw=0)
        a1.plot(tc, np.median(P, axis=0), color=col, lw=2, label=f"{lab}: median, 10-90% band")
        w = 168
        V = np.array([[np.diff(x[max(0, k - w):k + 1]).std() * ANN if k >= 24 else np.nan for k in range(0, STEPS + 1, 6)] for x in X[:60]])
        a2.fill_between(tc, np.nanpercentile(V, 10, axis=0) * 100, np.nanpercentile(V, 90, axis=0) * 100, color=col, alpha=0.18, lw=0)
        a2.plot(tc, np.nanmedian(V, axis=0) * 100, color=col, lw=2)
    a1.plot(tr, np.exp(lp[r0::6]) / 1000, color=INK, lw=1.4, label="real BTC 2026 (to the seam)")
    vr = [np.diff(lp[max(0, k - 168):k + 1]).std() * ANN * 100 for k in range(r0, len(lp), 6)]
    a2.plot(tr, vr, color=INK, lw=1.2)
    for ax in (a1, a2):
        ax.axvline(datetime.fromtimestamp(T_END, timezone.utc), color=INK2, lw=1, ls=(0, (4, 3)))
        ax.grid(color=GRID, lw=0.8)
        ax.tick_params(colors=INK2, labelsize=9)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color(GRID)
    a1.set_yscale("log")
    a1.set_yticks([30, 40, 60, 80, 100, 150, 200])
    a1.get_yaxis().set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v:.0f}k"))
    a1.set_ylabel("BTC price (log scale)", fontsize=10, color=INK2)
    a2.set_ylabel("7-day realised vol, annualised %", fontsize=10, color=INK2)
    a2.set_ylim(0, 160)
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    a1.legend(loc="upper left", fontsize=9, frameon=False)
    a1.text(datetime.fromtimestamp(T_END, timezone.utc), a1.get_ylim()[1] * 0.97, "  end of the real tape, 5 Dec 2026",
            fontsize=9, color=INK2, va="top")
    fig.suptitle("F4 v15.1 continuations pick up the real tape's post-crash state and calm down over weeks; unconditioned "
                 "F4 paths start at average volatility\n500 paths each through 2027; the vol panel shows 60 paths' "
                 "median and 10-90% band", x=0.06, ha="left", fontsize=11.5, color=INK, y=0.99)
    fig.savefig(OUT / "continuations-2027.png", dpi=130, bbox_inches="tight")
    print(OUT / "continuations-2027.png")


if __name__ == "__main__":
    main()
