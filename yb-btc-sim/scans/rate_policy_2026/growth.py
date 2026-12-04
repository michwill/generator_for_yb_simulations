"""Growth of the YB position over time on the real feeds, for the live policy and the suggested rate_lean settings.

Each candidate is run with fxopt and replayed with a full trace (fxopt shiftclick):
  live       report_lean as on chain, no reserve
  rate_lean  speed cap 0.32%/h and 1.28%/h x reserve 0 / 0.4% / 1% (refilled by dynamic RPF)
on two feeds:
  2026       the scans' real tape: Binance 1 s klines over 2026-01-01 .. 2026-11-30, crvUSD = 1, a fresh pool
  dec2026    the same tape through the fall of 2026-12-03, to 2026-12-04 14:00 (the end of the kline cache)
  live       the REPORT's live-feed run (sim/cbbtc-live-pyth-to-20261129.toml): the Pyth feed and Binance blocks from
             2025-03-24 to 2026-11-29, the on-chain crvUSD aggregator, a fresh pool at the start
  pyth2026   the same inputs, a fresh pool on 2026-01-01 (as the 2026 tape)
  pyth2026c1 the same with crvUSD fixed at 1 (the tape's arbitrage price and aggregator columns set to the USD price
             and 1, as the 2026 tape and the F4 paths have it)
Writes results/growth-<feed>.npz (hourly series per candidate and their end metrics) and results/growth.png.
Run scratch (inputs, run dirs and traces, ~1 GB): $SYNTH_SCRATCH or /tmp.

usage: uv run python scans/rate_policy_2026/growth.py [--feeds 2026,live] [--plot-only]
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import GEN, INK, INK2, MUTED, REAL, SURFACE  # noqa: E402
from gridscan import (GATE_KEY, RATE_KEY, RATE_LEAN, RESERVE_KEY, ROOT, WIN, Grid, Library, ScanSpec,  # noqa: E402
                      Window, config_for, write_inputs)
from windows import E1  # noqa: E402
from runner import EVALUATOR, FXOPT_CMD  # noqa: E402

sys.path.insert(0, str(ROOT / "synth"))
from show import load_run  # noqa: E402

SCRATCH = Path(os.environ.get("SYNTH_SCRATCH", tempfile.gettempdir())) / "yb-growth"
GROUPS = {  # name: (policy, grid); fxopt orders the axes by name: reserve is the slow one in both
    "live": (None, Grid(RESERVE_KEY, [0.0], GATE_KEY, [0.0042])),
    "rate": (RATE_LEAN, Grid(RESERVE_KEY, [0.0, 0.004, 0.01], RATE_KEY, [0.0032, 0.0128])),
}
SHOWN = [("live", 0, "live policy (report_lean)", INK), ("rate", 1, "rate_lean 1.28%/h, no reserve", GEN),
         ("rate", 2, "rate_lean 0.32%/h, reserve 0.4%", "#257de0"), ("rate", 4, "rate_lean 0.32%/h, reserve 1%", "#6a4ce2")]
METRIC_KEYS = ["yb_apy_par", "yb_trd_log_avg", "yb_pressure_frac_avg", "yb_external_growth_eth",
               "yb_external_max_drawdown_hourly", "max_7d_rel_price_diff", "avg_rel_price_diff", "n_rebalances",
               "pool_reserve_min", "yb_trd_avg"]


def label(group: str, k: int) -> str:
    g = GROUPS[group][1]
    if group == "live":
        return "live report_lean, no reserve"
    i, j = divmod(k, len(g.y))
    return f"rate_lean {g.y[j] * 100:g}%/h, reserve {g.x[i]:.1%}"


def base_config(feed: str, work: Path) -> tuple[str, int, int]:
    """The feed's config text with absolute paths, and its start and end times."""
    if feed in ("2026", "dec2026"):
        win = WIN if feed == "2026" else Window("y2026dec", WIN.T0, (E1 - WIN.T0) // 3600)
        lib = Library.load(win)
        tape, feed_path, template = write_inputs(win, lib.L, work / "inputs")
        return config_for(win, tape, feed_path, template, f"growth-{feed}"), win.T0, win.end_time()
    text = (ROOT / "sim/cbbtc-live-pyth-to-20261129.toml").read_text().replace('"../', f'"{ROOT}/')
    if feed.startswith("pyth2026"):
        text = "\n".join(f"start_time = {WIN.T0}" if ln.startswith("start_time") else ln for ln in text.splitlines())
    if feed == "pyth2026c1":  # crvUSD = 1: the arbitrage price is the USD price, the aggregator 1
        src = ROOT / "data/extended/btc-tape-20250324-20261129.npz"
        z = dict(np.load(src))
        z["arb_price"] = z["price"][:, 1].copy()
        for key in ("oracle_live", "oracle_cached"):
            z[key] = np.ones_like(z[key])
        tape = work / "tape-crvusd1.npz"
        np.savez(tape, **z)
        text = text.replace(str(src), str(tape))
    t0 = int(next(ln for ln in text.splitlines() if ln.startswith("start_time")).split("=")[1].split("#")[0])
    t1 = int(next(ln for ln in text.splitlines() if ln.startswith("end_time")).split("=")[1].split("#")[0])
    return text, t0, t1


def run_feed(feed: str) -> None:
    work = SCRATCH / feed
    work.mkdir(parents=True, exist_ok=True)
    text, t0, t1 = base_config(feed, work)
    out: dict[str, np.ndarray] = {"t0": np.int64(t0), "t1": np.int64(t1)}
    for group, (policy, grid) in GROUPS.items():
        spec = ScanSpec(HERE, f"growth-{group}", {"g": grid}, default="g", policy=policy)
        evaluator = spec.evaluator or EVALUATOR
        cfg = work / f"{group}.toml"
        cfg.write_text(spec.adapt(text, workers=6, evaluator=evaluator))
        run_dir = work / f"run-{group}"
        subprocess.run(["rm", "-rf", str(run_dir)], check=True)
        subprocess.run(FXOPT_CMD + ["run", str(cfg), "--output", str(run_dir)], check=True, capture_output=True,
                       env={**os.environ, "MPLBACKEND": "Agg"})
        m = load_run(run_dir)
        n = len(grid.x) * len(grid.y)
        for k in range(n):
            tdir = run_dir / f"trace-{k}"
            subprocess.run(FXOPT_CMD + ["shiftclick", str(run_dir), "--ordinal", str(k), "--output", str(tdir),
                                        "--trace-interval", "200"], check=True, capture_output=True,
                           env={**os.environ, "MPLBACKEND": "Agg"})
            rows = json.loads(next(tdir.rglob("*.trace.json")).read_text())
            keys = ("t", "p_cex", "price_scale", "yb_growth_par", "yb_collateral_lp", "yb_lp_fair", "yb_debt",
                    "yb_lt_stable_balance", "vp", "lp_xcp_profit", "yb_initialized", "yb_par_valid")
            a = {key: np.array([r[key] for r in rows], dtype=float) for key in keys}
            ok = (a["yb_initialized"] > 0) & (a["yb_par_valid"] > 0)
            a = {key: v[ok] for key, v in a.items()}
            hour = np.unique(((a["t"] - a["t"][0]) // 3600).astype(int), return_index=True)[1]  # one row an hour
            equity = (a["yb_collateral_lp"] * a["yb_lp_fair"] - a["yb_debt"] + a["yb_lt_stable_balance"]) / a["p_cex"]
            tag = f"{group}{k}"
            out[f"{tag}_t"] = a["t"][hour]
            out[f"{tag}_price"] = a["p_cex"][hour]
            out[f"{tag}_scale"] = a["price_scale"][hour]
            out[f"{tag}_fund"] = a["yb_growth_par"][hour]
            out[f"{tag}_mkt"] = (equity / equity[0])[hour]
            out[f"{tag}_reserve"] = np.clip(1 - a["lp_xcp_profit"] / a["vp"], 0, None)[hour]
            out[f"{tag}_metrics"] = np.array([float(np.asarray(m[key], dtype=float)[k]) if key in m else np.nan
                                              for key in METRIC_KEYS])
            out[f"{tag}_label"] = np.array(label(group, k))
            print(f"{feed} {label(group, k)}: {len(hour)} hours", flush=True)
    np.savez_compressed(HERE / f"results/growth-{feed}.npz", metric_keys=np.array(METRIC_KEYS), **out)


def summary(z) -> list[str]:
    days = (int(z["t1"]) - int(z["t0"])) / 86400
    lines = []
    for tag in sorted({k.rsplit("_", 1)[0] for k in z.files if k.endswith("_metrics")}):
        v = dict(zip([str(s) for s in z["metric_keys"]], z[f"{tag}_metrics"]))
        par = v["yb_apy_par"]
        trd = np.expm1(np.log1p(par) + v["yb_trd_log_avg"] * 365 / days - 0.2 * v["yb_pressure_frac_avg"])
        g = v["yb_external_growth_eth"]
        mkt = np.expm1(np.log(g) * 365 / days) if g > 0 else -1.0
        lines.append(f"  {str(z[f'{tag}_label']):34s} par {par:7.2%}  TRD+pressure {trd:7.2%}  market {mkt:7.2%}  "
                     f"max drawdown (market) {v['yb_external_max_drawdown_hourly']:6.1%}  worst 7-day gap "
                     f"{v['max_7d_rel_price_diff']:6.1%}  rebalances {v['n_rebalances']:6.0f}")
    return lines


def plot(feeds: list[str], figname: str = "growth.png") -> None:
    import datetime as dt
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 9.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 10.5, "axes.titleweight": "bold",
                         "axes.titlelocation": "left", "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
                         "axes.grid": True, "grid.color": "#e4e3df", "grid.linewidth": 0.6, "axes.spines.top": False,
                         "axes.spines.right": False})
    fig, axes = plt.subplots(4, len(feeds), figsize=(9.5 * len(feeds), 15), squeeze=False,
                             gridspec_kw={"height_ratios": [1, 1.2, 1.2, 0.7], "hspace": 0.32, "wspace": 0.14})
    titles = {"2026": "Real 2026 tape (Binance, crvUSD = 1), 2026-01-01 .. 2026-11-30",
              "dec2026": "Real tape (Binance, crvUSD = 1), 2026-01-01 .. 2026-12-04 14:00",
              "live": "Live feed (Pyth, on-chain crvUSD), 2025-03-24 .. 2026-11-29",
              "pyth2026": "Live feed (Pyth, on-chain crvUSD), fresh pool 2026-01-01 .. 2026-11-29",
              "pyth2026c1": "Live feed (Pyth), crvUSD = 1, fresh pool 2026-01-01 .. 2026-11-29"}
    for c, feed in enumerate(feeds):
        z = np.load(HERE / f"results/growth-{feed}.npz")
        days = (int(z["t1"]) - int(z["t0"])) / 86400
        for group, k, name, color in SHOWN:
            tag = f"{group}{k}"
            d = [dt.datetime.fromtimestamp(x, dt.UTC) for x in z[f"{tag}_t"]]
            v = dict(zip([str(s) for s in z["metric_keys"]], z[f"{tag}_metrics"]))
            par = v["yb_apy_par"]
            trd = np.expm1(np.log1p(par) + v["yb_trd_log_avg"] * 365 / days - 0.2 * v["yb_pressure_frac_avg"])
            g = v["yb_external_growth_eth"]
            mkt = np.expm1(np.log(g) * 365 / days) if g > 0 else -1.0
            lw = 2.2 if group == "live" else 1.6
            if k == SHOWN[0][1] and group == "live":
                axes[0, c].plot(d, z[f"{tag}_price"] / 1000, color=MUTED, lw=1.2, label="BTC price")
            axes[0, c].plot(d, z[f"{tag}_scale"] / 1000, color=color, lw=lw * 0.7, label=f"price_scale: {name}")
            axes[1, c].plot(d, z[f"{tag}_fund"], color=color, lw=lw,
                            label=f"{name}: {par:.1%} APR ({trd:.1%} net of TRD and pressure)")
            axes[2, c].plot(d, z[f"{tag}_mkt"], color=color, lw=lw,
                            label=f"{name}: {mkt:.1%} APR, max drawdown {v['yb_external_max_drawdown_hourly']:.1%}")
            axes[3, c].plot(d, z[f"{tag}_reserve"], color=color, lw=lw * 0.8, label=name)
        axes[0, c].set_title(f"{titles[feed]}\nA. BTC price and price_scale, $k")
        axes[1, c].set_title("B. YB value at fundamental value (price_scale), BTC per BTC deposited")
        axes[2, c].set_title("C. YB value marked at the market price (what a withdrawal gets), BTC per BTC deposited")
        axes[3, c].set_title("D. Spendable headroom (the reserve), share of LP value")
        for r in (1, 2):
            axes[r, c].axhline(1, color=INK2, lw=0.8)
        axes[3, c].yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=1))
        for r in range(4):
            axes[r, c].legend(frameon=True, facecolor=SURFACE, edgecolor="none", framealpha=0.85, fontsize=8,
                              loc="upper left")
            axes[r, c].xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    sep = "\n" if len(feeds) == 1 else " "  # one column is too narrow for the title on one line
    fig.suptitle(f"cbBTC YB position on the real feeds: the live policy against rate_lean{sep}(target = the price, "
                 "price_scale speed capped), live pool parameters", x=0.01, y=0.995, ha="left", fontsize=12.5,
                 fontweight="bold", color=INK)
    fig.subplots_adjust(left=0.07 if len(feeds) == 1 else 0.05, right=0.99, top=0.94 if len(feeds) == 1 else 0.95,
                        bottom=0.03)
    out = HERE / f"results/{figname}"
    fig.savefig(out, dpi=110)
    print("wrote", out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--feeds", default="2026,live")
    ap.add_argument("--plot-only", action="store_true")
    ap.add_argument("--out", default="growth.png", help="figure name in results/")
    args = ap.parse_args()
    feeds = args.feeds.split(",")
    if not args.plot_only:
        for feed in feeds:
            run_feed(feed)
    for feed in feeds:
        print(f"\n{feed}:")
        print("\n".join(summary(np.load(HERE / f"results/growth-{feed}.npz"))))
    plot(feeds, args.out)


if __name__ == "__main__":
    main()
