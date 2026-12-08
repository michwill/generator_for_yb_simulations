"""The distribution of the worst-week TRD over paths: a point against live, as worst week vs percentile of paths.

The worst week of a path is yb_trd_max_7d, its worst 7-day mean TRD. The mask is the mean of the worst 10% of these.

One row per set of paths:
- search: the run's own seeds, from its generation files (gen-0000 holds live, the point's generation the point);
- fresh: fresh F4 seeds, from worstweek-fresh.npz;
- gena: Generator A, from worstweek-gena.npz.
The last two are cut on the cluster from a heatmap's per-path file (the point's cell and live, every sweep fee):

    .venv/bin/python scans/opt_cma/worstweek.py --run f4-gm60-8d --cut fresh   # from heatmap-rpf-donation-paths.npz
    .venv/bin/python scans/opt_cma/worstweek.py --run f4-gm60-8d --cut gena    # from heatmap-rpf-donation-gena-paths.npz
    uv run python scans/opt_cma/worstweek.py --run f4-gm60-8d            # writes results/<run>/worstweek.png
    uv run python scans/opt_cma/worstweek.py --run f4-gm60-8d --show

In the cut rows the point is also drawn at its own solved fee there (its heatmap cell's), when that is another fee.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
LIVE_FEE = 0.003
COLORS = {"live": "#222222", "lo": "#7fb2e5", "hi": "#1f5fa8", "own": "#e07b00"}
# the rows cut from heatmaps: the heatmap's tag and the row's title
CUT_ROWS = {"fresh": ("", "fresh F4 seeds 4001-5000 (the slice's paths)"),
            "gena": ("gena", "Generator A: 22 starts x 50 seeds, 112 days")}


def curve(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    x = np.sort(x[np.isfinite(x)])
    return (np.arange(len(x)) + 0.5) / len(x) * 100, x * 100


def cvar(x: np.ndarray, q: float = 90) -> float:
    x = np.sort(x[np.isfinite(x)])
    return float(x[-int(np.ceil(len(x) * (100 - q) / 100)):].mean())


def fee_index(fees: np.ndarray, fee: float) -> int:
    i = int(np.argmin(abs(fees - fee)))
    if abs(fees[i] - fee) > 1e-6:
        raise SystemExit(f"{fee * 1e4:.1f} bp is not on the sweep {np.round(fees * 1e4, 1).tolist()}")
    return i


def heatmap_file(run: Path, tag: str, paths: bool = False) -> Path:
    return run / f"heatmap-rpf-donation{'-' + tag if tag else ''}{'-paths' if paths else ''}.npz"


def best_cell(z) -> int:
    """The heatmap candidate nearest the point: its RPF, the smallest donation."""
    return int(np.argmin(abs(z["va"] - float(z["at_a"])))) * len(z["vb"]) + int(np.argmin(abs(z["vb"] - float(z["at_b"]))))


def cut(run: Path, row: str) -> Path:
    """worstweek-<row>.npz: the per-path worst weeks of the point's cell and of live, from the heatmap's per-path file."""
    tag = CUT_ROWS[row][0]
    z = np.load(heatmap_file(run, tag), allow_pickle=True)
    p = np.load(heatmap_file(run, tag, paths=True))
    c = best_cell(z)
    out = run / f"worstweek-{row}.npz"
    np.savez_compressed(out, ids=p["ids"], fees=p["fees"], best=p["trd7"][:, c, :], live=p["trd7"][:, -1, :],
                        rpf=z["va"][c // len(z["vb"])], donation=z["vb"][c % len(z["vb"])])
    return out


def rows_of(run: Path, gen: int, c: int, fees: list[float]) -> list[dict]:
    """[{title, cap, series: [(key, label, x)]}] in plotting order."""
    best = json.loads((run / "best.json").read_text())
    g0, g = np.load(run / "gen-0000.npz"), np.load(run / f"gen-{gen:04d}.npz")
    rows = [{"title": "search seeds 1-1500 (the run's own paths)", "cap": best["cap"],
             "series": [("live", f"live @ {LIVE_FEE * 1e4:.0f} bp", g0["trd7"][:, -1, fee_index(g0["fees"], LIVE_FEE)])]
             + [(k, f"point @ {f * 1e4:.1f} bp", g["trd7"][:, c, fee_index(g["fees"], f)]) for k, f in zip(("lo", "hi"), fees)]}]
    for row, (tag, title) in CUT_ROWS.items():
        f = run / f"worstweek-{row}.npz"
        if not f.exists():
            continue
        w, hz = np.load(f), np.load(heatmap_file(run, tag), allow_pickle=True)
        series = [("live", f"live @ {LIVE_FEE * 1e4:.0f} bp", w["live"][:, fee_index(w["fees"], LIVE_FEE)])]
        series += [(k, f"point @ {x * 1e4:.1f} bp", w["best"][:, fee_index(w["fees"], x)]) for k, x in zip(("lo", "hi"), fees)]
        own = float(hz["fee"][best_cell(hz)])
        if np.isfinite(own):
            j = int(np.argmin(abs(w["fees"] - own)))  # its solved fee, to the nearest sweep fee
            if all(abs(w["fees"][j] - x) > 1e-6 for x in fees):
                series.append(("own", f"point @ {w['fees'][j] * 1e4:.1f} bp (solved here)", w["best"][:, j]))
        rows.append({"title": f"{title}, {len(w['ids'])} paths", "cap": float(hz["cap"]), "series": series})
    return rows


def build(run: Path, gen: int, c: int, fees: list[float]):
    import matplotlib.pyplot as plt

    best = json.loads((run / "best.json").read_text())
    rows = rows_of(run, gen, c, fees)
    fig, axes = plt.subplots(len(rows), 2, figsize=(13, 5.2 * len(rows)), constrained_layout=True, squeeze=False)
    for r, (ax0, ax1) in zip(rows, axes):
        for key, label, x in r["series"]:
            p, y = curve(x)
            lab = f"{label}: median {np.median(y):.1f}%, worst-10% mean {cvar(x):.1%}"
            for ax in (ax0, ax1):
                ax.plot(p, y, color=COLORS[key], lw=2, label=lab)
        for ax in (ax0, ax1):
            ax.grid(alpha=0.3)
            ax.set_xlabel("percentile of paths (100 = the worst path)")
            ax.set_ylabel("worst-week TRD, %")
        ax1.axhline(r["cap"] * 100, color="#c00000", ls="--", lw=1.5,
                    label=f"cap on the worst-10% mean: {r['cap']:.1%}")
        ax0.set_xlim(0, 90)
        ax0.set_ylim(0, max(np.interp(90, *curve(x)) for _, _, x in r["series"]) * 1.05)
        ax0.set_title(f"{r['title']}\nthe best 90% of paths", fontsize=10)
        ax1.set_xlim(90, 100)
        ax1.set_ylim(min(np.interp(90, *curve(x)) for _, _, x in r["series"]) * 0.9, None)
        ax1.set_title(f"{r['title']}\nthe worst 10%: the paths the mask averages", fontsize=10)
        ax0.legend(fontsize=8, loc="upper left")
        ax1.legend(fontsize=8, loc="upper left")
    fig.suptitle(f"{run.name} g{gen}c{c}: {best['best'].get('describe', '')}\n"
                 "worst-week TRD (the worst 7-day mean TRD of each path) by percentile of paths, against live",
                 fontsize=10)
    return fig


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    ap.add_argument("--at", default="best", help="'best' or a history candidate (g105c10)")
    ap.add_argument("--fees", default="0.0037798,0.0047622", help="two sweep fees for the point (around its solved fee)")
    ap.add_argument("--cut", choices=list(CUT_ROWS), help="only cut worstweek-<row>.npz from its heatmap (on the cluster)")
    ap.add_argument("--show", action="store_true")
    args = ap.parse_args()
    run = HERE / "results" / args.run
    if args.cut:
        print(cut(run, args.cut))
        return
    if args.at == "best":
        b = json.loads((run / "best.json").read_text())["best"]
        gen, c = b["gen"], b["c"]
    else:
        gen, c = map(int, args.at[1:].split("c"))
    fees = [float(f) for f in args.fees.split(",")]
    if args.show:
        os.environ.setdefault("MPLBACKEND", "TkAgg")
    else:
        import matplotlib
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig = build(run, gen, c, fees)
    png = run / "worstweek.png"
    fig.savefig(png, dpi=110)
    print(png)
    if args.show:
        plt.show()


if __name__ == "__main__":
    main()
