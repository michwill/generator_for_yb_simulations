"""pricePerShare and redemption value along the real 2026 tape, for a driver point against live: one fxopt run with
both candidates (each at its own base fee; live 30 bp), each replayed with a full trace (fxopt shiftclick).

  pps         the LT's fundamental value per share in BTC: the harness's yb_growth_par (the LevAMM after arbitrage to
              its target, the LP at 2 vp sqrt(price_scale)): what LT.pricePerShare and the yb_apy metrics measure
  redemption  what a withdrawal pays per share in BTC now: the LP's balances marked at the market price, times the
              collateral, less the debt, plus the LT's pending cash (scripts/fundamental_vs_redemption.py)
  TRD         1 - redemption / pps

The tape: Binance one-second klines 2026-01-01 .. 2026-12-05 20:00 (the scans' real path, SCAN_WINDOW=2026 SCAN_END=1205),
the feed = the tape (SCAN_ORACLE=pyth: the real Pyth feed, as driver.py's real-pyth tables), crvUSD = 1, a fresh pool on
2026-01-01. Writes results/pps-trace/pps-<run>[-<at>][-pyth].{npz,png}.

  uv run python scans/opt_cma/pps_trace.py [--run f4-drv] [--at best | chosen | g61c11]
"""
from __future__ import annotations

import os

os.environ.setdefault("SCAN_END", "1205")
os.environ.setdefault("SCAN_WINDOW", "2026")

import argparse  # noqa: E402
import json  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "lib"))
import driver as D  # noqa: E402
import evaluate as E  # noqa: E402
from gridscan import ORACLE, WIN, Library, oracle_for, write_inputs  # noqa: E402
from heatmap import point  # noqa: E402
from runner import EVALUATOR, FXOPT_CMD, evaluator_wrapper  # noqa: E402
from space import FEE_KEY, LIVE_FEE, run_candidate, run_live, use_bounds  # noqa: E402

OUT = HERE / "results" / "pps-trace"
KEYS = ("t", "token0", "token1", "total_supply", "price_scale", "p_cex", "yb_debt", "yb_collateral_lp",
        "yb_lt_stable_balance", "yb_growth_par", "yb_initialized", "yb_par_valid", "yb_lp_fair", "vp", "vp_boosted",
        "lp_xcp_profit")
TRACE_RPF = ("rpf", "regime_hot")  # with patches/harness-trace-rpf.patch: the RPF in force and the driver's regime


def candidates(run: str, at: str = "best") -> tuple[list[str], list[dict]]:
    """A driver point of the run at its own fee (its best, the finalists' pick in chosen.json, or a history candidate),
    and live at 30 bp, as driver.py --set compare builds them."""
    rd = HERE / "results" / run
    cfg = json.loads((rd / "config.json").read_text())
    use_bounds(cfg.get("bounds", ""))
    base = run_candidate(cfg, json.loads((rd / "chosen.json").read_text()) if at == "chosen" else point(rd, at))
    if FEE_KEY in base:  # a run that searches the fee: the point's own settings carry it
        p, fee = base, base[FEE_KEY]
    elif at == "best":  # the fee solved in the search, kept in best.json
        b = json.loads((rd / "best.json").read_text())["best"]
        p, fee = b["params"], b["fee"]
    else:
        raise SystemExit(f"{run} solves the fee: only its best point has one (--at best)")
    own = {D.DON: p.get(D.DON, 0.0), FEE_KEY: fee}
    name = (f"calm RPF {p[D.RPF]:.2f} / storm {p['pool.hot_rpf']:.2f}, hot at {p['pool.regime_hot']:.2f}x, "
            f"{fee * 1e4:.1f} bp ({run} {'pick' if at == 'chosen' else at})")
    cand = {**base, **D.OFF, **D.drv(p[D.RPF], p["pool.hot_rpf"], p["pool.regime_hot"], **D.windows(base), **own),
            # the detach override when searched (WF_ADD_DIMS, 2026-12-26): D.OFF switched it off for the real runs
            **{k: base[k] for k in ("pool.detach_gap", "pool.detach_rpf") if k in base}}
    live = {**run_live(cfg), **D.OFF, FEE_KEY: LIVE_FEE}
    return [name, "live (RPF 0.45, 30 bp)"], [cand, live]


def stem(run: str, source: str, i: int, at: str = "best") -> str:
    from gridscan import WINDOW
    feed = "" if ORACLE == "binance" else f"-{ORACLE}"
    run = run if at == "best" else f"{run}-{at}"
    if source == "real":
        return f"pps-{run}{feed}" if WINDOW == "2026" else f"pps-{run}-{WINDOW}-real{feed}"
    return f"pps-{run}-{WINDOW}-{source}{i}{feed}"


def label(source: str, i: int) -> str:
    from gridscan import WINDOW
    year = WINDOW[1:] if WINDOW.startswith("y") else WINDOW
    feed = {"binance": "", "pyth": ", the real Pyth feed"}.get(ORACLE, f", feed {ORACLE}")
    return {"real": f"real {year} tape (Binance){feed}", "f4": f"F4 path {i}, {year} (continued from 1 January)",
            "genay": f"Generator A path, seed {i - 1}, {year} (same-year weeks)"}[source]


def simulate(run: str, source: str = "real", i: int = 0, at: str = "best") -> Path:
    names, cands = candidates(run, at)
    work = OUT / f"work-{stem(run, source, i, at)}"
    subprocess.run(["rm", "-rf", str(work)], check=True)
    lib = Library.load(WIN)
    E.GEN.update({"source": "f4" if source == "real" else source, "candidates": cands, "fees": []})
    E.POLICY, E.WRAPPER = None, evaluator_wrapper(EVALUATOR)
    E.LIB = lib
    S = lib.L if source == "real" else E.build_path(i)[1]
    oracle = oracle_for(0 if source == "real" else i, S) if source in ("real", "f4") else None  # as evaluate.py
    tape, feed, template = write_inputs(WIN, S, work / "inputs", oracle=oracle)
    del oracle
    cfg = work / "run.toml"
    cfg.write_text(E.config(WIN, tape, feed, template, f"pps-{run}", 2))
    run_dir = work / "run"
    env = {**os.environ, "MPLBACKEND": "Agg"}
    subprocess.run(FXOPT_CMD + ["run", str(cfg), "--output", str(run_dir)], check=True, capture_output=True, env=env)
    out = {"names": np.array(names), "t0": WIN.T0, "label": np.array(label(source, i))}
    for k in range(len(cands)):
        tdir = work / f"trace-{k}"
        subprocess.run(FXOPT_CMD + ["shiftclick", str(run_dir), "--ordinal", str(k), "--output", str(tdir),
                                    "--trace-interval", "100"], check=True, capture_output=True, env=env)
        rows = json.loads(next(tdir.rglob("*.trace.json")).read_text())
        a = {key: np.array([r[key] for r in rows], dtype=float) for key in KEYS + tuple(k for k in TRACE_RPF if k in rows[0])}
        ok = (a["yb_initialized"] > 0) & (a["yb_par_valid"] > 0)
        a = {key: v[ok] for key, v in a.items()}
        hour = np.unique(((a["t"] - a["t"][0]) // 3600).astype(int), return_index=True)[1]
        hour = np.r_[hour, len(a["t"]) - 1]  # one row an hour, and the last one (the window's end)
        px = a["p_cex"]
        lp_mkt = (a["token0"] + px * a["token1"]) / a["total_supply"]
        redeem = (a["yb_collateral_lp"] * lp_mkt - a["yb_debt"] + a["yb_lt_stable_balance"]) / px
        pps = a["yb_growth_par"]
        out[f"c{k}_t"] = a["t"][hour]
        out[f"c{k}_price"] = px[hour]
        out[f"c{k}_scale"] = a["price_scale"][hour]
        out[f"c{k}_pps"] = (pps / pps[0])[hour]
        out[f"c{k}_redeem"] = (redeem / redeem[0])[hour]
        # price pressure as the evaluator measures it (harness/yb_pressure.hpp): max(debt - crvUSD in the pool, 0)
        # over the position's fundamental value, here the LP at its fair value less the debt plus the LT's cash
        out[f"c{k}_debt"] = a["yb_debt"][hour]
        out[f"c{k}_pool_crvusd"] = a["token0"][hour]
        out[f"c{k}_value"] = (a["yb_collateral_lp"] * a["yb_lp_fair"] - a["yb_debt"] + a["yb_lt_stable_balance"])[hour]
        # the re-peg budget: the pool re-pegs only while the boosted virtual price (unlocked donations not counted in
        # the supply) exceeds lp_xcp_profit, the LP-protected profit level, and the new virtual price stays above it
        out[f"c{k}_vp"] = a["vp"][hour]
        out[f"c{k}_budget"] = (a["vp_boosted"] / a["lp_xcp_profit"] - 1)[hour]
        if "rpf" in a:
            out[f"c{k}_rpf"] = a["rpf"][hour]
            out[f"c{k}_hot"] = a["regime_hot"][hour]
        print(f"{names[k]}: {len(hour)} hours; end pps {pps[-1] / pps[0]:.4f}, redemption {redeem[-1] / redeem[0]:.4f}",
              flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / f"{stem(run, source, i, at)}.npz"
    np.savez_compressed(f, **out)
    subprocess.run(["rm", "-rf", str(work)], check=True)
    return f


INK, INK2, GRID, MUTED = "#191919", "#666666", "#e4e3df", "#b9b8b3"
PRICE, PPS, REDEEM, LIVE = "#9aa0a6", "#00b894", "#6a4ce2", "#9aa0a6"


def plot(f: Path) -> Path:
    import datetime as dt
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt
    z = np.load(f)
    names = [str(s) for s in z["names"]]
    d = lambda k: [dt.datetime.fromtimestamp(x, dt.UTC) for x in z[f"c{k}_t"]]  # noqa: E731
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 11, "axes.titlelocation": "left",
                         "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
                         "axes.spines.right": False})
    fig, ax = plt.subplots(3, 1, figsize=(12.5, 10), sharex=True, gridspec_kw={"height_ratios": [0.8, 1.6, 1.0]})
    ax[0].plot(d(0), z["c0_price"] / 1e3, color=PRICE, lw=1.2)
    ax[0].set_title(f"BTC price, {z['label'] if 'label' in z.files else 'real 2026 tape (Binance)'}, $k")
    for k, ls, a in ((0, "-", 1.0), (1, (0, (3, 2)), 0.9)):
        lab = "" if k == 0 else " (live)"
        ax[1].plot(d(k), z[f"c{k}_pps"], color=PPS, lw=2.2 if k == 0 else 1.3, ls=ls, alpha=a, label=f"pricePerShare{lab}")
        ax[1].plot(d(k), z[f"c{k}_redeem"], color=REDEEM, lw=2.2 if k == 0 else 1.3, ls=ls, alpha=a,
                   label=f"redemption value{lab}")
    ax[1].axhline(1, color=INK2, lw=0.8)
    ax[1].set_title(f"Per LT share, in BTC (1 = the BTC deposited on 1 January); dashed: live\n{names[0]}")
    ends = []  # the end values, once each (live's two coincide when it has re-pegged)
    for k, who in ((0, ""), (1, "live ")):
        p, r = float(z[f"c{k}_pps"][-1]), float(z[f"c{k}_redeem"][-1])
        if abs(p - r) < 0.002:
            ends.append((p, f"{who}both {p:.3f}"))
        else:
            ends += [(p, f"{who}pps {p:.3f}"), (r, f"{who}redemption {r:.3f}")]
    lo, hi = ax[1].get_ylim()
    y = -np.inf
    for v, txt in sorted(ends):  # bottom up, each label at least a line above the one below it
        y = max(v, y + 0.045 * (hi - lo))
        ax[1].annotate(txt, (d(0)[-1], y), xytext=(6, 0), textcoords="offset points", va="center", fontsize=9,
                       color=INK)
    ax[1].legend(frameon=False, ncol=2, loc="lower center")
    for k, color, lw, ls, name in ((0, REDEEM, 2.0, "-", names[0]), (1, LIVE, 1.4, (0, (3, 2)), names[1])):
        trd = (1 - z[f"c{k}_redeem"] / z[f"c{k}_pps"]) * 100
        ax[2].plot(d(k), trd, color=color, lw=lw, ls=ls, label=f"{name}: peak {trd.max():.1f}%, end {trd[-1]:.1f}%")
    ax[2].axhline(0, color=INK2, lw=0.8)
    lo, hi = ax[2].get_ylim()
    ax[2].set_ylim(lo, hi * 1.45)  # room for the legend above the peaks
    ax[2].set_title("Redemption discount (TRD): 1 - redemption / pricePerShare, %")
    ax[2].legend(frameon=False, loc="upper left")
    ax[2].xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    fig.align_ylabels()
    fig.tight_layout()
    png = f.with_suffix(".png")
    fig.savefig(png, dpi=130)
    plt.close(fig)
    return png


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", default="f4-drv")
    ap.add_argument("--source", default="real", choices=["real", "f4", "genay"],
                    help="the real tape, or an F4 / same-year Generator A path of SCAN_WINDOW (y<year>)")
    ap.add_argument("--id", type=int, default=0, help="the path id (F4 seed; Generator A seed + 1)")
    ap.add_argument("--at", default="best", help="best, chosen (the finalists' pick) or a history candidate (g61c11)")
    ap.add_argument("--plot-only", action="store_true")
    args = ap.parse_args()
    f = OUT / f"{stem(args.run, args.source, args.id, args.at)}.npz"
    if not args.plot_only:
        f = simulate(args.run, args.source, args.id, args.at)
    print(plot(f))


if __name__ == "__main__":
    main()
