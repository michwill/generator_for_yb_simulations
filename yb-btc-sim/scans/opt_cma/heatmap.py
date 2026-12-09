"""A fine 2D heatmap through a point of a CMA-ES run: two pool parameters over explicit ranges (default RPF 0.2..0.9 x
donation 0..1%, 64 x 64), every other parameter at the point (its EMA half-lives included), each cell with the base fee
solved on the run's mask as the optimizer solves it, on a wider sweep (HEAT_FEES, 15 .. 190 bp: low RPF meets the cap
below 24 bp; 190 bp stays below the 2% fallback fee). The live pool runs alongside, and its mean APR and mask cap
(the run's --mask-rel x its mask statistic) are taken on the same paths.

Output, results/<run>/heatmap-<a>-<b>[-<tag>]:
  .npz         lean: per cell and sweep fee the mean yb_apy_trd_adj, the mask statistic and the secondary metrics; each
               cell's value, fee and those metrics with the fee solved; the live reference
  -paths.npz   per path yb_apy_trd_adj and weekly TRD [paths, cells, fees], float32 (about 0.4 GB: not tracked)
  .png         every cell at the point's own base fee (only the two scanned parameters change; --fee): the objective
               vs live and the tail risk less the cap; the losing 60-day windows and gm60, the market-marked median and
               10th percentile, and what the mask is made of: the mean of the worst 10% and the median of the paths'
               worst-week TRD. With --fee solved, each cell at its solved fee (and that fee in place of the tail map)

  .venv/bin/python scans/opt_cma/heatmap.py --run f4-cvar --at g25c1 --ids 4001-5000 --hosts blade-a3,... \\
      --procs 8 --workers 80 --stall 5400
  uv run python scans/opt_cma/heatmap.py --run f4-cvar --plot           # replot from the lean file
  uv run python scans/opt_cma/heatmap.py --run f4-cvar --plot --fee solved   # each cell at its solved fee instead
  uv run python scans/opt_cma/heatmap.py --run f4-cvar --show           # in a window: hover for values, click a cell
"""

from __future__ import annotations

import os

os.environ.setdefault("SCAN_END", "1205")

import argparse  # noqa: E402
import json  # noqa: E402
import shutil  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from space import (LIVE_FEE, OBJECTIVES, PARAMS, describe, gm60_adj, mask_label, mask_stat, objective,  # noqa: E402
                   run_candidate, run_live, use_bounds, DRIVER_FIXED)

HEAT_FEES = [round(0.003 * 2 ** (k / 3), 7) for k in range(-3, 9)]  # 15 .. 190 bp; 30 bp, the live fee, is on it
# per cell and fee (as optimize.secondary): plain APY and gm60 medians, losing 60-day windows (their share over all
# paths' windows), market-marked APR over holding BTC (mean, median and 10th percentile over paths), the median path's
# worst-week TRD (yb_trd_max_7d: the mask statistic is the mean of its worst 10%)
SEC = ("apy", "apy_med", "gm60_med", "loss60", "market", "market_med", "market_p10", "trd7_med", "gm60_adj_med", "pressure")
# the RPF driver's own, where the files have them: the profit-weighted RPF (median over paths), the share of time hot and
# detached (means), the share of paths left above 20% TRD at the end of the window
DRV_KEYS = ("yb_trd_final", "pool_rpf_profit_avg", "pool_regime_closed_share", "pool_detached_share")
DRV_SEC = ("rpf_prof", "hot", "detached", "end20")
# the aggregate each run objective scores a cell by (space.OBJECTIVES)
OBJ_KEY = {"trd_adj": "apr", "gm60": "gm60_med", "gm60_adj": "gm60_adj_med"}
COUPLED = ("fast_hl", "slow_ratio")  # the slow half-life is set from the fast one: slices.py covers those


def point(run: Path, at: str) -> list[float]:
    """The run's coordinates of 'best', a history candidate (g25c1) or a JSON list."""
    if at == "best":
        return json.loads((run / "best.json").read_text())["best"]["u"]
    if at.startswith("g"):
        g, c = map(int, at[1:].split("c"))
        return next(r["u"] for r in map(json.loads, (run / "history.jsonl").read_text().splitlines())
                    if r["gen"] == g and r["c"] == c)
    return json.loads(at)


def aggregates(A: np.ndarray, T: np.ndarray, ext: dict, q: float, kind: str) -> dict:
    """Over paths (axis 0) of [paths, cells, fees]: the objective's inputs and the secondary metrics."""
    with np.errstate(invalid="ignore"):
        fs = ext["yb_apy_gm60_floor_share"]
        return {"apr": np.nanmean(A, axis=0), "q": mask_stat(T, q, kind),
                "apy": np.nanmean(ext["yb_apy"], axis=0),
                "apy_med": np.nanmedian(ext["yb_apy"], axis=0), "gm60_med": np.nanmedian(ext["yb_apy_gm60"], axis=0),
                "loss60": np.nanmean(np.where(fs >= 0, fs, np.nan), axis=0),
                "market": np.nanmean(ext["market"], axis=0), "market_med": np.nanmedian(ext["market"], axis=0),
                "market_p10": np.nanpercentile(ext["market"], 10, axis=0), "trd7_med": np.nanmedian(T, axis=0),
                "gm60_adj_med": np.nanmedian(gm60_adj(ext["yb_apy_gm60"], ext["yb_pressure_frac_avg"]), axis=0),
                "pressure": np.nanmean(np.where(ext["yb_pressure_frac_avg"] >= 0, ext["yb_pressure_frac_avg"], np.nan),
                                       axis=0),
                **drv_aggregates(ext)}


def drv_aggregates(ext: dict) -> dict:
    """DRV_SEC over paths, for those of DRV_KEYS in ext (-1, unset, left out)."""
    out = {}
    pos = lambda key: np.where(ext[key] >= 0, ext[key], np.nan)  # noqa: E731
    with np.errstate(invalid="ignore"):
        if "pool_rpf_profit_avg" in ext:
            out["rpf_prof"] = np.nanmedian(pos("pool_rpf_profit_avg"), axis=0)
        if "pool_regime_closed_share" in ext:
            out["hot"] = np.nanmean(pos("pool_regime_closed_share"), axis=0)
        if "pool_detached_share" in ext:
            out["detached"] = np.nanmean(pos("pool_detached_share"), axis=0)
        if "yb_trd_final" in ext:  # may be negative (a premium): as driver.py counts it
            e = ext["yb_trd_final"]
            out["end20"] = np.nanmean(np.where(np.isfinite(e), e > 0.2, np.nan), axis=0)
    return out


def at_fee(row: np.ndarray, fees: list[float], fee: float) -> float:
    """A cell's metric [fees] at a fee between sweep points (linear in log fee)."""
    lf = np.log(fees)
    x = float(np.clip(np.log(fee), lf[0], lf[-1]))
    k = int(min(np.searchsorted(lf, x, side="right") - 1, len(fees) - 2))
    t = (x - lf[k]) / (lf[k + 1] - lf[k])
    return float((1 - t) * row[k] + t * row[k + 1])


def solve(agg: dict, fees: list[float], cap: float, obj: str = "trd_adj") -> dict:
    """Every cell's objective (the last cell is live, at 30 bp) and its secondary metrics at its fee."""
    n = agg["apr"].shape[0] - 1
    res = [objective(agg[OBJ_KEY[obj]][c], agg["q"][c], fees, cap) for c in range(n)]
    ok = np.array([r["feasible"] for r in res])
    fee = np.array([r["fee"] if r["feasible"] else np.nan for r in res])
    out = {"value": np.where(ok, [r["value"] for r in res], np.nan), "fee": fee, "feasible": ok}
    for key in (*SEC, *DRV_SEC, "q", "apr"):
        if key in agg:
            out[f"{key}_at"] = np.array([at_fee(agg[key][c], fees, fee[c]) if ok[c] else np.nan for c in range(n)])
    return out


def scaled(dim: str, v: np.ndarray) -> tuple[np.ndarray, str]:
    if dim == "donation":
        return np.asarray(v) * 100, "donation, % a year"
    if dim == "detach_gap":
        return np.asarray(v) * 100, "detached at |price_oracle / price_scale - 1| >=, %"
    labels = {"rpf": "RPF (reserved profit fraction; with the driver: calm RPF)", "hot_rpf": "storm RPF (while hot)",
              "hot_k": "hot at k x (8 h variance rate of ln price_oracle >= k x its 10-day one)",
              "detach_rpf": "RPF while detached", "hot_gap": "storm RPF - calm RPF"}
    return np.asarray(v), labels.get(dim, dim)


def is_log(v) -> bool:
    """Geometrically (not linearly) spaced values: an axis from heatmap --range lo:hi:log."""
    v = np.asarray(v, dtype=float)
    return bool(len(v) > 2 and (v > 0).all() and np.allclose(np.diff(np.log(v)), np.log(v[1] / v[0]))
                and not np.allclose(np.diff(v), v[1] - v[0]))


def edges(v) -> np.ndarray:
    """Cell edges around axis values: midpoints, geometric ones on a log axis."""
    v = np.asarray(v, dtype=float)
    w = np.log(v) if is_log(v) else v
    m = (w[1:] + w[:-1]) / 2
    e = np.concatenate([[2 * w[0] - m[0]], m, [2 * w[-1] - m[-1]]])
    return np.exp(e) if is_log(v) else e


def mesh(ax, X, Y, W, **kw):
    """pcolormesh of W [Y rows, X columns], each cell centred on its value, log axes for geometric spacing."""
    im = ax.pcolormesh(edges(X), edges(Y), W, shading="flat", **kw)
    if is_log(X):
        ax.set_xscale("log")
    if is_log(Y):
        ax.set_yscale("log")
    return im


def paths_of(z) -> str:
    """What the file's paths are: F4 (the default of older files), Generator A, or the real tape (F4 id 0) with its
    oracle feed (the tape itself, or the real Pyth feed)."""
    src = str(z["source"]) if "source" in z.files else "f4"
    years = "2025-26" if "window" in z.files and str(z["window"]) == "2025-26" else "2026"
    if src == "gena":
        return "Generator A paths"
    if src == "gena2y":
        return ("real tape (2025-01-01 .. 2026-10-31)" if list(np.atleast_1d(z["ids"])) == [0] else
                "Generator A full-record paths (2025-01-01 .. 2026-10-31)")
    if list(np.atleast_1d(z["ids"])) == [0]:
        feed = str(z["oracle"]) if "oracle" in z.files else "binance"
        return f"real tape ({years}), " + ("the real Pyth feed" if feed == "pyth" else
                                           "feed = the tape" if feed == "binance" else f"feed {feed}")
    return "F4 paths" + (" (2025-01-01 .. 2026-12-05)" if years == "2025-26" else "")


class Lean(dict):
    """What the plotting helpers read from a loaded lean file: its keys, and .files."""
    @property
    def files(self):
        return list(self)


def at_fixed_fee(z, fee_bp: float) -> Lean:
    """A lean heatmap file read at one base fee instead of each cell's solved fee: every cell's objective and secondary
    metrics at fee_bp (log-linear between sweep fees, as the solved values are read), whatever its tail risk (no cap).
    The file's arrays with those replacing value / fee / *_at."""
    fees = np.asarray(z["fees"], dtype=float)
    lf = np.log(fees)
    x = float(np.clip(np.log(fee_bp * 1e-4), lf[0], lf[-1]))
    k = int(min(np.searchsorted(lf, x, side="right") - 1, len(fees) - 2))
    t = (x - lf[k]) / (lf[k + 1] - lf[k])
    at = lambda M: (1 - t) * np.asarray(M[:, k], float) + t * np.asarray(M[:, k + 1], float)  # noqa: E731
    d = Lean({key: z[key] for key in z.files})
    obj = str(z["objective"]) if "objective" in z.files else "trd_adj"
    d["value"] = at(z[f"cell_{OBJ_KEY[obj]}"])
    d["fee"] = np.full(len(d["value"]), fee_bp * 1e-4)
    d["feasible"] = np.isfinite(d["value"])
    for key in (*SEC, *DRV_SEC, "q", "apr"):
        if f"cell_{key}" in z.files:
            d[f"{key}_at"] = at(z[f"cell_{key}"])
    return d


def point_fee(npz: Path, z) -> float | None:
    """The base fee of the point the heatmap goes through, bp: its own solved fee in the run's history (the record with
    the same search coordinates), or None."""
    hist = npz.parent / "history.jsonl"
    if not hist.exists() or "u0" not in z.files:
        return None
    u0 = np.asarray(z["u0"], dtype=float)
    for line in hist.read_text().splitlines():
        r = json.loads(line)
        if len(r["u"]) == len(u0) and np.allclose(r["u"], u0, atol=1e-12) and r.get("fee") is not None:
            return float(r["fee"]) * 1e4
    return None


def view(npz: Path, fee: str | float = "point") -> tuple:
    """A lean heatmap file as plotted: fee "point" (the default) puts every cell at the point's own base fee, so that
    only the two scanned parameters change; a number puts them at that fee, bp; "solved" at each cell's solved fee (the
    lowest that keeps the tail risk within the cap, as the optimizer solves it). Returns (the arrays, the fee in bp or
    None for solved, a label for titles, a file-name suffix)."""
    z = np.load(npz, allow_pickle=True)
    if fee == "solved":
        return z, None, "at each cell's solved fee (the lowest within the tail cap)", "-solved"
    if fee == "point":
        bp = point_fee(npz, z)
        if bp is None:
            raise SystemExit(f"{npz.name}: no fee for the point {z['at_name']} in the run's history: pass --fee <bp>")
        return at_fixed_fee(z, bp), bp, f"every cell at the point's base fee, {bp:.1f} bp (no cap)", ""
    bp = float(fee)
    return at_fixed_fee(z, bp), bp, f"every cell at a base fee of {bp:.1f} bp (no cap)", f"-fee{bp:g}"


def grids(z, absolute: bool = False) -> tuple[dict, dict]:
    """The maps of a lean heatmap file [b rows, a columns] (the objective, adjusted APR and the market maps less live's
    unless `absolute`), and live's values."""
    files = z.files if hasattr(z, "files") else list(z)
    na, nb = len(z["va"]), len(z["vb"])
    grid = lambda key: np.asarray(z[key]).reshape(na, nb).T  # noqa: E731  [b rows, a columns]
    obj = str(z["objective"]) if "objective" in files else "trd_adj"
    live = {k: float(z[f"live_{k}"]) for k in ("apr", *SEC) if f"live_{k}" in files}
    live["value"] = live[OBJ_KEY[obj]]
    live["q"] = float(z["cap"]) / float(z["mask_rel"])
    ref = (lambda k: 0.0) if absolute else (lambda k: live[k])  # noqa: E731  what the relative maps subtract
    g = {"gain": (grid("value") - ref("value")) * 100, "fee": grid("fee") * 1e4, "loss60": grid("loss60_at") * 100,
         "gm60": grid("gm60_med_at") * 100, "mkt": (grid("market_med_at") - ref("market_med")) * 100,
         "p10": (grid("market_p10_at") - ref("market_p10")) * 100}
    if "trd7_med_at" in files:
        g["q"], g["t7med"] = grid("q_at") * 100, grid("trd7_med_at") * 100
        g["qx"] = g["q"] - float(z["cap"]) * 100
    if obj != "trd_adj":
        g["trd"] = (grid("apr_at") - ref("apr")) * 100
        g["peg"] = grid("pressure_at") * 20  # the peg expense, % a year: 20% x the average pressure share
    return g, live


def build(npz: Path, z, absolute: bool = False, first_on_x: bool = False, like: Path | None = None,
          fixed_bp: float | None = None, label: str = "") -> tuple:
    """The figure of a lean heatmap file, 4 x 2: the objective and its fee; losing 60-day windows and gm60; the
    market-marked median and 10th percentile; what the mask is made of, the worst-10% and the median path's worst-week
    TRD (the last row only in files that have it). With `fixed_bp` (z from at_fixed_fee) every cell is at that one fee,
    and the fee map gives way to the tail risk less the cap; `label` says which fee in the titles. The objective, adjusted APR and the market maps are differences from
    live, or with `absolute` the values themselves (live's in each title, the black line at live's objective). The
    pair's first dimension is vertical and its second horizontal (RPF up, donation across), or the other way round with
    `first_on_x`. Returns what the interactive view needs too: the axes, the cell grids [y rows, x columns], the axis
    values and whether the axes are swapped (x is the second dimension). With `like` (another heatmap file of the same
    pair), every map takes that file's colour range instead of its own, values beyond it saturating."""
    import matplotlib.pyplot as plt
    a, b = str(z["a"]), str(z["b"])
    files = z.files if hasattr(z, "files") else list(z)
    (X, xl), (Y, yl) = scaled(a, z["va"]), scaled(b, z["vb"])
    tail = "trd7_med_at" in files
    obj = str(z["objective"]) if "objective" in files else "trd_adj"
    cap = float(z["cap"])
    g, live = grids(z, absolute)
    extra = obj != "trd_adj"
    rng = {}
    if like is not None:
        zl = np.load(like, allow_pickle=True)
        zl = zl if fixed_bp is None else at_fixed_fee(zl, fixed_bp)
        rng = {k: (np.nanmin(w), np.nanmax(w)) for k, w in grids(zl, absolute)[0].items()}
    x0, y0 = scaled(a, np.array([float(z["at_a"])]))[0][0], scaled(b, np.array([float(z["at_b"])]))[0][0]
    swapped = not first_on_x
    if swapped:  # the second dimension across, the first up
        (X, xl), (Y, yl), x0, y0 = (Y, yl), (X, xl), y0, x0
        g = {k: w.T for k, w in g.items()}
    V = g["gain"]
    rows = (4 if tail else 3) + extra
    fig, axes = plt.subplots(rows, 2, figsize=(13, 5.1 * rows + 0.1), constrained_layout=True)
    vs = (lambda v: f", % (live {v:.2%})") if absolute else (lambda v: f" vs live ({v:.2%}), pp")  # noqa: E731
    first = (f"{OBJECTIVES[obj] if extra else 'mean yb_apy_trd_adj'}{vs(live['value'])}\n"
             + ("(at the fee where the cap binds)" if fixed_bp is None else f"({label})"))
    second = ((axes[0, 1], "fee", "that base fee, bp") if fixed_bp is None or not tail else
              (axes[0, 1], "qx", f"the tail risk less the cap ({cap:.1%}) at that fee, pp: white line = 0, "
                                 "below it within live's budget"))
    panels = [  # every map in jet over its own full range (low blue, high red), nothing clipped (or like's range)
        (axes[0, 0], "gain", first),
        second,
        (axes[1 + extra, 0], "loss60", f"losing 60-day windows at that fee, % (live {live['loss60']:.1%})"),
        (axes[1 + extra, 1], "gm60", f"gm60 at that fee, median over paths, % (live {live['gm60_med']:.2%})"),
        (axes[2 + extra, 0], "mkt", f"market-marked APR over BTC, median over paths{vs(live['market_med'])}"),
        (axes[2 + extra, 1], "p10", f"market-marked APR over BTC, 10th percentile{vs(live['market_p10'])}")]
    if extra:
        panels += [
            (axes[1, 0], "trd", f"mean yb_apy_trd_adj at that fee{vs(live['apr'])}"),
            (axes[1, 1], "peg", f"the peg expense at that fee, % a year (live {live['pressure'] * 20:.2f}%)")]
    if tail:
        panels += [
            (axes[3 + extra, 0], "q", f"{mask_label(float(z['mask_q']), str(z['mask_stat']))} at that fee, % (the "
             f"mask; cap {cap:.1%})"),
            (axes[3 + extra, 1], "t7med",
             f"the median path's worst-week TRD at that fee, % (live {live['trd7_med']:.1%})")]
    for ax, key, title in panels:
        W = g[key]
        ax.set_facecolor("0.85")  # grey: no fee on the sweep meets the cap
        lo, hi = rng.get(key, (np.nanmin(W), np.nanmax(W)))
        im = mesh(ax, X, Y, W, cmap="jet", vmin=lo, vmax=hi)
        if W is V:
            ax.contour(X, Y, V, levels=[live["value"] * 100 if absolute else 0.0], colors="k", linewidths=1.0)
        if key == "qx" and np.nanmin(W) < 0 < np.nanmax(W):
            ax.contour(X, Y, W, levels=[0.0], colors="w", linewidths=1.2)
        ax.plot([x0], [y0], marker="*", color="w", ms=14, mec="k", mew=1.0)
        ax.annotate(str(z["at_name"]), (x0, y0), xytext=(6, 6), textcoords="offset points", fontsize=9, color="w",
                    fontweight="bold")
        ax.set_xlabel(xl), ax.set_ylabel(yl), ax.set_title(title, fontsize=10)
        fig.colorbar(im, ax=ax)
    fig.suptitle(f"{npz.parent.name}: {len(X)} x {len(Y)} cells through {z['at_name']}, every other parameter there:\n"
                 f"{z['describe']}\n{int(z['n_paths'])} {paths_of(z)} ({z['ids_spec']}); live at 30 bp; cap: "
                 f"{mask_label(float(z['mask_q']), str(z['mask_stat']))} <= {float(z['cap']):.1%}\n"
                 + (f"black line: equal to live's objective; grey: no fee up to {max(z['fees']) * 1e4:.0f} bp meets the cap"
                    if fixed_bp is None else f"{label}; black line: equal to live's objective")
                 + (f"\ncolour scales: those of {paths_of(np.load(like, allow_pickle=True))} ({like.stem}), values "
                    "beyond them saturate" if like is not None else ""),
                 fontsize=10)
    return fig, [p[0] for p in panels], g, X, Y, live, swapped


def plot(npz: Path, absolute: bool = False, first_on_x: bool = False, like: Path | None = None,
         fee: str | float = "point") -> Path:
    import matplotlib
    matplotlib.use("Agg")
    z, bp, label, tail = view(npz, fee)
    fig, *_ = build(npz, z, absolute, first_on_x, like, fixed_bp=bp, label=label)
    suffix = "" if like is None else "-scale-" + (like.stem.removeprefix(f"heatmap-{z['a']}-{z['b']}").lstrip("-") or "f4")
    out = npz.with_name(npz.stem + ("-abs" if absolute else "") + suffix + tail + ".png")
    fig.savefig(out, dpi=110)
    return out


def chain(npz: Path, first_on_x: bool = False, fee: str | float = "point") -> Path:
    """From plain APY to the two objectives, at the fee view() gives, on one colour scale (2 x 2): median yb_apy (the
    whole window, fundamental value), median yb_apy_gm60 (60-day windows, a losing window floored), the median of gm60
    less the peg expense, and mean yb_apy_trd_adj (yb_apy_par x GM(1 - TRD), less the peg expense)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    z, bp, label, tail = view(npz, fee)
    a, b = str(z["a"]), str(z["b"])
    (X, xl), (Y, yl) = scaled(a, z["va"]), scaled(b, z["vb"])
    grid = lambda key: np.asarray(z[key]).reshape(len(X), len(Y)).T * 100  # noqa: E731  [b rows, a columns], %
    x0, y0 = scaled(a, np.array([float(z["at_a"])]))[0][0], scaled(b, np.array([float(z["at_b"])]))[0][0]
    live = lambda k: float(z[f"live_{k}"]) if f"live_{k}" in z.files else float("nan")  # noqa: E731
    maps = [(grid("apy_med_at"), f"median yb_apy, % (live {live('apy_med'):.2%})"),
            (grid("gm60_med_at"), f"median yb_apy_gm60, % (live {live('gm60_med'):.2%})"),
            (grid("gm60_adj_med_at"), f"median of gm60 less the peg expense, % (live {live('gm60_adj_med'):.2%})"),
            (grid("apr_at"), f"mean yb_apy_trd_adj, % (live {live('apr'):.2%})")]
    if not first_on_x:
        (X, xl), (Y, yl), x0, y0 = (Y, yl), (X, xl), y0, x0
        maps = [(W.T, t) for W, t in maps]
    lo = min(np.nanmin(W) for W, _ in maps)
    hi = max(np.nanmax(W) for W, _ in maps)
    fig, axes = plt.subplots(2, 2, figsize=(13, 10.4), constrained_layout=True)
    for ax, (W, title) in zip(axes.flat, maps):
        ax.set_facecolor("0.85")
        im = mesh(ax, X, Y, W, cmap="jet", vmin=lo, vmax=hi)
        ax.plot([x0], [y0], marker="*", color="w", ms=14, mec="k", mew=1.0)
        ax.set_xlabel(xl), ax.set_ylabel(yl), ax.set_title(title, fontsize=10)
    fig.colorbar(im, ax=axes, shrink=0.6, label="% a year (one scale for all four)")
    fig.suptitle(f"{npz.parent.name}: from plain APY to the objectives, {label} "
                 f"({int(z['n_paths'])} {paths_of(z)}, {z['ids_spec']}); star: {z['at_name']}"
                 + ("; grey: no fee meets the cap" if bp is None else "") + "\n"
                 "yb_apy and gm60: fundamental value; gm60 less the peg expense = expm1(log1p(gm60) - 0.2 x pressure)\n"
                 "yb_apy_trd_adj = expm1(log1p(yb_apy_par) + mean log(1 - TRD) x 365/days - 0.2 x pressure)", fontsize=10)
    out = npz.with_name(npz.stem + "-chain" + tail + ".png")
    fig.savefig(out, dpi=110)
    return out


def drvplot(npz: Path, first_on_x: bool = False, fee: str | float = "point") -> Path:
    """The RPF driver's own metrics at the fee view() gives (2 x 2): the profit-weighted RPF (median over paths), the
    share of time hot and detached (means over paths), and the share of paths left above 20% TRD at the end."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    z, bp, label, tail = view(npz, fee)
    a, b = str(z["a"]), str(z["b"])
    (X, xl), (Y, yl) = scaled(a, z["va"]), scaled(b, z["vb"])
    grid = lambda key: np.asarray(z[key]).reshape(len(X), len(Y)).T  # noqa: E731  [b rows, a columns]
    x0, y0 = scaled(a, np.array([float(z["at_a"])]))[0][0], scaled(b, np.array([float(z["at_b"])]))[0][0]
    live = lambda k: float(z[f"live_{k}"]) if f"live_{k}" in z.files else float("nan")  # noqa: E731
    maps = [(grid("rpf_prof_at"), "profit-weighted RPF at that fee (pool_rpf_profit_avg), median over paths"),
            (grid("hot_at") * 100, "time hot (storm RPF) at that fee, %, mean over paths"),
            (grid("detached_at") * 100 if "detached_at" in z.files else None,
             "time detached (detach_rpf) at that fee, %, mean over paths"),
            (grid("end20_at") * 100, f"paths ending above 20% TRD at that fee, % (live {live('end20'):.1%})")]
    if not first_on_x:
        (X, xl), (Y, yl), x0, y0 = (Y, yl), (X, xl), y0, x0
        maps = [(None if W is None else W.T, t) for W, t in maps]
    fig, axes = plt.subplots(2, 2, figsize=(13, 10.4), constrained_layout=True)
    for ax, (W, title) in zip(axes.flat, maps):
        if W is None or not np.isfinite(W).any():
            ax.set_axis_off()
            ax.set_title(title + ": none", fontsize=10)
            continue
        ax.set_facecolor("0.85")
        im = mesh(ax, X, Y, W, cmap="jet", vmin=np.nanmin(W), vmax=np.nanmax(W))
        ax.plot([x0], [y0], marker="*", color="w", ms=14, mec="k", mew=1.0)
        ax.set_xlabel(xl), ax.set_ylabel(yl), ax.set_title(title, fontsize=10)
        fig.colorbar(im, ax=ax)
    fig.suptitle(f"{npz.parent.name}: the RPF driver, {label} ({int(z['n_paths'])} {paths_of(z)}, "
                 f"{z['ids_spec']}); star: {z['at_name']} ({z['describe']})"
                 + ("; grey: no fee meets the cap" if bp is None else ""), fontsize=10)
    out = npz.with_name(npz.stem + "-driver" + tail + ".png")
    fig.savefig(out, dpi=110)
    return out


def peg(npz: Path, first_on_x: bool = False, rate: float = 0.2, fee: str | float = "point") -> Path:
    """The peg expense against plain APR, at the fee view() gives (1 x 3): the expense (rate x the mean pressure
    share, % a year), yb_apy (the mean over paths; files from before it was kept have the median only, and say so), and
    their ratio, with contours at 1/8, 1/5 and 1/4."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    z, bp, label, tail = view(npz, fee)
    a, b = str(z["a"]), str(z["b"])
    (X, xl), (Y, yl) = scaled(a, z["va"]), scaled(b, z["vb"])
    grid = lambda key: np.asarray(z[key]).reshape(len(X), len(Y)).T  # noqa: E731  [b rows, a columns]
    x0, y0 = scaled(a, np.array([float(z["at_a"])]))[0][0], scaled(b, np.array([float(z["at_b"])]))[0][0]
    mean = "apy_at" in z.files
    apr, stat = (grid("apy_at"), "mean") if mean else (grid("apy_med_at"), "median")
    live_apr = float(z["live_apy"] if mean else z["live_apy_med"])
    cost = rate * grid("pressure_at")
    live_cost = rate * float(z["live_pressure"])
    with np.errstate(invalid="ignore", divide="ignore"):
        ratio = np.where(apr > 0, cost / apr, np.nan)
    maps = [(cost * 100, f"the peg expense, % a year: {rate:.0%} x the mean pressure share (live {live_cost:.2%})"),
            (apr * 100, f"plain APR: {stat} yb_apy over paths, % (live {live_apr:.2%})"),
            (ratio * 100, f"the peg expense / {stat} yb_apy, % (live {live_cost / live_apr:.0%})")]
    if not first_on_x:
        (X, xl), (Y, yl), x0, y0 = (Y, yl), (X, xl), y0, x0
        maps = [(W.T, t) for W, t in maps]
    fig, axes = plt.subplots(1, 3, figsize=(19.5, 6.2), constrained_layout=True)
    for k, (ax, (W, title)) in enumerate(zip(axes, maps)):
        ax.set_facecolor("0.85")  # grey: no fee on the sweep meets the cap (or no positive APR, for the ratio)
        im = mesh(ax, X, Y, W, cmap="jet", vmin=np.nanmin(W), vmax=np.nanmax(W))
        if k == 2:
            cs = ax.contour(X, Y, W, levels=[12.5, 20, 25], colors=["w", "0.3", "k"], linewidths=1.2)
            ax.clabel(cs, fmt={12.5: "1/8", 20: "1/5", 25: "1/4"}, fontsize=9)
        ax.plot([x0], [y0], marker="*", color="w", ms=14, mec="k", mew=1.0)
        ax.set_xlabel(xl), ax.set_ylabel(yl), ax.set_title(title, fontsize=10)
        fig.colorbar(im, ax=ax)
    fig.suptitle(f"{npz.parent.name}: peg expense against plain APR, {label} "
                 f"({int(z['n_paths'])} {paths_of(z)}, {z['ids_spec']}); star: {z['at_name']}"
                 + ("; grey: no fee meets the cap" if bp is None else "")
                 + ("" if mean else "\n(this file kept only the median of yb_apy: the ratio to the mean is about 10% lower)"),
                 fontsize=10)
    out = npz.with_name(npz.stem + "-peg" + tail + ".png")
    fig.savefig(out, dpi=110)
    return out


CMP = {"gm60_med": "median gm60", "gm60_adj_med": "median gm60 less the peg expense",
       "loss60": "losing 60-day windows", "market_med": "median market-marked APR over BTC", "apy_med": "median yb_apy",
       "apr": "mean yb_apy_trd_adj"}


def compare(npzs: list[Path], metric: str, fees_bp: list[float], first_on_x: bool = False, name: str = "",
            fee: str | float = "point") -> Path:
    """One metric of several heatmaps of the same grid (F4, Generator A, the real tape...), a row each: at fixed sweep
    fees, then at the point's own fee (fee "point", the default; or a number, bp), every cell at the same fee, all on one
    colour scale per row, since the levels differ between path sets. With fee "solved" the last column is each cell's
    solved fee instead, on its own scale (the cap cuts off the high values). For a single path the median is that
    path's value."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    zs = [np.load(f, allow_pickle=True) for f in npzs]
    ncol = len(fees_bp) + 1
    fig, axes = plt.subplots(len(zs), ncol, figsize=(4.2 * ncol + 1.2, 3.9 * len(zs) + 0.6), constrained_layout=True,
                             squeeze=False)
    for row, z, f in zip(axes, zs, npzs):
        a, b = str(z["a"]), str(z["b"])
        (X, xl), (Y, yl) = scaled(a, z["va"]), scaled(b, z["vb"])
        na, nb = len(X), len(Y)
        fees = np.asarray(z["fees"]) * 1e4
        maps = []
        for fb in fees_bp:
            j = int(np.argmin(abs(fees - fb)))
            maps.append((z[f"cell_{metric}"][:, j].reshape(na, nb).T * 100, f"at {fees[j]:.1f} bp"))
        if fee == "solved":
            maps.append((z[f"{metric}_at"].reshape(na, nb).T * 100, "at the fee where the cap binds"))
        else:
            bp = point_fee(f, z) if fee == "point" else float(fee)
            if bp is None:
                raise SystemExit(f"{f.name}: no fee for the point in the run's history: pass --fee <bp>")
            zf = at_fixed_fee(z, bp)
            maps.append((np.asarray(zf[f"{metric}_at"]).reshape(na, nb).T * 100,
                         f"at the point's fee, {bp:.1f} bp" if fee == "point" else f"at {bp:.1f} bp"))
        x0, y0 = scaled(a, np.array([float(z["at_a"])]))[0][0], scaled(b, np.array([float(z["at_b"])]))[0][0]
        if not first_on_x:
            (X, xl), (Y, yl), x0, y0 = (Y, yl), (X, xl), y0, x0
            maps = [(W.T, t) for W, t in maps]
        own = fee == "solved"  # the last column on its own scale
        fixed = maps[:-1] if own else maps
        lo, hi = min(np.nanmin(W) for W, _ in fixed), max(np.nanmax(W) for W, _ in fixed)
        label = f"{int(z['n_paths'])} {paths_of(z)}" if int(z["n_paths"]) > 1 else paths_of(z)
        for k, (ax, (W, t)) in enumerate(zip(row, maps)):
            ax.set_facecolor("0.85")
            last = own and k == len(maps) - 1
            im = mesh(ax, X, Y, W, cmap="jet", vmin=np.nanmin(W) if last else lo,
                               vmax=np.nanmax(W) if last else hi)
            if last:
                fig.colorbar(im, ax=ax, shrink=0.9)
            else:
                fixed_im = im
            ax.plot([x0], [y0], marker="*", color="w", ms=12, mec="k", mew=1.0)
            ax.set_title(f"{label}\n{t}" if k == 0 else t, fontsize=9)
            ax.set_xlabel(xl, fontsize=8)
            ax.set_ylabel(yl if k == 0 else "", fontsize=8)
        live = float(z[f"live_{metric}"]) if f"live_{metric}" in z.files else float("nan")
        fig.colorbar(fixed_im, ax=row[:-1] if own else row, shrink=0.9, label=f"% (live at 30 bp: {live:.2%})",
                     location="left", pad=0.02)
    fig.suptitle(f"{npzs[0].parent.name}: {CMP.get(metric, metric)} through {zs[0]['at_name']}, every other parameter "
                 f"there; a row per set of paths\n"
                 + ("fixed base fees on one colour scale per row (left), then each cell's fee solved on that set's own cap, "
                    "on its own scale (grey: no fee meets it)" if own else
                    "every cell at the same base fee in each panel (the last: the point's own fee), one colour scale per row")
                 + f"; star: {zs[0]['at_name']}", fontsize=10)
    out = npzs[0].parent / f"compare{'-' + name if name else ''}-{metric}.png"
    fig.savefig(out, dpi=100)
    return out


def show(npz: Path, block: bool = True, absolute: bool = False, first_on_x: bool = False, fee: str | float = "point"):
    """The heatmap in a window: zoom and pan from the toolbar, every metric of the cell under the cursor in the status
    bar, and a click on a cell opens its fee sweep (mean APR, the mask statistic against the cap, the secondary
    metrics) in a second window."""
    import matplotlib
    if "MPLBACKEND" not in os.environ:
        matplotlib.use("TkAgg")
    import matplotlib.pyplot as plt
    from space import decreasing_fit
    zv, bp, label, _ = view(npz, fee)
    z = np.load(npz, allow_pickle=True)  # the click view reads every sweep fee from the file itself
    fig, axes, g, X, Y, live, swapped = build(npz, zv, absolute, first_on_x, fixed_bp=bp, label=label)
    obj = str(z["objective"]) if "objective" in z.files else "trd_adj"
    a, b = str(z["a"]), str(z["b"])
    nb = len(z["vb"])
    fees = np.asarray(z["fees"]) * 1e4
    cap = float(z["cap"])
    name = lambda d, v: f"donation {v:.3f}%" if d == "donation" else f"{'RPF' if d == 'rpf' else d} {v:.3f}"  # noqa: E731

    def cell(x: float, y: float) -> tuple[int, int]:
        return int(np.argmin(np.abs(X - x))), int(np.argmin(np.abs(Y - y)))

    def where(i: int, j: int) -> str:  # the pair in its own order, whichever is across
        return (f"{name(a, Y[j])}, {name(b, X[i])}" if swapped else f"{name(a, X[i])}, {name(b, Y[j])}")

    def text(i: int, j: int) -> str:
        v = {k: w[j, i] for k, w in g.items()}
        if not np.isfinite(v["gain"]):
            return f"{where(i, j)}: no fee on the sweep meets the cap"
        tail = f" | worst-week TRD: worst 10% {v['q']:.1f}%, median {v['t7med']:.1f}%" if "q" in v else ""
        if absolute:
            trd = f" (yb_apy_trd_adj {v['trd']:.2f}%, peg expense {v['peg']:.2f}%/y)" if "trd" in v else ""
            return (f"{where(i, j)}: {v['gain']:.2f}% at {v['fee']:.0f} bp{trd} | losing 60d "
                    f"{v['loss60']:.1f}% | gm60 med {v['gm60']:.2f}% | market med {v['mkt']:.2f}%, p10 {v['p10']:.2f}%"
                    + tail)
        trd = f" (yb_apy_trd_adj {v['trd']:+.2f} pp, peg expense {v['peg']:.2f}%/y)" if "trd" in v else ""
        return (f"{where(i, j)}: {v['gain']:+.2f} pp vs live at {v['fee']:.0f} bp{trd} | losing 60d "
                f"{v['loss60']:.1f}% | gm60 med {v['gm60']:.2f}% | market med {v['mkt']:+.2f} pp, p10 {v['p10']:+.2f} pp "
                f"vs live" + tail)

    for ax in axes:
        ax.format_coord = lambda x, y: text(*cell(x, y))
    marks = [ax.plot([], [], marker="s", ms=9, mfc="none", mec="k", mew=1.5)[0] for ax in axes]

    def sweep(i: int, j: int) -> None:
        ia, jb = (j, i) if swapped else (i, j)
        c = ia * nb + jb  # the candidates run a over b
        f2 = plt.figure("fee sweep of a cell", figsize=(13, 4.2))
        f2.clf()
        ax1, ax2, ax3 = f2.subplots(1, 3)
        fee = g["fee"][j, i]
        r0 = (lambda k: 0.0) if absolute else (lambda k: live[k])  # noqa: E731
        ax1.plot(fees, (z["cell_apr"][c] - r0("apr")) * 100, "o-", ms=4, label="mean yb_apy_trd_adj")
        if absolute:
            ax1.axhline(live["apr"] * 100, color="C0", lw=0.8, ls="--", label=f"live's ({live['apr']:.2%})")
        if obj != "trd_adj":
            ax1.plot(fees, (z[f"cell_{OBJ_KEY[obj]}"][c] - r0("value")) * 100, "o-", ms=4, label=OBJECTIVES[obj])
            if absolute:
                ax1.axhline(live["value"] * 100, color="C1", lw=0.8, ls="--", label=f"live's ({live['value']:.2%})")
        if absolute or obj != "trd_adj":
            ax1.legend(fontsize=8)
        if not absolute:
            ax1.axhline(0, color="0.5", lw=0.8)
        ax1.set_title("%" if absolute else "vs live, pp", fontsize=10)
        q = z["cell_q"][c] * 100
        ax2.plot(fees, q, "o-", ms=4, label="worst 10% of paths (the mask)")
        ok = np.isfinite(q)
        if ok.sum() > 1:
            ax2.plot(fees[ok], decreasing_fit(q[ok]), "--", lw=1, label="its non-increasing fit")
        ax2.axhline(cap * 100, color="k", lw=1, label=f"the cap (live's): {cap:.1%}")
        if "cell_trd7_med" in z.files:
            ax2.plot(fees, z["cell_trd7_med"][c] * 100, "o-", ms=4,
                     label=f"the median path (live {live['trd7_med']:.1%})")
        ax2.set_title("worst-week TRD over paths, %", fontsize=10)
        ax2.legend(fontsize=8)
        for key, lab in (("cell_loss60", f"losing 60-day windows (live {live['loss60']:.1%})"),
                         ("cell_gm60_med", f"gm60 median (live {live['gm60_med']:.2%})"),
                         ("cell_market_med", f"market-marked median (live {live['market_med']:.2%})")):
            ax3.plot(fees, z[key][c] * 100, "o-", ms=4, label=lab)
        ax3.set_title("at each fee, %", fontsize=10)
        ax3.legend(fontsize=8)
        for ax in (ax1, ax2, ax3):
            ax.set_xscale("log")
            ax.set_xticks(fees[::2], [f"{f:.0f}" for f in fees[::2]])
            ax.minorticks_off()
            ax.set_xlabel("base fee, bp")
            if np.isfinite(fee):
                ax.axvline(fee, color="tab:red", lw=1, ls=":")
        f2.suptitle(text(i, j).replace(" | ", "\n", 1) + " (red dotted: the fee where the cap binds)", fontsize=9)
        f2.tight_layout()
        f2.canvas.draw_idle()
        f2.show()

    def on_click(event) -> None:
        tb = getattr(fig.canvas, "toolbar", None)
        if event.inaxes not in axes or event.button != 1 or (tb is not None and tb.mode):
            return  # outside the panels, or zooming / panning
        i, j = cell(event.xdata, event.ydata)
        for m in marks:
            m.set_data([X[i]], [Y[j]])
        fig.canvas.draw_idle()
        sweep(i, j)

    fig.canvas.mpl_connect("button_press_event", on_click)
    if block:
        plt.show()
    return fig, on_click


def main() -> None:
    from optimize import all_ids, days_of, evaluate, summarise
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    ap.add_argument("--at", default="best", help="'best', a history candidate (g25c1) or a JSON list of coordinates")
    ap.add_argument("--pair", default="rpf,donation")
    ap.add_argument("--range", default="0.2:0.9,0:0.01",
                    help="lo:hi of each of the pair, in parameter values; lo:hi:log for geometric spacing")
    ap.add_argument("--n", type=int, default=64, help="values per side")
    ap.add_argument("--source", default="", choices=["", "f4", "gena", "gena2y"],
                    help="the paths' generator (default: the run's); F4 over 2025-26: SCAN_WINDOW=2025-26")
    ap.add_argument("--ids", default="", help="paths (default: fresh F4 seeds 4001-5000, or every Generator A path)")
    ap.add_argument("--tag", default="")
    ap.add_argument("--hosts", default="")
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--workers", type=int, default=80)
    ap.add_argument("--stall", type=float, default=5400.0, help="s without a finished path before redispatching")
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--plot", action="store_true", help="only replot")
    ap.add_argument("--show", action="store_true",
                    help="open it in a window: values under the cursor, click a cell for its fee sweep")
    ap.add_argument("--first-on-x", action="store_true",
                    help="with --plot or --show: the pair's first dimension across (default: the second across)")
    ap.add_argument("--peg", action="store_true",
                    help="only the 1 x 3 of the peg expense, plain APR and their ratio (-peg.png)")
    ap.add_argument("--driver", action="store_true",
                    help="only the 2 x 2 of the RPF driver's own metrics (-driver.png; files with them)")
    ap.add_argument("--chain", action="store_true",
                    help="only the 2 x 2 from median yb_apy to the objectives on one scale (-chain.png)")
    ap.add_argument("--compare", help="only the comparison of heatmaps by tag ('' is the untagged one), e.g. ',gena,real':"
                    " compare-<metric>.png")
    ap.add_argument("--metrics", default="gm60_med,gm60_adj_med,loss60,market_med", help="with --compare")
    ap.add_argument("--compare-name", default="", help="with --compare: compare-<name>-<metric>.png")
    ap.add_argument("--at-fees", default="30,47.6,75.6,120", help="with --compare: the fixed fees, bp (nearest sweep fee)")
    ap.add_argument("--scale-like", help="with --plot: the colour ranges of the heatmap with this tag ('' for the "
                    "untagged one, F4), to compare by eye: -scale-<tag>.png")
    ap.add_argument("--fee", default="point",
                    help="the base fee the figures put every cell at: 'point' (default: the point's own fee, so only the "
                         "two scanned parameters change), a number in bp (-fee<bp>.png), or 'solved' (each cell's fee "
                         "solved within the tail cap, as the optimizer does: -solved.png)")
    ap.add_argument("--abs", action="store_true",
                    help="with --plot or --show: the metrics themselves, not their differences from live (-abs.png)")
    args = ap.parse_args()
    run = HERE / "results" / args.run
    cfg = json.loads((run / "config.json").read_text())
    use_bounds(cfg.get("bounds", ""))
    args.source = args.source or cfg["source"]
    args.ids = args.ids or ("all" if args.source == "gena" else "4001-5000")
    a, b = args.pair.split(",")
    stem = f"heatmap-{a}-{b}{'-' + args.tag if args.tag else ''}"
    npz = run / f"{stem}.npz"
    if args.compare is not None:
        files = [run / f"heatmap-{a}-{b}{'-' + t if t else ''}.npz" for t in args.compare.split(",")]
        for m in args.metrics.split(","):
            print(compare(files, m, [float(f) for f in args.at_fees.split(",")], args.first_on_x, args.compare_name,
                          args.fee))
        return
    if args.show:
        show(npz, absolute=args.abs, first_on_x=args.first_on_x, fee=args.fee)
        return
    if args.chain:
        print(chain(npz, args.first_on_x, args.fee))
        return
    if args.driver:
        print(drvplot(npz, args.first_on_x, args.fee))
        return
    if args.peg:
        print(peg(npz, args.first_on_x, fee=args.fee))
        return
    if args.plot:
        like = None if args.scale_like is None else run / f"heatmap-{a}-{b}{'-' + args.scale_like if args.scale_like else ''}.npz"
        print(plot(npz, args.abs, args.first_on_x, like, args.fee))
        return
    if a in COUPLED or b in COUPLED:
        raise SystemExit(f"{args.pair}: the EMA half-lives are coupled (slow from fast): use slices.py for them")
    dims = cfg["dims"].split(",")
    u0 = point(run, args.at)

    def axis(spec: str) -> np.ndarray:
        lo, hi, *how = spec.split(":")
        return (np.geomspace if how == ["log"] else np.linspace)(float(lo), float(hi), args.n)
    va, vb = map(axis, args.range.split(","))
    base = run_candidate(cfg, u0)  # the run's dims and its --fixed values
    cands = [{**base, PARAMS[a].key: float(x), PARAMS[b].key: float(y)} for x in va for y in vb]
    cands.append(run_live(cfg))
    keys = {k for c in cands for k in c}  # fxopt needs the same keys in every candidate: the others at live values
    live_of = {**DRIVER_FIXED, **{q.key: q.live for q in PARAMS.values()}}
    for c in cands:
        for k in keys - set(c):
            c[k] = live_of[k]
    fees = HEAT_FEES
    at = {d: base.get(PARAMS[d].key, PARAMS[d].live) for d in (a, b)}
    out = run / "eval" / stem
    out.mkdir(parents=True, exist_ok=True)
    gen_file = out / "grid.json"
    gen_file.write_text(json.dumps({"source": args.source, "candidates": cands, "fees": fees}))
    ids = all_ids(args.source, args.ids)
    print(f"{stem}: {len(cands)} candidates x {len(fees)} fees on {len(ids)} paths", flush=True)
    got = evaluate(gen_file, out, ids, args, run / "logs")
    A, T, ext = summarise(out, got, len(cands), len(fees), days_of(args.source), DRV_KEYS)
    np.savez_compressed(run / f"{stem}-paths.npz", ids=np.array(got), trd_adj=A.astype(np.float32),
                        trd7=T.astype(np.float32), fees=np.array(fees), va=va, vb=vb)
    q, kind = cfg["mask_q"], cfg.get("mask_stat", "pct")
    agg = aggregates(A, T, ext, q, kind)
    del A, T, ext
    j = fees.index(LIVE_FEE)
    cap = cfg["mask_rel"] * float(agg["q"][-1, j])
    obj = cfg.get("objective", "trd_adj")
    sol = solve(agg, fees, cap, obj)
    np.savez_compressed(npz, a=a, b=b, va=va, vb=vb, fees=np.array(fees), ids=np.array(got), n_paths=len(got),
                        ids_spec=args.ids, source=args.source, oracle=os.environ.get("SCAN_ORACLE", "binance"),
                        window=os.environ.get("SCAN_WINDOW", "2026"),
                        at_name=args.at, at_a=at[a], at_b=at[b], u0=np.array(u0),
                        describe=describe(dims, u0), mask_q=q, mask_stat=kind, mask_rel=cfg["mask_rel"], cap=cap,
                        objective=obj,
                        **{f"live_{k}": float(agg[k][-1, j]) for k in ("apr", *SEC, *DRV_SEC) if k in agg},
                        **{f"cell_{k}": v[:-1].astype(np.float32) for k, v in agg.items()}, **sol)
    shutil.rmtree(out, ignore_errors=True)
    print(plot(npz))
    print(plot(npz, absolute=True))
    print(chain(npz))
    print(peg(npz))
    if "rpf_prof_at" in np.load(npz).files:
        print(drvplot(npz))


if __name__ == "__main__":
    main()
