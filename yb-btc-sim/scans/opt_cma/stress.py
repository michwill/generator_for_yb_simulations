"""Stress windows: the real tapes ending at each day of the late-2026 drop.

Does a policy end deep at the real drop consistently, or only at some end dates and fees (a coin flip)? No F4 path ends
in a drop like the real one (BTC -28% over the last 14 days of the window, 43% under its 30-day high), so a TRD limit
scored on F4 cannot see it. Here each candidate of driver.py --set compare (the run's point, the other runs' best
points, live) runs on the real tapes, Binance and Pyth, over 2026 and 2025-26, with the window ending at each end date
(SCAN_END): every day 00:00 from 2026-11-10 to 12-04, 12:00 on 12-03 .. 12-05, and 12-05 20:00, the end of the data.

Each window is one driver.py run on one blade (--ids 0 --no-report); the lean files are then collected into
results/<run>/stress-<set>.npz, per tape x end x candidate (live last) x fee: the TRD at the window's end, the worst
week's TRD, and (live at 30 bp only) gm60_adj, gm60 and the mean APY at fundamental value (yb_apy). The per-window files
are deleted once collected.

  .venv/bin/python scans/opt_cma/stress.py --run f4-drv-soft --hosts blade-a3,blade-a4,...
  uv run python scans/opt_cma/stress.py --run f4-drv-soft --report       # table (.txt) and figure (.png)
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
TAPES = [("2026", "binance"), ("2026", "pyth"), ("2025-26", "binance"), ("2025-26", "pyth")]
ENDS = ([f"11{d:02d}" for d in range(10, 31)] + [f"12{d:02d}" for d in range(1, 5)]
        + ["120312", "120412", "120512", "1205"])
SEC = ("gm60_adj_med", "gm60_med", "apy")  # cell_* of the lean files (medians / mean over one path: its value)


def end_ts(end: str) -> int:
    if end == "1205":
        return 1796500800
    return int(dt.datetime(2026, int(end[:2]), int(end[2:4]), int(end[4:6] or 0), tzinfo=dt.timezone.utc).timestamp())


def stem(set_: str, window: str, oracle: str, end: str) -> str:
    return f"driver-{set_}-stress-{window}-{oracle}-{end}"


def run_all(args, run: Path) -> None:
    jobs = [(w, o, e) for w, o in TAPES for e in args.ends]
    todo = [j for j in jobs if not (run / f"{stem(args.set, *j)}.npz").exists()]
    print(f"{len(jobs)} windows, {len(todo)} to run on {len(args.hosts)} hosts", flush=True)
    lock, failed = threading.Lock(), []

    def worker(host: str) -> None:
        while True:
            with lock:
                if not todo:
                    return
                w, o, e = todo.pop(0)
            env = {**os.environ, "SCAN_WINDOW": w, "SCAN_ORACLE": o, "SCAN_END": e}
            cmd = [sys.executable, str(HERE / "driver.py"), "--run", args.run, "--set", args.set, "--ids", "0",
                   "--tag", f"stress-{w}-{o}-{e}", "--hosts", host, "--procs", "1", "--workers", str(args.workers),
                   "--no-report"]
            p = subprocess.run(cmd, env=env, capture_output=True, text=True)
            ok = p.returncode == 0 and (run / f"{stem(args.set, w, o, e)}.npz").exists()
            with lock:
                print(f"{dt.datetime.now(dt.timezone.utc):%H:%M:%S} {host}: {w} {o} {e} {'ok' if ok else 'FAILED'}", flush=True)
                if not ok:
                    failed.append((w, o, e))
                    print(p.stdout[-1500:], p.stderr[-2500:], flush=True)

    threads = [threading.Thread(target=worker, args=(h,)) for h in args.hosts]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if failed:
        raise SystemExit(f"{len(failed)} windows failed: {failed}")


def collect(args, run: Path) -> Path:
    """One file from the per-window lean files (then deleted)."""
    first = np.load(run / f"{stem(args.set, *TAPES[0], args.ends[0])}.npz")
    names = [str(s) for s in first["names"]]
    fees = first["fees"]
    nt, ne, nc, nk = len(TAPES), len(args.ends), len(names) + 1, len(fees)
    end_trd, trd7 = np.full((nt, ne, nc, nk), np.nan), np.full((nt, ne, nc, nk), np.nan)
    sec = {k: np.full((nt, ne, nc - 1, nk), np.nan) for k in SEC}
    live = {k: np.full((nt, ne), np.nan) for k in SEC}
    files = []
    for a, (w, o) in enumerate(TAPES):
        for b, e in enumerate(args.ends):
            f = run / f"{stem(args.set, w, o, e)}.npz"
            fp = run / f"{stem(args.set, w, o, e)}-paths.npz"
            z, P = np.load(f), np.load(fp)
            assert [str(s) for s in z["names"]] == names and str(z["end"]) == e
            end_trd[a, b] = P["trd_final"][0]
            trd7[a, b] = P["trd7"][0]
            for k in SEC:
                sec[k][a, b] = z[f"cell_{k}"]
                live[k][a, b] = float(z[f"live_{k}"])
            files += [f, fp]
    out = run / f"stress-{args.set}.npz"
    np.savez_compressed(out, names=np.array(names + ["live"]), fees=fees, own_fee=np.append(first["own_fee"], 0.003),
                        candidates=first["candidates"], tapes=np.array([f"{w} {o}" for w, o in TAPES]),
                        ends=np.array(args.ends), end_ts=np.array([end_ts(e) for e in args.ends]),
                        end_trd=end_trd, trd7=trd7, **{f"cell_{k}": v for k, v in sec.items()},
                        **{f"live_{k}": v for k, v in live.items()})
    for f in files:
        f.unlink()
    return out


SHORT = {"(point)": "the point", "(f4c-drv)": "f4c-drv best", "(f4-drv)": "f4-drv best", "(ridge)": "ridge", "(f4-gm60-8d)": "static (f4-gm60-8d)",
         "(off)": "vol fee off", "(floor control)": "floor control"}


def label(name: str) -> str:
    for k, v in SHORT.items():
        if name.endswith(k):
            return f"{v}: {name[:-len(k)].strip()}"
    return name


def report(npz: Path) -> tuple[Path, Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    z = np.load(npz)
    names, fees, own = [str(s) for s in z["names"]], z["fees"], z["own_fee"]
    tapes, ends, ts = [str(s) for s in z["tapes"]], [str(s) for s in z["ends"]], z["end_ts"]
    E, T = z["end_trd"] * 100, z["trd7"] * 100
    nc = len(names)
    lf = np.log(fees)
    # each candidate at the two sweep fees around its own (live: 30 bp, on the sweep), and the nearer of them
    pair = [sorted(np.argsort(np.abs(lf - np.log(own[c])))[:2]) if c < nc - 1 else [list(fees).index(0.003)] * 2
            for c in range(nc)]
    near = [int(np.argmin(np.abs(lf - np.log(own[c])))) for c in range(nc)]
    phases = [("first leg, ends 11-10 .. 11-19", lambda e: e < "1120"),
              ("flat, ends 11-20 .. 12-02", lambda e: "1120" <= e < "1203"),
              ("second leg, ends 12-03 .. 12-05", lambda e: e >= "1203")]

    def at_own(key: str, c: int) -> np.ndarray:  # [tapes, ends], log-linear between sweep fees (smooth metrics only)
        if c == nc - 1:
            return z[f"live_{key}"] * 100
        M = z[f"cell_{key}"][:, :, c, :] * 100
        x = np.clip(np.log(own[c]), lf[0], lf[-1])
        k = int(min(np.searchsorted(lf, x, side="right") - 1, len(fees) - 2))
        t = (x - lf[k]) / (lf[k + 1] - lf[k])
        return (1 - t) * M[..., k] + t * M[..., k + 1]

    lines = [f"{npz.stem}: {len(tapes)} real tapes ({', '.join(tapes)}) x {len(ends)} window ends (2026-11-10 .. "
             f"12-05 20:00) = {len(tapes) * len(ends)} windows",
             "end TRD is read at the two sweep fees around each candidate's own fee (it jumps with the fee: an "
             "interpolation would be meaningless); live at 30 bp. gm60_adj, gm60 and mean APY (fundamental value, "
             "yb_apy) at the own fee, averaged over the windows", ""]
    head = (f"{'candidate':46s} {'fees bp':>9s} {'end>20%':>7s} {'end>10%':>7s} {'mean end':>8s} {'worst wk':>8s} "
            f"{'gm60adj':>7s} {'gm60':>6s} {'APY':>6s}")
    lines += ["all windows (share of windows x the two fees):", head]
    for c in range(nc):
        e = E[:, :, c, pair[c]]
        lines.append(f"{label(names[c]):46s} {'/'.join(f'{fees[k] * 1e4:.0f}' for k in sorted(set(pair[c]))):>9s} "
                     f"{np.mean(e > 20) * 100:7.1f} {np.mean(e > 10) * 100:7.1f} {np.mean(e):8.1f} "
                     f"{np.mean(T[:, :, c, pair[c]]):8.1f} {np.mean(at_own('gm60_adj_med', c)):7.2f} "
                     f"{np.mean(at_own('gm60_med', c)):6.2f} {np.mean(at_own('apy', c)):6.2f}")
    for lab, sel in phases:
        m = np.array([sel(e) for e in ends])
        lines += ["", f"{lab} ({m.sum()} ends x {len(tapes)} tapes): share ending above 20% / 10%, mean end TRD"]
        for c in range(nc):
            e = E[:, m][:, :, c, pair[c]]
            lines.append(f"  {label(names[c]):46s} {np.mean(e > 20) * 100:6.1f} {np.mean(e > 10) * 100:6.1f} "
                         f"{np.mean(e):6.1f}")
    lines += ["", "per tape, all ends: share ending above 20% (the two fees)"]
    lines.append(f"  {'':46s} " + " ".join(f"{t:>16s}" for t in tapes))
    for c in range(nc):
        lines.append(f"  {label(names[c]):46s} " + " ".join(f"{np.mean(E[a, :, c, pair[c]] > 20) * 100:16.1f}"
                                                          for a in range(len(tapes))))
    lines += ["", "paired, the point against each other candidate, same tape, end and sweep fee (the point's two "
              "fees): the share of windows where the point ends more than 5 pp deeper / shallower"]
    for c in range(1, nc):
        k = pair[0]
        d = E[:, :, 0, k] - E[:, :, c, k if c < nc - 1 else pair[c]]
        lines.append(f"  vs {label(names[c]):43s} deeper {np.mean(d > 5) * 100:5.1f}%   shallower "
                     f"{np.mean(d < -5) * 100:5.1f}%")
    txt = npz.with_suffix(".txt")
    txt.write_text("\n".join(lines) + "\n")

    # figure: per tape, the end TRD against the window's end, each candidate at the sweep fee nearest its own
    colors = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#555555"]  # Okabe-Ito, in candidate order (live gray)
    order = np.argsort(ts)  # the 12:00 ends come after 12-04 in ENDS
    days = (ts[order] - ts.max()) / 86400
    fig, axes = plt.subplots(1, len(tapes), figsize=(5.2 * len(tapes), 4.6), sharey=True)
    for a, ax in enumerate(axes):
        for c in range(nc):
            ax.plot(days, E[a, order, c, near[c]], "-o", ms=3, lw=1.6, color=colors[c % len(colors)],
                    label=f"{label(names[c])} at {fees[near[c]] * 1e4:.0f} bp")
        ax.axhline(20, color="0.6", lw=0.8, ls=":")
        ax.set_title(tapes[a], fontsize=10)
        ax.set_xlabel("window end, days before 2026-12-05 20:00")
        ax.grid(alpha=0.3)
    axes[0].set_ylabel("TRD at the window's end, %")
    axes[0].legend(fontsize=7, loc="upper left")
    fig.suptitle("Real tapes ending inside the late-2026 drop: TRD left at the window's end, each candidate at the "
                 "sweep fee nearest its own", fontsize=10)
    fig.tight_layout()
    png = npz.with_suffix(".png")
    fig.savefig(png, dpi=110)
    plt.close(fig)
    return txt, png


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    ap.add_argument("--set", default="compare", choices=["compare", "ridge", "check", "volfee"])
    ap.add_argument("--hosts", default="")
    ap.add_argument("--ends", default=",".join(ENDS))
    ap.add_argument("--workers", type=int, default=112)
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    args.ends = args.ends.split(",")
    args.hosts = [h for h in args.hosts.split(",") if h]
    run = HERE / "results" / args.run
    npz = run / f"stress-{args.set}.npz"
    if not args.report:
        if not args.hosts:
            raise SystemExit("--hosts")
        run_all(args, run)
        npz = collect(args, run)
    print(*report(npz))


if __name__ == "__main__":
    main()
