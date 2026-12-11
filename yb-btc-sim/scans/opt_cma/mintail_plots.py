"""Figures for a minimum-tail run (optimize.py --minimize-tail): the search's progress by generation, and each path's
worst-week TRD by percentile for the chosen point, live (at 30 bp and at the point's fee) and the other min-tail runs'
picks (f4-drv's best when there are none) at their own fees.

    python scans/opt_cma/mintail_plots.py --run mintail-y2026-g1

Reads config.json, history.jsonl, best.json and driver-compare{,-gena}{,-paths}.npz (rows found by name); writes
progress.png and trd-percentile.png. The tail is the run's own (mask_q: the mean of the worst 100 - mask_q % of paths).
The per-path curves are at the sweep fee nearest each candidate's own fee (the paths files hold the sweep fees only).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
INK, MUTED, GRID = "#191919", "#6b6b6b", "#e4e3df"
POINT, LIVE, LIVE_FEE, DRV = "#6a4ce2", "#9aa0a6", "#e17055", "#00b894"


def style(ax) -> None:
    ax.grid(color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelcolor=INK)


def paths_label(cfg: dict) -> str:
    name = {"f4": "F4", "genay": "Gen A", "gena": "Gen A"}
    n = lambda ids: sum(int(b) - int(a) + 1 for a, b in (r.split("-") for r in ids.split(",")))  # noqa: E731
    s = f"{n(cfg['ids'])} {name.get(cfg['source'], cfg['source'])}"
    if cfg.get("source2"):
        s += f" + {n(cfg['ids2'])} {name.get(cfg['source2'], cfg['source2'])}"
    return s + " paths"


def progress(run: Path) -> Path:
    cfg = json.loads((run / "config.json").read_text())
    tail = f"the mean of the worst {100 - cfg['mask_q']:.0f}%"
    floor = f"the score at least {cfg['floor'] * 100:.0f}%" + (" on each source" if cfg.get("floor_each") else "")
    hist = [json.loads(s) for s in (run / "history.jsonl").read_text().splitlines()]
    live = json.loads((run / "best.json").read_text())["live"]["q"] * 100
    gens = sorted({r["gen"] for r in hist})
    best, med, share, best_now = [], [], [], np.inf
    for g in gens:
        rs = [r for r in hist if r["gen"] == g]
        ok = [r["q"] * 100 for r in rs if r.get("feasible")]
        best_now = min([best_now, *ok])
        best.append(best_now)
        med.append(np.median(ok) if ok else np.nan)
        share.append(100 * len(ok) / len(rs))
    fig, (a, b) = plt.subplots(2, 1, figsize=(9, 6.4), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
    a.plot(gens, med, color=POINT, lw=1, alpha=0.45, label="median of the generation's candidates at the floor")
    a.plot(gens, best, color=POINT, lw=2, drawstyle="steps-post", label="best so far")
    a.axhline(live, color=LIVE, lw=2, ls="--", label=f"live, 30 bp ({live:.1f}%)")
    a.set_ylabel(f"weekly tail ({tail}), %", color=INK)
    a.set_title(f"{run.name}: the lowest weekly tail with {floor}, by generation", color=INK, loc="left",
                fontsize=10.5)
    a.annotate(f"{best[-1]:.1f}%", (gens[-1], best[-1]), xytext=(4, 0), textcoords="offset points", color=INK, va="center")
    a.legend(frameon=False, loc="upper right")
    b.bar(gens, share, color=POINT, alpha=0.6, width=0.8)
    b.set_ylabel("at the floor, %", color=INK)
    b.set_xlabel(f"generation ({cfg['popsize']} candidates each, {paths_label(cfg)})", color=INK)
    b.set_ylim(0, 100)
    for ax in (a, b):
        style(ax)
    fig.tight_layout()
    out = run / "progress.png"
    fig.savefig(out, dpi=120)
    plt.close(fig)
    return out


def cvar(x: np.ndarray, q: float) -> float:
    x = np.sort(x[np.isfinite(x)])
    return float(x[-max(1, round(len(x) * (100 - q) / 100)):].mean())


def percentile(run: Path) -> Path:
    q = float(json.loads((run / "config.json").read_text())["mask_q"])
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    for ax, tag, title in zip(axes, ("", "-gena"), ("F4 2026, held-out paths 4001-5000", "Generator A 2026, paths 2001-2500")):
        z = np.load(run / f"driver-compare{tag}-paths.npz")
        meta = np.load(run / f"driver-compare{tag}.npz")
        names, own_fee = [str(s) for s in meta["names"]], meta["own_fee"] * 1e4
        T, fees = z["trd7"] * 100, z["fees"] * 1e4
        near = lambda f: int(np.argmin(np.abs(np.log(fees) - np.log(f))))  # noqa: E731
        live, k = T.shape[1] - 1, near(own_fee[0])
        others = [i for i, s in enumerate(names) if "(mintail-" in s] or [i for i, s in enumerate(names) if "(f4-drv)" in s]
        rows = [(0, k, POINT, 2, "-", f"{run.name} pick, {fees[k]:.1f} bp")]
        rows += [(i, near(own_fee[i]), DRV, 1.5, "-", f"{names[i].rsplit('(', 1)[1][:-1]} pick, {fees[near(own_fee[i])]:.1f} bp")
                 for i in others]
        rows += [(live, near(30), LIVE, 2, "-", "live, 30 bp"), (live, k, LIVE_FEE, 1.5, "--", f"live at {fees[k]:.1f} bp")]
        n = T.shape[0]
        x = (np.arange(n) + 0.5) / n * 100
        ax.axvspan(q, 100, color=GRID, alpha=0.6, lw=0)
        for c, j, col, lw, ls, name in rows:
            v = T[:, c, j]
            ax.plot(x, np.sort(v), color=col, lw=lw, ls=ls,
                    label=f"{name}: median {np.nanmedian(v):.1f}%, tail {cvar(v, q):.1f}%")
        ax.text((q + 100) / 2, 2, f"worst {100 - q:.0f}%\n(the tail)", ha="center", va="bottom", color=MUTED, fontsize=9)
        ax.set_title(title, color=INK, loc="left")
        ax.set_xlabel("percentile of paths", color=INK)
        ax.set_xlim(0, 100)
        ax.legend(frameon=False, loc="upper left", fontsize=9)
        style(ax)
    axes[0].set_ylabel("worst 7-day mean TRD on the path, %", color=INK)
    axes[0].set_ylim(0, 110)
    fig.suptitle(f"{run.name}: each path's worst week, sorted; each pick at the sweep fee nearest its own", color=INK,
                 x=0.01, ha="left")
    fig.tight_layout()
    out = run / "trd-percentile.png"
    fig.savefig(out, dpi=120)
    plt.close(fig)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    args = ap.parse_args()
    run = HERE / "results" / args.run
    print(progress(run))
    print(percentile(run))


if __name__ == "__main__":
    main()
