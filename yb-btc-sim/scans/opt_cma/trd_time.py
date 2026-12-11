"""How often and for how long the redemption discount (TRD) is on: the real tape against F4 and same-year Generator A
paths of a calendar year, for a driver point and live (pps_trace.candidates: the run's best at its own fee, live at
30 bp). Each path runs once with both candidates, each replayed with a full trace (fxopt shiftclick); per path and
candidate, from the hourly TRD = 1 - redemption / pricePerShare:
  mean          the time average of TRD (clipped at 0), %
  share>x       the share of hours with TRD above 1%, 5%, 10%
  longest>x     the longest unbroken stretch above 1% and above 5%, days
  episodes>5    stretches above 5% (merged across gaps under a day)
  peak          the highest hourly TRD
Paths: id 0 the real tape, F4 seeds (--f4) and Generator A seeds + 1 (--gena), SCAN_WINDOW=y<year> (the per-year runs'
paths; Generator A needs the cluster's extended source and SCAN_KLINES).

  cluster: SCAN_WINDOW=y2026 SCAN_KLINES=~/data/gena-native-ext python trd_time.py --run f4-drv --f4 4001-4060 \\
               --gena 2001-2060 --procs 24
  locally: uv run python trd_time.py --report results/trd-time/trd-time-f4-drv-y2026.json
"""
from __future__ import annotations

import os

os.environ.setdefault("SCAN_END", "1205")

import argparse  # noqa: E402
import json  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "results" / "trd-time"
KEYS = ("t", "token0", "token1", "total_supply", "p_cex", "yb_debt", "yb_collateral_lp", "yb_lt_stable_balance",
        "yb_growth_par", "yb_initialized", "yb_par_valid")


def runs(mask: np.ndarray) -> np.ndarray:
    d = np.diff(np.r_[0, mask.astype(np.int8), 0])
    return np.flatnonzero(d == -1) - np.flatnonzero(d == 1)


def stats(trd: np.ndarray) -> dict:
    """trd: hourly TRD (fraction)."""
    t = np.clip(trd, 0, None)
    out = {"mean": float(t.mean()), "peak": float(t.max())}
    for x in (0.01, 0.05, 0.10):
        out[f"share{round(x * 100)}"] = float((t > x).mean())
    for x in (0.01, 0.05):
        r = runs(t > x)
        out[f"longest{round(x * 100)}"] = float(r.max() / 24) if len(r) else 0.0
    above = np.flatnonzero(t > 0.05)
    out["episodes5"] = int(1 + np.sum(np.diff(above) > 24)) if len(above) else 0
    return out


def one(task: tuple[str, int, int]) -> dict:
    """One path: build it, run both candidates, trace each, return the TRD statistics."""
    import evaluate as E
    from gridscan import write_inputs
    from runner import FXOPT_CMD, SCRATCH
    src, i, workers = task
    E.GEN["source"] = src
    work = SCRATCH / f"trdtime-{src}-{i:04d}-{os.getpid()}"
    shutil.rmtree(work, ignore_errors=True)
    try:
        win, S = E.build_path(i)
        tape, feed, template = write_inputs(win, S, work / "inputs")
        del S
        cfg = work / "run.toml"
        cfg.write_text(E.config(win, tape, feed, template, f"trdtime-{i}", workers))
        env = {**os.environ, "MPLBACKEND": "Agg"}
        subprocess.run(FXOPT_CMD + ["run", str(cfg), "--output", str(work / "run")], check=True, capture_output=True,
                       env=env)
        row = {"source": src, "id": i}
        for k in range(len(E.GEN["candidates"])):
            tdir = work / f"trace-{k}"
            subprocess.run(FXOPT_CMD + ["shiftclick", str(work / "run"), "--ordinal", str(k), "--output", str(tdir),
                                        "--trace-interval", "100"], check=True, capture_output=True, env=env)
            rows = json.loads(next(tdir.rglob("*.trace.json")).read_text())
            a = {key: np.array([r[key] for r in rows], dtype=float) for key in KEYS}
            ok = (a["yb_initialized"] > 0) & (a["yb_par_valid"] > 0)
            a = {key: v[ok] for key, v in a.items()}
            hour = np.unique(((a["t"] - a["t"][0]) // 3600).astype(int), return_index=True)[1]
            px = a["p_cex"]
            redeem = (a["yb_collateral_lp"] * (a["token0"] + px * a["token1"]) / a["total_supply"] - a["yb_debt"]
                      + a["yb_lt_stable_balance"]) / px
            redeem /= redeem[0]
            pps = a["yb_growth_par"] / a["yb_growth_par"][0]
            row[f"c{k}"] = stats((1 - redeem / pps)[hour])
        return row
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run(args) -> Path:
    import multiprocessing as mp
    import evaluate as E
    from gridscan import WIN, WINDOW, Library
    from pps_trace import candidates
    from runner import EVALUATOR, evaluator_wrapper
    from runner import parse_ids
    names, cands = candidates(args.run)
    if args.variants:  # the point with live's re-peg settings, one group at a time (what makes it differ from live)
        b = cands[0]
        for label, over in (("live step limits (12 -> 30 bp a step, pool cap 0.16% -> 0.6%)",
                             {"policy_params.7": 0.003, "pool.adjustment_step_max": 0.006}),
                            ("live step limits, EMAs and trend gate",
                             {"policy_params.7": 0.003, "pool.adjustment_step_max": 0.006, "policy_params.4": 7200.0,
                              "policy_params.5": 18000.0, "policy_params.6": 0.0042}),
                            ("at 30 bp", {"policy_params.0": 0.003})):
            names.append(f"the point with {label}")
            cands.append({**b, **over})
    E.GEN.update({"source": "f4", "candidates": cands, "fees": []})
    E.POLICY, E.WRAPPER = None, evaluator_wrapper(EVALUATOR)
    E.LIB = Library.load(WIN)  # before forking
    tasks = [("f4", 0, args.workers)]
    tasks += [("f4", i, args.workers) for i in parse_ids(args.f4)] if args.f4 else []
    tasks += [("genay", i, args.workers) for i in parse_ids(args.gena)] if args.gena else []
    rows = []
    with mp.get_context("fork").Pool(args.procs) as pool:
        for r in pool.imap_unordered(one, tasks):
            rows.append(r)
            print(f"{r['source']} {r['id']}: mean TRD {r['c0']['mean']:.2%} / live {r['c1']['mean']:.2%}", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / f"trd-time-{args.run}-{WINDOW}{'-' + args.tag if args.tag else ''}.json"
    f.write_text(json.dumps({"names": names, "window": WINDOW, "rows": rows}))
    return f


def report(f: Path) -> None:
    D = json.loads(f.read_text())
    names, rows = D["names"], D["rows"]
    groups = [("real tape", [r for r in rows if r["id"] == 0 and r["source"] == "f4"]),
              ("F4", [r for r in rows if r["id"] > 0 and r["source"] == "f4"]),
              ("Generator A", [r for r in rows if r["source"] == "genay"])]
    spec = [("mean", "average TRD, %", 100, "{:.1f}"), ("share1", "hours above 1%, %", 100, "{:.0f}"),
            ("share5", "hours above 5%, %", 100, "{:.0f}"), ("share10", "hours above 10%, %", 100, "{:.0f}"),
            ("longest1", "longest stretch above 1%, days", 1, "{:.0f}"),
            ("longest5", "longest stretch above 5%, days", 1, "{:.0f}"),
            ("episodes5", "stretches above 5%", 1, "{:.0f}"), ("peak", "peak TRD, %", 100, "{:.0f}")]
    lines = [f"How often and how long TRD is on, {D['window']}: median [10th .. 90th percentile] over paths "
             f"(the real tape: its one value)", ""]
    for k, name in enumerate(names):
        lines.append(f"{name}")
        lines.append(f"  {'':34s}" + "".join(f"{g:>24s}" for g, _ in groups))
        for key, label, sc, fmt in spec:
            cells = []
            for g, rs in groups:
                v = np.array([r[f"c{k}"][key] for r in rs]) * sc
                if not len(v):
                    cells.append(f"{'':>24s}")
                elif len(v) == 1:
                    cells.append(f"{fmt.format(v[0]):>24s}")
                else:
                    lo, med, hi = np.percentile(v, [10, 50, 90])
                    cells.append(f"{fmt.format(med) + ' [' + fmt.format(lo) + ' .. ' + fmt.format(hi) + ']':>24s}")
            lines.append(f"  {label:34s}" + "".join(cells))
        lines.append(f"  {'paths':34s}" + "".join(f"{len(rs):>24d}" for _, rs in groups))
        lines.append("")
    out = f.with_suffix(".txt")
    out.write_text("\n".join(lines) + "\n")
    print(out.read_text())


def plot(f: Path) -> Path:
    """Per path, the hours above 5% and the longest stretch above 5%, by source and candidate (the point, live and,
    when present, the point with live's re-peg settings); the real tape as a diamond."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    D = json.loads(f.read_text())
    names, rows = D["names"], D["rows"]
    shown = [0, 1] + ([3] if len(names) > 3 else [])
    colors = {0: "#6a4ce2", 1: "#9aa0a6", 3: "#00b894"}
    short = {0: "the point", 1: "live", 3: "the point with live's step limits, EMAs and trend gate"}
    groups = [("F4", "f4"), ("Generator A", "genay")]
    real = next(r for r in rows if r["id"] == 0 and r["source"] == "f4")
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.5))
    rng = np.random.default_rng(0)
    for ax, (key, title, sc) in zip(axes, (("share5", "share of hours with TRD above 5%, %", 100),
                                          ("longest5", "longest stretch with TRD above 5%, days", 1))):
        for g, (gname, src) in enumerate(groups):
            rs = [r for r in rows if r["source"] == src and r["id"] > 0]
            for j, k in enumerate(shown):
                x0 = g + (j - (len(shown) - 1) / 2) * 0.25
                v = np.array([r[f"c{k}"][key] for r in rs]) * sc
                ax.scatter(x0 + rng.uniform(-0.07, 0.07, len(v)), v, s=14, color=colors[k], alpha=0.55, lw=0,
                           label=short[k] if g == 0 else None)
                ax.hlines(np.median(v), x0 - 0.1, x0 + 0.1, color="#191919", lw=2)
        for j, k in enumerate(shown):
            ax.scatter(2 + (j - (len(shown) - 1) / 2) * 0.25, real[f"c{k}"][key] * sc, marker="D", s=60,
                       color="white", edgecolor=colors[k], lw=2)
        ax.set_xticks([0, 1, 2], ["F4 paths", "Generator A paths", "real tape"])
        ax.set_title(title, loc="left", fontsize=11)
        ax.grid(axis="y", color="#e4e3df", lw=0.6)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    axes[0].legend(frameon=False, fontsize=9, loc="upper left")
    fig.suptitle(f"How long the redemption discount lasts, {D['window'][1:]}: {names[0]}; black bars: medians",
                 x=0.01, ha="left", fontsize=12)
    fig.tight_layout()
    png = f.with_suffix(".png")
    fig.savefig(png, dpi=130)
    plt.close(fig)
    return png


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", default="f4-drv")
    ap.add_argument("--f4", default="")
    ap.add_argument("--gena", default="")
    ap.add_argument("--procs", type=int, default=24)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--variants", action="store_true", help="add the point with live's step limits, EMAs, fee")
    ap.add_argument("--tag", default="")
    ap.add_argument("--report", type=Path)
    args = ap.parse_args()
    sys.path.insert(0, str(HERE))
    sys.path.insert(0, str(HERE.parent / "lib"))
    if args.report:
        report(args.report)
        print(plot(args.report))
        return
    report(run(args))


if __name__ == "__main__":
    main()
