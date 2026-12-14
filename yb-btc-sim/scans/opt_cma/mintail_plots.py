"""Figures for a minimum-tail run (optimize.py --minimize-tail): the search's progress by generation, and each path's
worst-week TRD by percentile for the chosen point, live (as it runs, at 30 bp) and the other min-tail runs'
picks (f4-drv's best when there are none) at their own fees.

    python scans/opt_cma/mintail_plots.py --run mintail-y2026-g1
    python scans/opt_cma/mintail_plots.py --run mintail-y2026-fg75-f15 --vs mintail-y2026-fg75

Reads config.json, history.jsonl, best.json and driver-compare{,-gena}{,-paths}.npz (rows found by name); writes
progress.png and trd-percentile.png. --vs: the best candidate so far of each run by generation (the lowest tail at the
floor), its tail, median gm60 and mean APY at its own fee on each source of the search, against live
(progress-vs-<other>.png; two-source runs). The tail is the run's own (mask_q: the mean of the worst 100 - mask_q % of paths).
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
POINT, LIVE, DRV = "#6a4ce2", "#9aa0a6", "#00b894"
OTHERS = (DRV, "#e1a100")  # the other runs' picks, in this order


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
    tail = (f"sqrt(best-50% mean x best-{cfg['mask_q']:.0f}% mean)" if cfg.get("mask_stat") == "geobody"
            else f"the mean of the best {cfg['mask_q']:.0f}%" if cfg.get("mask_stat") == "body"
            else f"the mean of the worst {100 - cfg['mask_q']:.0f}%")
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


def cvar(x: np.ndarray, q: float, kind: str = "cvar") -> float:
    """The run's statistic of one set of paths: the mean of the worst 100 - q % (cvar) or of the best q % (body)."""
    x = np.sort(x[np.isfinite(x)])
    if kind == "geobody":
        return float(np.sqrt(cvar(x, 50.0, "body") * cvar(x, q, "body")))
    if kind == "body":
        return float(x[:max(1, int(np.ceil(len(x) * q / 100)))].mean())
    return float(x[-max(1, round(len(x) * (100 - q) / 100)):].mean())


def percentile(run: Path) -> Path:
    cfg = json.loads((run / "config.json").read_text())
    q, kind = float(cfg["mask_q"]), cfg.get("mask_stat", "cvar")
    span, what = (((0, q), f"best {q:.0f}%\n(the body)") if kind == "body" else
                  ((0, q), f"best 50% and {q:.0f}%\n(geometric mean)") if kind == "geobody" else
                  ((q, 100), f"worst {100 - q:.0f}%\n(the tail)"))
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    for ax, tag, title in zip(axes, ("", "-gena"), ("F4 2026, held-out paths 4001-5000", "Generator A 2026, paths 2001-2500")):
        z = np.load(run / f"driver-compare{tag}-paths.npz")
        meta = np.load(run / f"driver-compare{tag}.npz")
        names, own_fee = [str(s) for s in meta["names"]], meta["own_fee"] * 1e4
        T, fees = z["trd7"] * 100, z["fees"] * 1e4
        near = lambda f: int(np.argmin(np.abs(np.log(fees) - np.log(f))))  # noqa: E731
        live, k = T.shape[1] - 1, near(own_fee[0])
        others = ([i for i, s in enumerate(names) if "(mintail-" in s or "(minbody-" in s or "(mingeo-" in s]
                  or [i for i, s in enumerate(names) if "(f4-drv)" in s])
        short = lambda r: r.replace("minbody-y2026-", "").replace("mintail-y2026-", "").replace("mingeo-y2026-", "geo-")  # noqa: E731  (legend room)
        rows = [(0, k, POINT, 2, "-", f"{short(run.name)} pick, {fees[k]:.1f} bp")]
        rows += [(i, near(own_fee[i]), col, 1.5, "-", f"{short(names[i].rsplit('(', 1)[1][:-1])} pick, {fees[near(own_fee[i])]:.1f} bp")
                 for i, col in zip(others, OTHERS)]
        # live only as it runs: at another fee it is a different design (at 60 bp: about a third of the yield)
        rows += [(live, near(30), LIVE, 2, "-", "live, 30 bp")]
        n = T.shape[0]
        x = (np.arange(n) + 0.5) / n * 100
        ax.axvspan(*span, color=GRID, alpha=0.6, lw=0)
        for c, j, col, lw, ls, name in rows:
            v = T[:, c, j]
            ax.plot(x, np.sort(v), color=col, lw=lw, ls=ls,
                    label=f"{name}: median {np.nanmedian(v):.1f}%, {'body' if kind == 'body' else 'geo' if kind == 'geobody' else 'tail'} "
                          f"{cvar(v, q, kind):.1f}%")
        ax.text(sum(span) / 2, 2, what, ha="center", va="bottom", color=MUTED, fontsize=9)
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


def best_so_far(run: Path) -> tuple[list[int], list[dict]]:
    """By generation, the feasible candidate with the lowest tail so far."""
    hist = [json.loads(s) for s in (run / "history.jsonl").read_text().splitlines()]
    gens, rows, best = sorted({r["gen"] for r in hist}), [], None
    for g in gens:
        for r in hist:
            if r["gen"] == g and r.get("feasible") and (best is None or r["q"] < best["q"]):
                best = r
        rows.append(best)
    keep = [i for i, r in enumerate(rows) if r is not None]  # none feasible yet in the first generations
    return [gens[i] for i in keep], [rows[i] for i in keep]


def versus(run: Path, other: Path) -> Path:
    cfg = json.loads((run / "config.json").read_text())
    b = json.loads((run / "best.json").read_text())
    live = {("q", 1): b["live"]["q_1"], ("q", 2): b["live"]["q_2"], ("gm60", 1): b["live"]["gm60_med"],
            ("gm60", 2): b["live2"]["gm60_med"], ("apy", 1): b["live"]["apy"], ("apy", 2): b["live2"]["apy"]}
    key = {("q", 1): "q_1", ("q", 2): "q_2", ("gm60", 1): "gm60_med_at_fee", ("gm60", 2): "gm60_med_at_fee_2",
           ("apy", 1): "apy_at_fee", ("apy", 2): "apy_at_fee_2"}
    floor = lambda d: json.loads((d / "config.json").read_text())["floor"] * 100  # noqa: E731
    runs = [(run, f"{run.name} (floor {floor(run):g}%)", POINT, 2.2), (other, f"{other.name} (floor {floor(other):g}%)",
                                                                       DRV, 1.6)]
    data = {d: best_so_far(d) for d, *_ in runs}
    what = (f"weekly TRD (sqrt(best-50% x best-{cfg['mask_q']:.0f}% means)), %" if cfg.get("mask_stat") == "geobody"
            else f"weekly TRD (the mean of the best {cfg['mask_q']:.0f}%), %" if cfg.get("mask_stat") == "body"
            else f"weekly tail (the mean of the worst {100 - cfg['mask_q']:.0f}%), %")
    cols = [("q", what), ("gm60", "gm60 (median), %"),
            ("apy", "APY (mean), %")]
    name = {"f4": "F4", "genay": "Generator A"}
    srcs = [(1, f"{name.get(cfg['source'], cfg['source'])} (search paths)"),
            (2, f"{name.get(cfg['source2'], cfg['source2'])} (search paths)")]
    fig, ax = plt.subplots(2, 3, figsize=(14, 7.2), sharex=True)
    xmax = max(max(g) for g, _ in data.values()) + 4
    for i, (src, sname) in enumerate(srcs):
        for j, (m, mname) in enumerate(cols):
            a = ax[i, j]
            for d, label, col, lw in runs:
                gens, rows = data[d]
                y = [r[key[(m, src)]] * 100 for r in rows]
                a.plot(gens, y, color=col, lw=lw, drawstyle="steps-post", label=label)
                a.annotate(f"{y[-1]:.1f}", (gens[-1], y[-1]), xytext=(4, 0), textcoords="offset points", va="center",
                           fontsize=9, color=INK)
            a.axhline(live[(m, src)] * 100, color=LIVE, lw=1.4, ls="--", label="live, 30 bp")
            a.annotate(f"live {live[(m, src)] * 100:.1f}", (xmax, live[(m, src)] * 100), xytext=(0, -3),
                       textcoords="offset points", ha="right", va="top", fontsize=9, color=MUTED)
            if i == 0:
                a.set_title(mname, fontsize=11, color=INK, loc="left")
            if j == 0:
                a.set_ylabel(sname, color=INK)
            if i == 1:
                a.set_xlabel("generation", color=INK)
            a.set_xlim(0, xmax)
            style(a)
    h, lab = ax[0, 0].get_legend_handles_labels()
    fig.suptitle("The best candidate so far (the lowest tail at the floor on each source), at its own fee", x=0.01,
                 y=0.99, ha="left", color=INK)
    fig.legend(h, lab, frameon=False, ncol=3, loc="upper left", fontsize=10, bbox_to_anchor=(0.005, 0.955))
    fig.tight_layout(rect=(0, 0, 1, 0.91))
    out = run / f"progress-vs-{other.name}.png"
    fig.savefig(out, dpi=115)
    plt.close(fig)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    ap.add_argument("--vs", default="", help="another two-source run: the best so far of both, by generation")
    args = ap.parse_args()
    run = HERE / "results" / args.run
    print(progress(run))
    print(percentile(run))
    if args.vs:
        print(versus(run, HERE / "results" / args.vs))


if __name__ == "__main__":
    main()
