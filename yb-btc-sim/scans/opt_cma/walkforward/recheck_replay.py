"""Re-check a catch-up a few days in (user, 2026-12-31: "if we reparametrize well into the dip again rather than just the
beginning - optimizer may as well decide that it will bounce soon or that it is pointless to chase if we lost it so
much ... 3-7 days or so"). From a chain's real catch-up segment (its monitor run mon-<seg>: the catch-up's settings from
its switch on the real tape, with snapshots): the real state N days after the switch is the cut; the catch-up's
settings over the chain's cut-to-switch delay on each continuation path from it (delay_run); a fresh search on the
detached objective exactly as the chain makes a re-decision (fit with mid, the chain's own WF_* settings); its pick.
Then the real tape from the re-check's switch to `end` with the new pick, against the original catch-up held (the
monitor run): the gap and the fundamental value per unit at the snapshots.

Run from scans/opt_cma with the chain's launch environment (its WF_* settings) and a WF_TAG of its own, e.g.
  WF_TAG=-rcv <-gv23's WF_* ...> python walkforward/recheck_replay.py results/walkforward-gv23 2023-01-i4 5 2023-06-30 \
      --hosts ... --procs 16 --workers 32"""
import argparse
import json
import sys
from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import walkforward as WF  # noqa: E402


def fund(f: Path) -> float:
    d = json.loads(f.read_text())
    h, y = d["historical_state"], d["yb_state"]
    ps = float(h["price_scale"]) / 1e18
    sh = float(y["collateral"]) / float(h["total_supply"])
    return (float(h["D"]) / 1e18 * sh - float(y["debt"]) / 1e18) / ps


def snap(f: Path) -> tuple[float, float]:
    h = json.loads(f.read_text())["historical_state"]
    return float(h["last_prices"]) / 1e18, float(h["price_scale"]) / 1e18


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("chain")
    ap.add_argument("seg", help="the catch-up segment's monitor tag, e.g. 2023-01-i4 (mon-2023-01-i4)")
    ap.add_argument("days", type=float)
    ap.add_argument("end")
    ap.add_argument("--hosts", default="")
    ap.add_argument("--procs", type=int, default=16)
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--gens", type=int, default=80)
    ap.add_argument("--search-ids", default="1-2000")
    ap.add_argument("--val-ids", default="6001-10000")
    x = ap.parse_args()
    a = Namespace(hosts=x.hosts, procs=x.procs, workers=x.workers, local=False, gens=x.gens, search_ids=x.search_ids,
                  val_ids=x.val_ids)
    mon = Path(x.chain).resolve() / f"mon-{x.seg}"  # absolute: the blades run from another directory
    g = json.loads((mon / "gen.json").read_text())
    cand = g["candidates"][0]
    t0 = int(g["wf"]["T0"])
    t_d = t0 + int(x.days * 86400)
    st_d = mon / "dumps" / f"0000-{t_d}.json"
    if not st_d.exists():
        raise SystemExit(f"no snapshot at the cut {t_d} in {mon}")
    p, s = snap(st_d)
    side = 1 if s > p else -1
    t_s = t_d + WF.delay_s(t_d)
    t_end = int(datetime.fromisoformat(x.end).replace(tzinfo=timezone.utc).timestamp())
    day = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M")  # noqa: E731
    lab = f"{x.seg}-rc{x.days:g}"
    WF.log(f"{lab}: re-check of {mon.name} (switch {day(t0)}) {x.days:g} days in: cut {day(t_d)} (BTC {p:,.0f}, scale "
           f"{s:,.0f}, {s / p - 1:+.1%}), switch {day(t_s)}; the detached objective on side {side:+d}, A floor "
           f"{cand['pool.A']:,.0f}")
    env = {"SCAN_END": "1205", "SCAN_ORACLE": "binance"}
    WF.delay_run(lab, t_d, t_s, cand, st_d, a)
    run = WF.fit(lab, t_s, a, env, None, float(cand["pool.A"]),
                 mid={"cut": t_d, "t_end": t_s + WF.FIT_S - WF.INT_TAIL_S, "obj": WF.MID_OBJ, "side": side})
    new, _ = WF.candidate(run)
    st_s = mon / "dumps" / f"0000-{t_s}.json"
    days = WF.monitor(f"{lab}-new", t_s, t_end, new, st_s, a)
    keys = ("pool.A", "pool.donation_apy", "pool.reserved_profit_fraction", "pool.hot_rpf", "policy_params.0")
    for name, c in (("original catch-up", cand), ("re-check pick", new)):
        WF.log(f"{lab}: {name}: A {c['pool.A']:,.0f}, fee {1e4 * c.get('policy_params.0', 0):.0f} bp, RPF "
               f"{c.get('pool.reserved_profit_fraction', 0):.2f} / {c.get('pool.hot_rpf', 0):.2f}, donation "
               f"{100 * c.get('pool.donation_apy', 0):.2f}%")
    f0 = fund(st_s)
    newd = {ts: f for ts, _, f in days}
    WF.log(f"{lab}: from the switch {day(t_s)}, value per unit (fundamental) and gap: original held | re-check pick")
    first = {}
    for ts in sorted(newd):
        fo = mon / "dumps" / f"0000-{ts}.json"
        if not fo.exists():
            continue
        po, so = snap(fo)
        pn, sn = snap(newd[ts])
        for k_, (pp, ss) in (("orig", (po, so)), ("new", (pn, sn))):
            if k_ not in first and abs(ss / pp - 1) <= 0.02:
                first[k_] = ts
        d = datetime.fromtimestamp(ts, timezone.utc)
        if d.hour == 0 and (d.weekday() == 0 or ts == max(newd)):
            WF.log(f"  {d:%Y-%m-%d} BTC {po:8,.0f} | {100 * (fund(fo) / f0 - 1):+6.2f}% {100 * (so / po - 1):+6.1f}% | "
                   f"{100 * (fund(newd[ts]) / f0 - 1):+6.2f}% {100 * (sn / pn - 1):+6.1f}%")
    WF.log(f"{lab}: first within 2%: original {day(first['orig']) if 'orig' in first else 'not by ' + x.end}, re-check pick "
           f"{day(first['new']) if 'new' in first else 'not by ' + x.end}")


if __name__ == "__main__":
    main()
