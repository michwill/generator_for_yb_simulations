"""A re-decision against keeping the settings it replaced (user, 2026-12-27: "we'll see if the re-attachment decision
will do better or worse"): (1) the real tape from the switch to the half-year's end, the previous settings from the
same real state at the switch, beside the chain's own segment; (2) the previous settings on the re-decision's pick
paths, scored by the pick step's own code and objective, beside its finalists.

Run with the chain's environment (WF_TAG, WF_EVALUATOR, WF_HARVEST, ...), e.g.
  WF_TAG=-gr189 ... .venv/bin/python scans/opt_cma/walkforward/keep_compare.py 2020-01 2 --hosts blade-a3,...
(2020-01's re-decision m2 against m1's settings; m0 = the half-year's regular pick)."""
import argparse
import json
import sys
from argparse import Namespace
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1]),
                str(Path(__file__).resolve().parents[2] / "lib")]
import walkforward as W  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("lab")
    ap.add_argument("m", type=int, help="the re-decision's number (lab-m<m>), against lab-m<m-1> (m0: the regular pick)")
    ap.add_argument("--hosts", default="")
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--workers", type=int, default=128)
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--val-ids", default="6001-10000")
    a = ap.parse_args()
    import driver as D_
    import optimize as O
    import yield_exp as Y
    from runner import parse_ids
    from space import FEE_KEY, LIVE_FEE, run_live
    lab, m = a.lab, a.m
    run_new = f"wf{W.TAG}-fit-{lab}-m{m}"
    run_old = f"wf{W.TAG}-fit-{lab}" + (f"-m{m - 1}" if m > 1 else "")
    rd = W.RES / run_new
    cfg = json.loads((rd / "config.json").read_text())
    wf = cfg["wf"]
    t_s = int(wf["T0"])
    old, _ = W.candidate(run_old)
    D = dict(W.decisions("2020-01", "2026-07"))
    nxt = [t for t in sorted(D.values()) if t > D[lab]]
    t_end = min(nxt[0] if nxt else W.TAPE_END, W.TAPE_END)

    # (1) the real tape: the previous settings from the real state at the switch
    st = W.OUT / f"wf-real-{lab}-s{m - 1}" / "dumps" / f"0000-{t_s + 60}.json"
    W.real_half(f"{lab}-m{m}", t_s, t_end, None, "keep", old, st, a)
    K = ("yb_apy", "yb_apy_gm60", "yb_trd_max", "yb_trd_final", "yb_pressure_frac_avg", "yb_debt_ratio_max")
    out = [f"{lab}: re-decision m{m} (from {W.datetime.fromtimestamp(t_s, W.timezone.utc):%Y-%m-%d}) against keeping "
           f"{run_old}'s settings", "", "real tape, the switch to the half-year's end (APY annualised over it):"]
    out.append(f"{'':28s}" + "".join(f"{k.replace('yb_', '')[:13]:>14s}" for k in K))
    fin = W.OUT / f"wf-real-{lab}" / "eval" / "0000.npz"
    seg = W.OUT / f"wf-real-{lab}-s{m}" / "eval" / "0000.npz"  # a later re-decision ended m's segment early
    for name, f in ((f"m{m}'s pick (the chain)", seg if seg.exists() else fin), (f"keeping m{m - 1}'s", W.OUT / f"keep-real-{lab}-m{m}" / "eval" / "0000.npz")):
        if not f.exists():
            out.append(f"{name:28s} (not run yet)")
            continue
        z = np.load(f)
        out.append(f"{name:28s}" + "".join(f"{float(np.ravel(z[k])[0]):14.2%}" if k in z.files else f"{'n/a':>14s}" for k in K))
    nxt_fit = W.RES / f"wf{W.TAG}-fit-{lab}-m{m + 1}" / "config.json"
    if seg.exists() and nxt_fit.exists():  # m's segment ended at the next re-decision's switch: the same span kept
        t_n = int(json.loads(nxt_fit.read_text())["wf"]["T0"])
        W.real_half(f"{lab}-m{m}-seg", t_s, t_n, None, "keep", old, st, a)
        z = np.load(W.OUT / f"keep-real-{lab}-m{m}-seg" / "eval" / "0000.npz")
        out.append(f"{f'keeping m{m - 1}s, to m{m + 1} switch':28s}"
                   + "".join(f"{float(np.ravel(z[k])[0]):14.2%}" if k in z.files else f"{'n/a':>14s}" for k in K))
        out.append(f"(the chain's m{m} row is to m{m + 1}'s switch on "
                   f"{W.datetime.fromtimestamp(t_n, W.timezone.utc):%Y-%m-%d}; the 'keeping' row above it to the half-year's end)")

    # (2) the forecast: the previous settings on the re-decision's pick paths, the pick step's scoring
    spec, holder = O.parse_yield(cfg["yield_obj"]), tuple(map(float, cfg["holder"].split(":")))
    live = {**run_live(cfg), **D_.OFF, FEE_KEY: LIVE_FEE}
    d = rd / "keep"
    d.mkdir(exist_ok=True)
    gen = d / "gen.json"
    gen.write_text(json.dumps({"source": "wf", "candidates": [{**live, **old}], "fees": [], "wf": wf}))
    O.WF.update(wf)
    ids = parse_ids(a.val_ids)
    got = O.evaluate_jobs([(gen, d / "eval", ids, "wf")],
                          Namespace(hosts=a.hosts, procs=a.procs, workers=a.workers, stall=300.0, local=a.local,
                                    run=f"{run_new}-keep"), d / "logs")[0]
    _, T, ext = O.summarise(d / "eval", got, 1, 1, O.days_of("wf"), keys=("pool_harvest_share",))
    mk = Y.metrics(ext, T, spec, holder, 0)
    G = np.array([float(np.ravel(np.load(d / "eval" / f"{i:04d}.npz")["yb_gap_tail90_min"])[0]) for i in got])
    P = np.array([float(np.ravel(np.load(d / "eval" / f"{i:04d}.npz")["yb_trd_max"])[0]) for i in got])
    out += ["", f"forecast on {len(got)} pick paths ({a.val_ids}), {cfg['yield_obj']}; m{m}'s finalists from pick.txt:"]
    out += [l for l in (rd / "pick.txt").read_text().splitlines()[1:]] if (rd / "pick.txt").exists() else ["(m's pick not done)"]
    out.append(f"   keeping m{m - 1}'s settings          {mk['objective']*100:8.2f}% {mk['apy']*100:6.2f}% {mk['net']*100:6.2f}% "
               f"{mk['gm60_mean']*100:8.2f}% {mk['loss60']*100:6.1f}% {mk['wk_tail']*100:8.2f}% {mk['trd_mean']*100:7.2f}% "
               f"{mk['no_reattach']*100:7.1f}% {mk['wiped']*100:5.1f}% {mk['harvest']*100:6.1f}% | "
               f"{old['policy_params.0']*1e4:.0f} bp {old['policy_params.1']:.2f}")
    out.append(f"keeping m{m - 1}'s: G90 q83.3 {np.percentile(np.nan_to_num(G, nan=1.0), 500 / 6):.2%}, peak TRD q90 "
               f"{np.percentile(np.nan_to_num(P, nan=1.0), 90):.1%}, median peak {np.median(P):.1%}")
    (W.OUT / f"keep-compare-{lab}-m{m}.txt").write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
