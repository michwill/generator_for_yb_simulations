"""The LevAMM's fundamental value against its market-marked (redemption-like) value along a traced run, in BTC.

  fundamental  the harness's yb_growth_par (and yb_growth): the LevAMM valued after arbitrage to its target (x0), the LP
               at CryptopoolLPOracle (2 vp sqrt(price_scale)), converted to BTC at price_scale. What the yb_apy
               metrics, LT.pricePerShare and the LL lending oracle's fundamental measure; it does not move with a
               price_scale lag.
  redemption   the harness's research valuation, rebuilt per trace row: the LP's balances marked at the market price
               (balance0 + p balance1) / supply, times the collateral, less the debt (plus pending LT cash), in BTC at
               the market. What an emergency withdrawal is worth now; yb_external_max_drawdown_hourly is its drawdown.

usage: uv run python scripts/fundamental_vs_redemption.py runs/cbbtc-live-pyth-to-20261129 [--from 2026-10-01]
writes <run>/fundamental-vs-redemption.png and prints drawdowns
"""

import argparse
import datetime as dt
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

SURFACE, INK, INK2, GRID, MUTED = "#ffffff", "#191919", "#666666", "#e4e3df", "#b9b8b3"
BTC, SCALE, FUND, REDEEM = "#257de0", "#f47230", "#00b894", "#6a4ce2"


def load(run: Path) -> dict[str, np.ndarray]:
    trace = next((run / "trace").glob("*.trace.json"))
    rows = json.loads(trace.read_text())
    keys = ("t", "token0", "token1", "total_supply", "price_scale", "price_oracle", "p_cex", "yb_debt",
            "yb_collateral_lp", "yb_lt_stable_balance", "yb_growth", "yb_growth_par")
    return {k: np.array([r[k] for r in rows], dtype=float) for k in keys}


def drawdown(x):
    return 1 - x / np.maximum.accumulate(x)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--from", dest="start", default="2026-10-01")
    args = ap.parse_args()
    run = Path(args.run)
    tr = load(run)
    px = tr["p_cex"]
    lp = (tr["token0"] + px * tr["token1"]) / tr["total_supply"]
    redeem = (tr["yb_collateral_lp"] * lp - tr["yb_debt"] + tr["yb_lt_stable_balance"]) / px
    redeem /= redeem[0]
    fund = tr["yb_growth_par"]
    gap = tr["price_scale"] / px - 1
    dd_f, dd_r = drawdown(fund), drawdown(redeem)

    t = tr["t"]
    nov = t >= dt.datetime(2026, 11, 9, tzinfo=dt.UTC).timestamp()
    print(f"{'':28}{'whole run':>12}{'from 2026-11-09':>18}")
    print(f"{'max drawdown, fundamental':28}{dd_f.max():12.2%}{drawdown(fund[nov]).max():18.2%}")
    print(f"{'max drawdown, redemption':28}{dd_r.max():12.2%}{drawdown(redeem[nov]).max():18.2%}")
    print(f"{'price_scale / market - 1':28}{'max ' + format(gap.max(), '.1%'):>12}{'max ' + format(gap[nov].max(), '.1%'):>18}")
    print(f"end: fundamental {fund[-1]:.4f}, redemption {redeem[-1]:.4f} (x initial, in BTC); "
          f"price_scale {tr['price_scale'][-1]:.0f} vs market {px[-1]:.0f} ({gap[-1]:+.1%})")
    years = (t[-1] - t[0]) / (365 * 86400)
    print(f"annualised over the run: fundamental {fund[-1] ** (1 / years) - 1:.2%}, "
          f"redemption {redeem[-1] ** (1 / years) - 1:.2%}")
    i9 = np.argmax(nov)
    print(f"over 2026-11-09 .. end: fundamental {fund[-1] / fund[i9] - 1:+.2%}, redemption {redeem[-1] / redeem[i9] - 1:+.2%}, "
          f"BTC {px[-1] / px[i9] - 1:+.1%}")

    plt.rcParams.update({"font.size": 9.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 10.5, "axes.titleweight": "bold",
                         "axes.titlelocation": "left", "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
                         "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
                         "axes.spines.right": False})
    m = t >= dt.datetime.fromisoformat(args.start).replace(tzinfo=dt.UTC).timestamp()
    d = [dt.datetime.fromtimestamp(x, dt.UTC) for x in t[m]]
    fig, ax = plt.subplots(3, 1, figsize=(11, 9), sharex=True, gridspec_kw={"height_ratios": [1.1, 1.3, 0.8]})
    ax[0].plot(d, px[m], color=BTC, lw=2, label="BTC (market)")
    ax[0].plot(d, tr["price_scale"][m], color=SCALE, lw=2, label="pool price_scale")
    ax[0].yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v / 1e3:.0f}k"))
    ax[0].set_title("A. BTC and the pool's price_scale")
    ax[0].legend(frameon=False, loc="lower left")
    base_f, base_r = fund[m][0], redeem[m][0]
    ax[1].plot(d, fund[m] / base_f, color=FUND, lw=2, label="fundamental (at price_scale): yb_apy's value")
    ax[1].plot(d, redeem[m] / base_r, color=REDEEM, lw=2, label="redemption (balances at the market)")
    ax[1].set_title(f"B. LevAMM equity in BTC, relative to {args.start}")
    ax[1].legend(frameon=False, loc="lower left")
    ax[2].plot(d, 100 * gap[m], color=SCALE, lw=2)
    ax[2].axhline(0, color=MUTED, lw=1)
    ax[2].set_ylabel("%")
    ax[2].set_title("C. price_scale above the market")
    ax[2].xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    ax[2].xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    fig.suptitle(f"{run.name}: fundamental vs redemption value", x=0.01, ha="left", fontsize=12, fontweight="bold",
                 color=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    out = run / "fundamental-vs-redemption.png"
    fig.savefig(out, dpi=130)
    print("wrote", out)


if __name__ == "__main__":
    main()
