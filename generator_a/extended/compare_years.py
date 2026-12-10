"""Same-year Generator A against each real year, 2018 .. 2026 (the extended source, GENA_SOURCE=extended).

Per year the window starts on the Monday on or before 1 January and runs whole weeks to the year's end (2026: to the
last whole week before the data end, 2026-12-07). N seeds per year, and the real tape over the same window; BTC only.
Per path:
  volatility     annualised standard deviation of hourly and of daily log returns
  clustering     autocorrelation of |hourly log return| at 1 .. 168 h; the RPF driver's hot share: the share of hours
                 in which the 8 h EWMA variance rate of 1-minute log returns is at least k x its 10-day one (k 2.21, the
                 f4-drv best; 2.53, f4c-drv), after a 10-day warm-up
  swing-backs    variance ratios var(m-minute returns) / (m var(1-minute returns)), m = 5, 15, 60, and 1 s -> 60 s
  falls          episodes (merged within 14 days) of 72 h falls of 20/25/30/40% and of 30-day drops (below the trailing
                 30-day high) of 30/40%, as synth/cascade_compare.py counts them; the deepest of each; the rebound after
                 each 72 h fall of 20% or more (the 5-day high, as a share of the fall regained)
  newness        (generated) the largest share from one source week, the share placed at its own real time (the week
                 replayed where it happened), the longest stretch copied contiguously, distinct source weeks
  cleaning       the longest run of unchanged one-second closes, and the share of unchanged seconds

  cluster:  GENA_SOURCE=extended PYTHONPATH=<dir with calendar_blocks> python compare_years.py --run --seeds 50 --procs 24
  locally:  uv run python compare_years.py --report compare_years.json      -> compare_years.txt, compare_years-*.png
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

DAY = 86400
YEARS = range(2018, 2027)
LAGS = (1, 2, 4, 8, 12, 24, 48, 72, 120, 168)
FALLS = (-0.20, -0.25, -0.30, -0.40)
DROPS = (-0.30, -0.40)
SEP_H = 24 * 14
HOT_K = (2.21, 2.53)
VR_M = (5, 15, 60)


# ------------------------------------------------------------------ statistics (no generator import: usable locally)
def episodes(x, thr):
    idx = np.flatnonzero(np.isfinite(x) & (x <= thr))
    if not len(idx):
        return []
    groups = np.split(idx, np.flatnonzero(np.diff(idx) > SEP_H) + 1)
    return [int(g[np.argmin(x[g])]) for g in groups]


def drop30(lp):
    from numpy.lib.stride_tricks import sliding_window_view
    w = 720
    m = np.full(len(lp), np.nan)
    m[w - 1:] = sliding_window_view(lp, w).max(axis=1)
    return lp - m


def longest_run(mask):
    if not mask.any():
        return 0
    d = np.diff(np.r_[0, mask.astype(np.int8), 0])
    return int((np.flatnonzero(d == -1) - np.flatnonzero(d == 1)).max())


def stats(close: np.ndarray) -> dict:
    """close: BTC, one price per second (index 0 the window's start)."""
    import pandas as pd
    lp = np.log(close)
    lh = lp[::3600]
    rh = np.diff(lh)
    out = {"vol_h": float(rh.std() * np.sqrt(24 * 365)), "vol_d": float(np.diff(lp[::DAY]).std() * np.sqrt(365))}
    a = np.abs(rh) - np.abs(rh).mean()
    out["acf"] = [float(np.dot(a[:-k], a[k:]) / np.dot(a, a)) for k in LAGS]
    l1 = lp[::60]
    r1 = np.diff(l1)
    s = pd.Series(r1 ** 2)
    fast = s.ewm(halflife=8 * 60).mean().to_numpy()[59::60]
    slow = s.ewm(halflife=10 * 24 * 60).mean().to_numpy()[59::60]
    warm = 10 * 24
    for k in HOT_K:
        out[f"hot{k}"] = float(np.mean(fast[warm:] >= k * slow[warm:]))
    v1 = r1.var()
    for m in VR_M:
        out[f"vr{m}"] = float((l1[m:] - l1[:-m]).var() / (m * v1))
    r1s = np.diff(lp)
    out["vr1s60"] = float(v1 / (60 * r1s.var()))
    r72 = np.full(len(lh), np.nan)
    r72[72:] = lh[72:] - lh[:-72]
    d30 = drop30(lh)
    for x in FALLS:
        out[f"f{-round(x * 100)}"] = len(episodes(r72, np.log1p(x)))
    for x in DROPS:
        out[f"d{-round(x * 100)}"] = len(episodes(d30, np.log1p(x)))
    out["deep72"] = float(np.expm1(np.nanmin(r72)))
    out["deep30"] = float(np.expm1(np.nanmin(d30)))
    reb = []
    for j in episodes(r72, np.log1p(-0.20)):
        if j + 120 < len(lh):
            reb.append(float((lh[j:j + 121].max() - lh[j]) / -r72[j]))
    out["reb"] = reb
    z = r1s == 0
    out["flat_max_s"] = longest_run(z)
    out["flat_share"] = float(z.mean())
    return out


def newness(path) -> dict:
    L = path.lineage
    blocks, dur = L["blocks"], path.duration
    same = sum(b["source_end"] - b["source_start"] for b in blocks if b["source_start"] == b["generated_start"])
    run, best, prev = 0, 0, None
    for b in blocks:
        n = b["source_end"] - b["source_start"]
        run = run + n if prev is not None and b["source_start"] == prev else n
        best, prev = max(best, run), b["source_end"]
    return {"max_week_share": float(L["max_single_source_week_share"]), "own_time_share": same / dur,
            "longest_copy_days": best / DAY, "source_weeks": len(L["replay_share_by_source_week"])}


# ------------------------------------------------------------------ the cluster part
def window(year: int, history_end: int) -> tuple[int, int]:
    jan1 = datetime(year, 1, 1, tzinfo=timezone.utc)
    start = jan1 - timedelta(days=jan1.weekday())
    end = min(datetime(year + 1, 1, 1, tzinfo=timezone.utc), datetime.fromtimestamp(history_end - DAY, timezone.utc))
    return int(start.timestamp()), min((end - start).days // 7 * 7, 371)


def task(job: tuple[int, list[int]]) -> list[dict]:
    from calendar_blocks import generate
    from calendar_blocks import _constants as C
    from calendar_blocks._source import default_source
    year, seeds = job
    origin, days = window(year, C.HISTORY_END)
    rows = []
    for s in seeds:
        if s < 0:
            close = default_source().read(origin, origin + days * DAY + 1)[:, 0]
            rows.append({"year": year, "seed": s, **stats(close)})
        else:
            p = generate(origin, days, s, donors="same-year")
            rows.append({"year": year, "seed": s, **stats(p.close[:, 0]), **newness(p)})
            del p
        print(f"{year} seed {s} done", flush=True)
    return rows


def run(seeds: int, procs: int, out: Path) -> None:
    import multiprocessing as mp
    from calendar_blocks import _constants as C
    assert C.EXTENDED, "set GENA_SOURCE=extended"
    jobs = [(y, [-1]) for y in YEARS]
    jobs += [(y, list(range(a, min(seeds, a + 10)))) for y in YEARS for a in range(0, seeds, 10)]
    with mp.get_context("fork").Pool(procs) as pool:
        rows = [r for part in pool.imap_unordered(task, jobs) for r in part]
    out.write_text(json.dumps({"seeds": seeds, "lags": LAGS, "rows": rows}))
    print("written", out, len(rows), "rows")


# ------------------------------------------------------------------ the local report
REAL, GEN, GEN_BAND, INK, MUTED = "#1f2937", "#2563eb", "#bfdbfe", "#111827", "#6b7280"


def report(src: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    D = json.loads(src.read_text())
    rows = D["rows"]
    real = {r["year"]: r for r in rows if r["seed"] < 0}
    gen = {y: [r for r in rows if r["year"] == y and r["seed"] >= 0] for y in YEARS}
    q = lambda y, k: np.percentile([r[k] for r in gen[y]], [10, 50, 90])
    lines = [f"Same-year Generator A against each real year: {D['seeds']} paths a year; generated median [10th .. 90th "
             f"percentile] | real", ""]
    spec = [("vol_h", "volatility, hourly returns", "{:.2f}"), ("vol_d", "volatility, daily returns", "{:.2f}"),
            ("hot2.21", "hot share at 2.21x (8 h vs 10-day variance)", "{:.1%}"),
            ("hot2.53", "hot share at 2.53x", "{:.1%}"),
            ("vr5", "variance ratio, 5 min", "{:.3f}"), ("vr15", "variance ratio, 15 min", "{:.3f}"),
            ("vr60", "variance ratio, 60 min", "{:.3f}"), ("vr1s60", "variance ratio, 1 s -> 60 s", "{:.3f}"),
            ("f20", "72 h falls of 20%+", "{:.0f}"), ("f30", "72 h falls of 30%+", "{:.0f}"),
            ("deep72", "deepest 72 h fall", "{:+.0%}"), ("d30", "30-day drops of 30%+", "{:.0f}"),
            ("deep30", "deepest 30-day drop", "{:+.0%}"),
            ("flat_max_s", "longest run of unchanged 1 s closes, s", "{:.0f}"),
            ("flat_share", "unchanged 1 s closes", "{:.1%}")]
    for k, name, f in spec:
        lines.append(name)
        for y in YEARS:
            lo, med, hi = q(y, k)
            lines.append(f"  {y}  {f.format(med)} [{f.format(lo)} .. {f.format(hi)}] | {f.format(real[y][k])}")
    lines.append("acf of |hourly return|, lags " + ", ".join(map(str, LAGS)) + " h: generated median | real")
    for y in YEARS:
        g = np.median([r["acf"] for r in gen[y]], axis=0)
        lines.append(f"  {y}  " + " ".join(f"{v:.2f}" for v in g) + " | " + " ".join(f"{v:.2f}" for v in real[y]["acf"]))
    lines.append("rebound after 72 h falls of 20%+ (5-day high, share of the fall regained): generated median, n | real")
    for y in YEARS:
        g = [v for r in gen[y] for v in r["reb"]]
        lines.append(f"  {y}  {np.median(g) if g else float('nan'):.2f}, {len(g)} | "
                     + ", ".join(f"{v:.2f}" for v in real[y]["reb"]))
    lines.append("share of paths holding a 72 h fall at least as deep as the real year's deepest (within 1 pp)")
    for y in YEARS:
        lines.append(f"  {y}  {np.mean([r['deep72'] <= real[y]['deep72'] + 0.01 for r in gen[y]]):.0%}"
                     f" (real {real[y]['deep72']:+.0%})")
    lines.append("newness: generated median [10th .. 90th]")
    for k, name, f in [("max_week_share", "largest share from one source week", "{:.1%}"),
                       ("own_time_share", "share placed at its own real time", "{:.1%}"),
                       ("longest_copy_days", "longest stretch copied contiguously, days", "{:.0f}"),
                       ("source_weeks", "distinct source weeks", "{:.0f}")]:
        lines.append("  " + name)
        for y in YEARS:
            lo, med, hi = q(y, k)
            lines.append(f"    {y}  {f.format(med)} [{f.format(lo)} .. {f.format(hi)}]")
    out = src.with_suffix(".txt")
    out.write_text("\n".join(lines) + "\n")
    print(out)

    years = list(YEARS)
    # figure 1: clustering, small multiples
    fig, axes = plt.subplots(3, 3, figsize=(12, 9), sharex=True, sharey=True)
    for ax, y in zip(axes.flat, years):
        g = np.array([r["acf"] for r in gen[y]])
        lo, med, hi = np.percentile(g, [10, 50, 90], axis=0)
        ax.fill_between(LAGS, lo, hi, color=GEN_BAND, lw=0, label="generated, 10th-90th")
        ax.plot(LAGS, med, color=GEN, lw=2, label="generated, median")
        ax.plot(LAGS, real[y]["acf"], color=REAL, lw=2, ls="--", label="real")
        ax.set_xscale("log")
        ax.set_title(str(y), loc="left", fontsize=11, color=INK)
        ax.grid(color="#e5e7eb", lw=0.6)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    for ax in axes[-1]:
        ax.set_xlabel("lag, hours")
        ax.set_xticks([1, 4, 12, 24, 72, 168], ["1", "4", "12", "24", "72", "168"])
    for ax in axes[:, 0]:
        ax.set_ylabel("autocorrelation of |hourly return|")
    axes[0, 0].legend(frameon=False, fontsize=9)
    fig.suptitle(f"Volatility clustering by year: same-year Generator A ({D['seeds']} paths a year) against the real "
                 "year", x=0.01, ha="left", fontsize=13, color=INK)
    fig.tight_layout()
    fig.savefig(src.parent / (src.stem + "-clustering.png"), dpi=130)
    plt.close(fig)
    # figure 2: the per-year measures, real against the generated range
    panels = [("vol_h", "volatility, hourly returns", 1), ("hot2.21", "hot share at 2.21x, % of hours", 100),
              ("vr15", "variance ratio, 15 min", 1), ("deep72", "deepest 72 h fall, %", 100),
              ("deep30", "deepest 30-day drop, %", 100), ("max_week_share", "largest share from one week, %", 100)]
    fig, axes = plt.subplots(2, 3, figsize=(13, 7.5))
    x = np.arange(len(years))
    for ax, (k, name, sc) in zip(axes.flat, panels):
        lo, med, hi = np.array([q(y, k) for y in years]).T * sc
        ax.vlines(x, lo, hi, color=GEN_BAND, lw=8, label="generated, 10th-90th")
        ax.plot(x, med, "o", color=GEN, ms=7, label="generated, median")
        if k in real[years[0]]:
            ax.plot(x, [real[y][k] * sc for y in years], "D", color=REAL, ms=7, mfc="white", mew=2, label="real")
        ax.set_xticks(x, [str(y) for y in years], fontsize=8)
        ax.set_title(name, loc="left", fontsize=11, color=INK)
        ax.grid(axis="y", color="#e5e7eb", lw=0.6)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    axes[0, 0].legend(frameon=False, fontsize=9)
    fig.suptitle("Same-year Generator A against each real year", x=0.01, ha="left", fontsize=13, color=INK)
    fig.tight_layout()
    fig.savefig(src.parent / (src.stem + "-measures.png"), dpi=130)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--seeds", type=int, default=50)
    ap.add_argument("--procs", type=int, default=24)
    ap.add_argument("--out", type=Path, default=Path("compare_years.json"))
    ap.add_argument("--report", type=Path)
    args = ap.parse_args()
    if args.run:
        run(args.seeds, args.procs, args.out)
    if args.report:
        report(args.report)
    if not (args.run or args.report):
        sys.exit("--run or --report")


if __name__ == "__main__":
    main()
