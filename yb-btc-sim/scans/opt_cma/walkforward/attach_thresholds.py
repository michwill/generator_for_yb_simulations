"""[attach_thresholds.py] The attached check at other gap thresholds, from attach_rerank.py's stored evaluations (no new
simulation; user, 2027-01-02: "never within 2% at any point in days 78-91 ... what's the probability of that one in the
decision points we did already? Trying to think what free level for that should be").

For each decision under the given attach_rerank output directories: per candidate the share of the 1000 F4 paths whose
lowest daily mean |log(price_scale / price)| over days 78-91 (t14) is above 2% / 3% / 5% (a wiped path counts), today's
check (days 61-91 above 5%, t30), the mean APY; then the winner of the 2% check scored as the chain's pcongp (k 3, net
floor 1%, lam 2 per 1% of paths above the free level, smoothing width 0.2% - the 0.5% width used at 5% would put a
~3% floor under every candidate at a 2% threshold) at several free levels.

  python walkforward/attach_thresholds.py results/rerank-attach2 results/rerank-attach-calm   (run from scans/opt_cma)
  python walkforward/attach_thresholds.py --real <root>:<decision dir>:<monitor dir>:<g..c..>,<g..c..> ...
    the named candidates held 150 days on the real tape from the switch (attach_rerank.py's runs, skipped if done), then
    every real-tape run of the decision: attach_rerank's columns plus the lowest |gap| over days 78-91 (daily snapshots)
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [".", "../lib"]
import optimize as O  # noqa: E402

import os
FREES = (0.05, 0.10, 0.15, 0.20, 0.25, 0.30)
SPEC = "gm60_adj:pcongp:3:0.02:0.01:{free}:0.40:" + os.environ.get("ATT_LAM", "2") + ":0.002"  # ATT_LAM: points per 1% above free


def labels(summary: Path) -> dict:
    out, cur = {}, None
    for ln in summary.read_text().splitlines():
        if ln.startswith("== "):
            cur = ln.split()[1]
            out[cur] = []
        elif cur and ln and not ln.startswith(" ") and not ln.startswith("candidate"):
            out[cur].append((ln[:30].strip(), ln[31:75].rstrip()))
    return out


def real(spec: str) -> None:
    from multiprocessing import Pool
    import attach_rerank as AR
    root, rd, mon, want = spec.split(":")
    root, name, mon = Path(root).resolve(), Path(rd).name, Path(mon).resolve()
    rows = labels(root / "summary.txt")[name]
    allc = json.loads((root / name / "t14" / "gen.json").read_text())["candidates"]
    mg = json.loads((mon / "gen.json").read_text())
    tmpl, t0 = mg["candidates"][0], int(mg["wf"]["T0"])
    f0 = AR.fund(Path(mg["wf"]["state_file"]))
    dts = [t0 + 86400 * j for j in range(1, 151)]
    jobs = []
    for i, (lb, _) in enumerate(rows):
        if lb.split()[0] not in want.split(",") or (AR.V / f"{name}-c{i}" / "dumps" / f"0000-{dts[-1]}.json").exists():
            continue
        g = json.loads(json.dumps(mg))
        g["candidates"] = [{**tmpl, **{k: allc[i][k] for k in tmpl if k in allc[i]}}]
        g["wf"].update(H=150 * 24, dump_ts=dts, dump_dir=str(AR.V / f"{name}-c{i}" / "dumps"))
        (AR.V / f"{name}-c{i}").mkdir(parents=True, exist_ok=True)
        (AR.V / f"{name}-c{i}" / "gen.json").write_text(json.dumps(g))
        jobs.append((f"{name}-c{i}", AR.V / f"{name}-c{i}" / "gen.json"))
    if jobs:
        with Pool(min(8, len(jobs))) as pool:
            for lab, rc, err in pool.imap_unordered(AR.real_run, jobs):
                if rc:
                    print(f"  {lab}: real tape FAILED {err}")
    print(f"== {name}: real tape from the switch, 150 days: worst gap | days 5%+ off | longest 10%+ off | fundamental at day 60 / 150 | lowest |gap| days 78-91")
    for i, (lb, st) in enumerate(rows):
        dd = AR.V / f"{name}-c{i}" / "dumps"
        g_ = [(j + 1, AR.gap(dd / f"0000-{t}.json"), dd / f"0000-{t}.json") for j, t in enumerate(dts) if (dd / f"0000-{t}.json").exists()]
        if not g_:
            continue
        worst = min(g_, key=lambda x: -abs(x[1]))
        run_, best10 = 0, 0
        for _, gg, _ in g_:
            run_ = run_ + 1 if abs(gg) >= 0.10 else 0
            best10 = max(best10, run_)
        at = {j: f for j, _, f in g_}
        v = lambda f: 100 * (AR.fund(f) / f0 - 1)  # noqa: E731
        lo = min(abs(gg) for j, gg, _ in g_ if 78 <= j <= 91)
        print(f"  {lb:30s} {st[:20]:20s} {100 * worst[1]:+6.1f}% (day {worst[0]:3d}) | {sum(abs(gg) >= 0.05 for _, gg, _ in g_):3d} | "
              f"{best10:3d} d | {(f'{v(at[60]):+6.2f}%' if 60 in at else ''):>7s} / {(f'{v(at[150]):+6.2f}%' if 150 in at else ''):>7s} | "
              f"{100 * lo:5.1f}%{'  never within 2%' if lo > 0.02 else ''}", flush=True)


def main() -> None:
    if sys.argv[1] == "--real":
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        for spec in sys.argv[2:]:
            real(spec)
        return
    for root in map(Path, sys.argv[1:]):
        lab = labels(root / "summary.txt")
        for name, rows in lab.items():
            ext, T = {}, {}
            for td in (30, 14):
                d = root / name / f"t{td}"
                g = json.loads((d / "gen.json").read_text())
                O.WF.clear()
                O.WF.update(g["wf"])
                ids = sorted(int(f.stem) for f in (d / "eval").glob("*.npz"))
                _, T[td], ext[td] = O.summarise(d / "eval", ids, len(g["candidates"]), 1, O.days_of("wf"),
                                                keys=("pool_harvest_share", "yb_detached_share"))
            n = len(rows)
            wp = lambda e: e["wiped"][:, :, 0] > 0 if "wiped" in e else np.zeros(e["yb_apy"].shape[:2], bool)  # noqa: E731
            g14 = np.where(wp(ext[14]), 1.0, np.nan_to_num(ext[14]["yb_gap_tail90_min"][:, :, 0].astype(float), nan=1.0))
            g30 = np.where(wp(ext[30]), 1.0, np.nan_to_num(ext[30]["yb_gap_tail90_min"][:, :, 0].astype(float), nan=1.0))
            apy = np.nanmean(np.where(wp(ext[14]), -1.0, ext[14]["yb_apy"][:, :, 0].astype(float)), axis=0)
            sc = {f: O.yield_values(ext[14], T[14], O.parse_yield(SPEC.format(free=f)), 91.0) for f in FREES}
            nonlive = [i for i in range(n) if rows[i][0] != "live"]
            win = {f: max(nonlive, key=lambda i: sc[f][i]) for f in FREES}
            print(f"== {name} ({g14.shape[0]} paths)")
            print(f"{'candidate':30s} {'settings':44s} | {'APY':>5s} | {'61-91 >5%':>9s} | 78-91: {'>2%':>6s} {'>3%':>6s} {'>5%':>6s} | 2% check wins at free")
            for i, (lb, st) in enumerate(rows):
                w = ",".join(f"{100 * f:.0f}" for f in FREES if win[f] == i)
                print(f"{lb:30s} {st:44s} | {100 * apy[i]:4.1f}% | {100 * np.mean(g30[:, i] > 0.05):8.1f}% | "
                      f"      {100 * np.mean(g14[:, i] > 0.02):5.1f}% {100 * np.mean(g14[:, i] > 0.03):5.1f}% {100 * np.mean(g14[:, i] > 0.05):5.1f}% | {w}")
            print(flush=True)


if __name__ == "__main__":
    main()
