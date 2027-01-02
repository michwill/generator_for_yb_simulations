"""The half-yearly walk-forward of the hold-and-release tuning over 2020-2026 (user requests, 2026-12-18).

  Decisions every six months (1 January and 1 July, 2020-01 .. 2026-07), each fit one year forward from its date: the
  settings run six months on the real tape and are then replaced, so a setting that leaves the pool detached at six
  months is judged on the half year after it too.
  2020-01: the per-year fit on fresh F4 v17 paths of 2020 (the methodology so far), picked on 4000 fresh paths.
  Each later decision D: the real tape from the previous decision with its settings, the pool carried (2020-01: fresh),
  writes its state at the vote (D - 7 days) and at D. F4 v17 continuations of the real history up to the vote (one
  path per seed from the vote to D + 1 year); on each, the vote week from the real vote state with the old settings,
  then the fit over the year from D from each path's own state at D, picked on 4000 more paths. The real tape ends
  2026-12-05 20:00.
  The fit (user, 2026-12-19): the holder outcome, the mean of the worst 35% of paths of R = net yield - 1 x the
  window's mean TRD - 0.1 x the worst week's TRD - 1 x the lowest daily-mean TRD of the window's last 90 days (optimize.py
  --holder; weights calibrated on the 2020 and 2026 optimal points: results/walkforward/weights-menu*-v2), the net yield
  at least 1%, the worst 25% of the weekly TRD within live's; A searched within 10x of the carried A, ramped to over 7
  days from D.
  Alongside: the same real chain with live's settings throughout, the pool carried the same way.

Each step is skipped when its output exists, so the chain can be restarted. Results under results/walkforward/ and
the fits as results/wf-fit-<YYYY-MM>/; report.txt: each decision's pick, its year-forward forecast and the real six
months.

    cd yb-btc-sim && SCAN_KLINES=$HOME/data/gena-native-ext nice -n 10 .venv/bin/python \\
        scans/opt_cma/walkforward/walkforward.py --hosts blade-a10,...   [--first 2020-01] [--last 2026-07] [--gens 50]
    ... walkforward.py --report     (the table only)
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
OPT = HERE.parent
ROOT = OPT.parents[1]
sys.path[:0] = [str(OPT), str(OPT.parent / "lib"), str(HERE)]
RES = OPT / "results"
TAG = os.environ.get("WF_TAG", "")  # a test run's own directories (results/walkforward<TAG>, wf<TAG>-fit-<year>)
OUT = RES / f"walkforward{TAG}"
TAPE_END = int(os.environ.get("WF_TAPE_END", "1796500800"))  # 2026-12-05 20:00, the end of the scans' real tape;
# WF_TAPE_END with SCAN_KLINES=~/data/gena-native-ext-1223 (to 2026-12-23 20:00): e.g. 1798052400, 19:00
VOTE_S = 7 * 86400
DIMS = ("rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,"
        "relev_fee,hold_gap,hold_up,A,capture")  # A searched (user, 2026-12-18): from the second year on reached by a ramp
A_RAMP_S = int(float(os.environ.get("WF_A_RAMP_DAYS", "7")) * 86400)  # the ramp to a new A (twocrypto-ng: >= 1 day); 7 days by default
# WF_CATCHUP_A_RAMP_DAYS=N[:YYYY-MM-DD] (user, 2027-01-02: "having A ramped down fast to chase might as well work" -
# "fast-ramp is a good idea"): catch-up settings switched in from that date (default: always) ramp to their A over N
# days (e.g. 1, twocrypto-ng's minimum), in their searches' paths and on the real tape; attached ones keep
# WF_A_RAMP_DAYS (a replayed cached chain before the date keeps its ramps)
_cr = os.environ.get("WF_CATCHUP_A_RAMP_DAYS", "0").split(":")
CATCHUP_RAMP_S = int(float(_cr[0]) * 86400)
CATCHUP_RAMP_FROM = int(datetime.fromisoformat(_cr[1]).replace(tzinfo=timezone.utc).timestamp()) if len(_cr) > 1 else 0


def seg_ramp(side: int, t0: int) -> int:
    """The A ramp of settings on this side (0: attached; +-1: catch-up) switched in at t0."""
    return CATCHUP_RAMP_S if side and CATCHUP_RAMP_S and t0 >= CATCHUP_RAMP_FROM else A_RAMP_S
PATIENCE = 15  # a search ends once its best has not improved for this many generations (at most --gens)
# the objective (user, 2026-12-19): the holder outcome a:w:k:share:kg:g0 (optimize.py --holder) -- the mean of the worst
# 35% of paths of net - 1 x mean TRD - 0.1 x worst week - 0.1 x (exp(L / 0.2) - 1), L the lowest daily-mean lag of the
# scale behind the price over the last 90 days (did it catch up at least once?); calibrated on the 2020 and 2026 menus
# (results/walkforward/weights-menu*-v5). It replaces the mixed metric with its floors and terminal term, and the lowest
# daily TRD term (k 0): a scale 18% behind showed only 3.5% TRD (H1 2020; results/old-wf-holder-*)
# the generator: F4 v17 (user, 2026-12-19: the real halving dates (v16), cycle tops and bears at the real spacing and
# post-halving runs the size of 2020's within reach (v17); the v16 chain is in results/old-wf-v16-lag-20261219)
F4_WF, F4_YEAR = os.environ.get("WF_F4", "f4_v17"), "v17"  # WF_F4: the continuations' frozen generator
# (synth/f4_frozen/<name>.py, e.g. f4_v18_7); F4_YEAR is SCAN_F4 for the F4 source, unused by the wf one
HOLDER = os.environ.get("WF_HOLDER", "1:0.1:0:0.35:0.03:0.2:0.3")  # kg 0.03 (2026-12-19): 0.1 chose live on Gen A 2026
# (2026-12-19, v17's H2 2020 broke the pure exponential) the lag term linear beyond a lag (7th HOLDER field), the net
# floor and tail cap soft (kn:kc), and no patience stop before MIN_GENS generations; set from the v17 calibration
HOLDER_SOFT = os.environ.get("WF_HOLDER_SOFT", "inf:1")  # the net floor hard, the tail cap a penalty
MIN_GENS = int(os.environ.get("WF_MIN_GENS", "40"))
# the net floor credits the reserve a window inherits and spends (optimize.floor_apy; user, 2026-12-20: the H2 2022 pick
# left 10% of fee income as re-peg headroom, and in H1 2023 the floor read spending it as a loss and kept only frozen settings)
# every carried state gets the LevAMM's spare crvUSD topped up to this multiple of its debt (wf_paths.carry), as
# governance keeps the allocation ahead of the debt; 0: as the harness leaves it (user, 2026-12-20: the chain lent all
# its crvUSD re-levering through the H2 2020 rally and from then on could not re-lever after any rise)
CASH_TOPUP = float(os.environ.get("WF_CASH_TOPUP", "1000"))  # user: unlimited (evaluate.YB_CASH for fresh pools)
CASH = {"cash_topup": CASH_TOPUP} if CASH_TOPUP > 0 else {}
# The objective (user, 2026-12-22, after the comparison of results/walkforward/yield-exp-yz: "switch the chain to G"):
# WF_OBJECTIVE=gexit searches and picks by G (optimize.yield_values: the worst-35% mean over paths of the exit value, net
# yield x (1 - TRD at the window's end)), the pick the best of the search's six best distinct settings on the pick
# paths (as walkforward/yield_exp.py); unset: the holder outcome R and finalists.py, as before.
# also M (mixend: the plain mean of net and gm60_adj over all paths, less the end TRD above 3%; user 2026-12-25: the
# overnight chain), K (gmexit) and K over all paths (kall), as in yield_exp.py
OBJ_SPECS = {"gexit": "exit:none:0:0.0025:0:0:0:0:0.35", "gmexit": "gmexit:none:0:0.0025:0:0:0:0:0.35",
             "kall": "gmexit:none:0:0.0025:0:0:0:0:1", "mixend": "mix:end:1:0.0025:0:0:0:0:0",
             # M's yield part less the floored exponential re-attach penalty (user, 2026-12-25; tau 10%, T90 10% costs 50 points)
             "mixt90": "mix:t90f:0.5:0.10:0:0:0:0:0",
             # the same flat near zero (e^x - 1 - x): small residual TRDs nearly free, a stranding still 50 points at 10%
             "mixt90q": "mix:t90q:0.5:0.10:0:0:0:0:0",
             # the same per path, saturating smoothly at 75 points (k 1.5 at T90 10%; user 2026-12-25 "smoothen it")
             "mixt90s": "mix:t90s:1.5:0.10:0.75:0:0:0:0",
             "mixt90a": "mix:t90a:0.5:0.10:0:0:0:0:0",
             # max the yield part with at most 10% of paths detached >= 5% (end or last 90 days), 3 points per 1% over
             "mixpcon": "mix:pcon:3:0.10:0:0:0:0:0",
             "mixumul": "mix:umul:0:0.03:0.02:0:0:0:0",
             # the user's gm60 objective (optimize.yield_values qcon): max mean gm60_adj, q16.7(net APY) >= 1%,
             # q83.3(T90) <= 5% (gq) or 3% (gq3; user 2026-12-26: the chain to run)
             "gq": "gm60_adj:qcon:3:0.05:0.01:0:0:0:0", "gq3": "gm60_adj:qcon:3:0.03:0.01:0:0:0:0",
             # G90 in place of T90 (needs the gap-min evaluator; user 2026-12-26: the chain with the catch-up override)
             "gg5": "gm60_adj:qcong:3:0.05:0.01:0:0:0:0",
             # the G90 bar at 3% (user 2026-12-26: "5% seems too much", after the gg5 chain's H1 2020 ended 13% behind)
             "gg3": "gm60_adj:qcong:3:0.03:0.01:0:0:0:0",
             # with the peak TRD's 90th percentile at most 40% (user 2026-12-26), for the chains with re-decisions
             "gg3p": "gm60_adj:qcongp:3:0.03:0.01:0:0.40:0:0",
             # G90 at 5% with the peak limit (user 2026-12-26: with re-decisions as a safety net the half-yearly pick
             # may take more risk, like the settings that detached now and then)
             "gg5p": "gm60_adj:qcongp:3:0.05:0.01:0:0.40:0:0",
             # the probability of not catching up penalised (user 2026-12-27: "should really be penalized"): 2 points of
             # gm60 per point of the share of paths with G90 above 5% (regular) / 3% (re-decisions); net floor, peak limit
             "pg5p": "gm60_adj:pcongp:3:0.05:0.01:0:0.40:2:0.005",
             "pg3p": "gm60_adj:pcongp:3:0.03:0.01:0:0.40:2:0.005",
             # from an attached state: 2 x the share above 1/6 (user 2026-12-27: strict only when detached)
             "pg5a": "gm60_adj:pcongp:3:0.05:0.01:0.1666667:0.40:2:0.005",
             # attached, a lower free level (user 2026-12-28, if the A floor alone isn't enough: with no low-A ramp to
             # repair a detachment quickly, pay more to avoid one): 2 x max(0, P(G90 > 5%) - 10%)
             "pg5b": "gm60_adj:pcongp:3:0.05:0.01:0.10:0.40:2:0.005",
             # detached, the peak limit as a probability too: 2 x the share above 10% of paths with a peak TRD of 40%+
             "pg3d": "gm60_adj:pcongd:3:0.03:0.01:0:0.40:2:0.005",
             # pg3d with the re-peg weight 0.5 instead of 2 (user, 2026-12-31: "value trd-adjusted APR a bit more relative
             # to repegs when we are in catchup mode"; results/rerank-catchup-23.txt: at 0.5, 8 of 9 catch-ups picked less
             # donation and kept more fundamental value by day 120; the same weight also scales the peak-TRD term)
             "pg3d-l05": "gm60_adj:pcongd:3:0.03:0.01:0:0.40:0.5:0.005",
             # attached, "never within 2% at any point in the window's tail" (user, 2027-01-02; with WF_TAIL_DAYS=14 on
             # 91-day windows: days 78-91 - ending the 3 months detached): 2 points of gm60 per 1% of paths above a 10%
             # free level (results/attach-thresholds.txt: F4 ~11% for typical picks, ~2x the 5% / days 61-91 share;
             # at 1 point, results/attach-thresholds-lam1.txt, the one structural save - -gj23 Jan 2024, A 36.9k - was
             # lost), smoothing width 0.2% (0.5% would put a ~3% floor under every candidate at a 2% threshold)
             "pg2e": "gm60_adj:pcongp:3:0.02:0.01:0.10:0.40:2:0.002",
             # pg5a and "stay attached for at least 60 days" (user 2026-12-27): 2 x the share above 10% of paths on which
             # the re-decision trigger fires within 60 days of the switch (an evaluator with harness-yb-detach-day.patch)
             "pg5s": "gm60_adj:pcongp:3:0.05:0.01:0.1666667:0.40:2:0.005:60:2:0.10",
             # pg5b / pg3d with the yield terms over the settings' own life on each path, to its next re-decision
             # (user, 2026-12-30; optimize.yield_values base stop; needs WF_EVALUATOR built with
             # harness-yb-stop-growth.patch - fit() puts the decision's mode, side, delay and forced limit in the spec)
             "pg5b-stop": "stop:pcongp:3:0.05:0.01:0.10:0.40:2:0.005",
             "pg3d-stop": "stop:pcongd:3:0.03:0.01:0:0.40:2:0.005"}
YIELD_OBJ = OBJ_SPECS.get(os.environ.get("WF_OBJECTIVE", ""), "")
# WF_OBJECTIVE_MID: the re-decisions' own objective (default: WF_OBJECTIVE's), e.g. gg3p (stricter, to get back on the price)
MID_OBJ = OBJ_SPECS.get(os.environ.get("WF_OBJECTIVE_MID", ""), YIELD_OBJ)
# WF_OBJECTIVE_REATT: the re-attachment re-decisions' own objective (default: WF_OBJECTIVE's), e.g. pg5s
REATT_OBJ = OBJ_SPECS.get(os.environ.get("WF_OBJECTIVE_REATT", ""), YIELD_OBJ)
# WF_DETACHED_OBJ=1 (user, 2026-12-27: "make the penalty more strict only if we are in detached mode"): a regular
# decision whose real pool is at least INT_GAP off the price at its vote uses WF_OBJECTIVE_MID too (re-decisions already
# go by their trigger: catch-up and other-side ones detached, re-attachment ones attached)
DET_OBJ = os.environ.get("WF_DETACHED_OBJ", "0") == "1"
# WF_DETACHED_SIDE=1: such a regular decision (detached at the vote) starts its half-year in catch-up mode on the vote's
# side, so a re-attachment re-decision follows once the pool is back on the price (without it the half-year started in
# normal mode: the catch-up settings stayed until the next detachment - Jan and Jul 2023 in -gs189)
DET_SIDE = os.environ.get("WF_DETACHED_SIDE", "0") == "1"
DET_SIDE_FROM = os.environ.get("WF_DETACHED_SIDE_FROM", "")  # only from this decision on (a run replaying a cached chain)
# The on-chain RPF controller on every run (WF_HARVEST=harvest_gap:restore_gap:period_s, e.g. 0.004:0.002:600, the YB
# WETH pool's) and the evaluator built with its patch (WF_EVALUATOR); put into every wf spec (evaluate.with_harvest).
COND: dict = {}
if os.environ.get("WF_HARVEST"):
    COND["harvest"] = [float(x) for x in os.environ["WF_HARVEST"].split(":")]
    if not os.environ.get("WF_EVALUATOR"):
        raise SystemExit("WF_HARVEST needs WF_EVALUATOR (an evaluator built with patches/*rpf-harvest.patch)")
if os.environ.get("WF_EVALUATOR"):
    COND["evaluator"] = os.environ["WF_EVALUATOR"]
FLOOR_RESERVE = os.environ.get("WF_FLOOR_RESERVE", "0") == "1"  # off: on H1 2023 it rescues only the frozen settings (notes)
# the fit's horizon from the decision (user idea, 2026-12-19: with v17's timing, e.g. 9 months for a half-year's
# settings); the paths are still generated to a year (gen_end), so a shorter fit slices the same paths
FIT_S = int(float(os.environ.get("WF_FIT_DAYS", "365")) * 86400)
# WF_INTERVENE=gap:days:max:delay_days (user, 2026-12-26: "if we happen to detach - change via a ramp over 7 days after an
# 8 days delay (a vote + calculation), and find a parameter using continuations starting from before-delay time ... the
# run should end at the same half-a-year, plus 3 months for T90 / G90"): within a half-year, once the real pool's scale
# is at least `gap` off the price at the daily snapshot `days` days in a row (not in a segment's first 7 days, while
# its A ramp runs, nor in the half-year's last 15), the current settings run `delay_days` more days on continuations
# from that day's real state; a search from each path's state then (A ramping 7 days from the current A, the rest
# switched), its windows to the half-year's end + 90 days; the pick takes over on the real tape from that day to the
# half-year's end; at most `max` times a half-year. Off unless set. WF_INTERVENE_FROM: only from that decision on.
INTERVENE = os.environ.get("WF_INTERVENE", "")
if INTERVENE:
    _g, _d, _m, _dl = INTERVENE.split(":")
    INT_GAP, INT_DAYS, INT_MAX, INT_DELAY_S = float(_g), int(_d), int(_m), int(float(_dl) * 86400)
INT_FROM = os.environ.get("WF_INTERVENE_FROM", "")
# WF_REATTACH=gap (user, 2026-12-27: "reoptimization again upon reattachment"): after a catch-up re-decision, once the
# scale is within `gap` of the price `days` snapshots in a row (after its A ramp, not in the half-year's last 15 days),
# re-decide again with the regular objective (WF_OBJECTIVE) from that attached state, the same delay and ramp; then
# watch for detachment again. Each counts towards WF_INTERVENE's `max`. Off unless set.
REATT = float(os.environ.get("WF_REATTACH", "0") or 0)
# WF_GAPS_FROM=YYYY-MM-DD:gap:reatt (user, 2026-12-31: a trigger "close to flat 3% or even 2: much easier to catch -
# almost quadratic when the gap is small - but the number of triggers is only marginally larger"): from that date the
# triggers use these thresholds (detach and flip at gap, re-attach within reatt; keep reatt below gap), before it
# WF_INTERVENE's and WF_REATTACH's (a replayed cached chain keeps its triggers)
GAPS_FROM = os.environ.get("WF_GAPS_FROM", "")


# WF_HOURLY_FROM=YYYY-MM-DD:gap:hours:reatt:reatt_hours (user, 2026-12-31: "hourly 3% x 6h" - on -gs189's real tape it
# fires 3.0 days earlier than 5% x 3 daily snapshots, at a 5.0% gap instead of 8.3%, and 2.1x as often): segments
# starting from that date are monitored hourly; detach / flip once the scale is `gap`+ off at `hours` hourly snapshots
# in a row, re-attach once within `reatt` at `reatt_hours` in a row; the cut at that hour, the switch delay_s after it
HOURLY_FROM = os.environ.get("WF_HOURLY_FROM", "")


def rule(t0: int, ts: int | None = None) -> tuple[float, int, float, int, int]:
    """The trigger rule of a segment starting at t0, at time ts: (detach / flip gap, snapshots in a row, re-attach band,
    snapshots in a row, the snapshot step in seconds)."""
    if HOURLY_FROM:
        f, gp, h, r, rh = HOURLY_FROM.split(":")
        if t0 >= int(datetime.fromisoformat(f).replace(tzinfo=timezone.utc).timestamp()):
            return float(gp), int(h), float(r), int(rh), 3600
    g, r = thresholds(t0 if ts is None else ts)
    return g, INT_DAYS, r, INT_DAYS, 86400


def in_a_row(t0: int, attach: bool) -> str:
    g, n, r, nr, step = rule(t0)
    k = nr if attach else n
    return f"{k} {'hours' if step == 3600 else 'days'} in a row"


def when(t: int) -> str:
    d = datetime.fromtimestamp(t, timezone.utc)
    return d.strftime("%Y-%m-%d") if t % 86400 == 0 else d.strftime("%Y-%m-%d %H:00")


# WF_WITHDRAW_FROM=YYYY-MM-DD (user, 2026-12-31: the day between a decision and its switch is for the emergency DAO;
# "if during that 1 day it reattaches itself - the parameter change gets cancelled ... the submitting admin can withdraw
# the decision"): for cuts from that date, a catch-up / flip decision is withdrawn if at its switch the scale is back
# within the re-attachment band, a re-attachment decision if the scale is at the detach gap again; monitoring goes on
# from the switch hour with no switch and no pause (on -gs189's hourly gap, 3% x 6 h: 25 -> 22 switches a year)
WITHDRAW_FROM = os.environ.get("WF_WITHDRAW_FROM", "")


def live_trigger(days: list, t0: int, t_end: int, side: int, lab: str):
    """trigger(), skipping decisions withdrawn before their switch (WF_WITHDRAW_FROM)."""
    after = 0
    while True:
        hit = trigger(days, t0, t_end, side, after)
        if hit is None or not WITHDRAW_FROM:
            return hit
        t_d, _, kind, _ = hit
        if t_d < int(datetime.fromisoformat(WITHDRAW_FROM).replace(tzinfo=timezone.utc).timestamp()):
            return hit
        t_s = t_d + delay_s(t_d)
        at = next((x for x in days if x[0] >= t_s), None)
        if at is None:
            return hit
        g_thr, _, r_thr, _, _ = rule(t0, t_s)
        back = abs(at[1]) <= r_thr if kind in ("detach", "flip") else abs(at[1]) >= g_thr
        if not back:
            return hit
        log(f"{lab}: the {kind} decision cut {when(t_d)} withdrawn: the scale {at[1]:+.1%} off at its switch {when(at[0])}")
        after = at[0]


def thresholds(ts: int) -> tuple[float, float]:
    """(the detach / flip gap, the re-attach band) in force at ts."""
    if GAPS_FROM:
        f, g, r = GAPS_FROM.split(":")
        if ts >= int(datetime.fromisoformat(f).replace(tzinfo=timezone.utc).timestamp()):
            return float(g), float(r)
    return INT_GAP, REATT
# no trigger in a segment's first INT_START_S (its A ramp; WF_INT_START_DAYS, default the A ramp's length, at least 3 days)
INT_START_S = int(float(os.environ.get("WF_INT_START_DAYS", str(max(A_RAMP_S / 86400, 3)))) * 86400)
# WF_INT_START_FROM=YYYY-MM-DD:days (user, 2026-12-31: a 3-day A ramp): segments starting from that date have this
# blackout instead (a replayed cached chain keeps its own)
INT_START_FROM = os.environ.get("WF_INT_START_FROM", "")


def int_start(t0: int) -> int:
    if INT_START_FROM:
        f, dd = INT_START_FROM.split(":")
        if t0 >= int(datetime.fromisoformat(f).replace(tzinfo=timezone.utc).timestamp()):
            return int(float(dd) * 86400)
    return INT_START_S
INT_END_S, INT_TAIL_S = 15 * 86400, 90 * 86400
# WF_MID_FIT_DAYS (user, 2026-12-28: "in early starts lookahead is 9 months but later they are smaller ... they should be
# always 9 month lookaheads"): a re-decision's windows run this many days from its switch (e.g. 273, as the regular
# decisions: G90 over months 6-9) instead of to the half-year's end + 90 days (a June re-decision saw ~3.5 months)
MID_FIT_S = int(float(os.environ.get("WF_MID_FIT_DAYS", "0")) * 86400)
# WF_EVENT_FROM=<decision>, e.g. 2023-01 (user, 2026-12-28: "instead of forced decisions every half a year - forced
# re-decisions if there were no re-decisions for 6 months"): from that decision on the chain is event-driven to the
# tape's end - the triggers re-decide as before (detach / re-attach / the other side), and a decision is forced when
# WF_FORCE_DAYS (default 182) pass without a switch (its switch exactly then, its cut INT_DELAY_S before; the attached
# objective, or the detached one if the scale is INT_GAP+ off at the cut, then in catch-up mode); no half-year
# boundaries, so no end-of-half-year dead zone either (only the tape's end). Needs WF_MID_FIT_DAYS (else FIT_S).
EVENT_FROM = os.environ.get("WF_EVENT_FROM", "")
FORCE_S = int(float(os.environ.get("WF_FORCE_DAYS", "182")) * 86400)
# WF_PAIN=donation:rpf:hold_up (user, 2026-12-30: "reattachments looking still at 9 months, however charging maxpain for
# detachments on F4 paths"): every decision on regular settings (side 0) is scored with max pain on its continuations -
# after each detachment trigger (+ the delay) the catch-up at these settings (A kept) until back within 2% (+ the
# delay), then its settings again (harness-yb-pain.patch; WF_EVALUATOR built with it), e.g. 0.06:0.10:0.01
PAIN = [float(x) for x in os.environ["WF_PAIN"].split(":")] if os.environ.get("WF_PAIN") else None
# WF_TAIL_DAYS=N (user, 2026-12-31: 3-month windows with the check "at least one moment attached 3 months after the
# decision"): every search's tail metrics (G90 / T90 in the objectives) over the window's last N days instead of 90 -
# with WF_FIT_DAYS = WF_MID_FIT_DAYS = 91, N = 30 checks days 61-91 (evaluate.with_stop; harness-yb-tail-days.patch)
TAILD = {"tail_days": float(os.environ["WF_TAIL_DAYS"])} if os.environ.get("WF_TAIL_DAYS") else {}
# WF_MID_TAIL_DAYS=N (user, 2027-01-02: the end-of-window check for attached decisions only): searches on the detached
# objective (catch-ups) use this tail instead of WF_TAIL_DAYS, e.g. WF_TAIL_DAYS=14 (attached: days 78-91) with
# WF_MID_TAIL_DAYS=30 (catch-ups: back within 3% at least once in days 61-91, as -gw23)
TAILD_MID = {"tail_days": float(os.environ["WF_MID_TAIL_DAYS"])} if os.environ.get("WF_MID_TAIL_DAYS") else TAILD
# WF_CATCHUP_FIT_DAYS=N (user, 2027-01-02: "-gy23's rules with catch-ups searched over 9 months, using -gu23's months 6-9
# check" - all three runs with 91-day catch-up windows stranded: on 3 months chasing never looked worth its cost):
# searches on the detached objective look N days ahead from their switch, whatever WF_FIT_DAYS / WF_MID_FIT_DAYS give
# the attached ones (e.g. 273 with WF_MID_TAIL_DAYS=90: back within 3% at least once in months 6-9, as -gu23)
CATCHUP_FIT_S = int(float(os.environ.get("WF_CATCHUP_FIT_DAYS", "0")) * 86400)
# WF_RECHECK=N[:M] (user, 2026-12-31: "if we reparametrize well into the dip again rather than just the beginning -
# optimizer may as well decide that it will bounce soon or that it is pointless to chase ... 3-7 days or so"): in the
# event-driven chain a catch-up segment that no trigger or forced re-decision ended first is re-decided N days after its
# switch (the cut; the switch the delay later) - on the regular objective if the scale is within the re-attach band
# then, else on the detached objective on the side it is on - and a catch-up segment a re-check started, every M days
# (default 30) while the pool stays detached
RECHECK = [float(x) for x in os.environ["WF_RECHECK"].split(":")] if os.environ.get("WF_RECHECK") else None
# WF_DELAY_FROM=YYYY-MM-DD:days (user, 2026-12-30: "1 day for decision instead of 7" - a manager account switches the
# settings a day after the trigger, without a vote): for cuts from that date on, the cut-to-switch delay is `days`
# (WF_INTERVENE's before it, so a replayed cached chain keeps its switches; the A ramp unchanged)
DELAY_FROM = os.environ.get("WF_DELAY_FROM", "")


def delay_s(ts: int) -> int:
    """The cut-to-switch delay of a re-decision cut at ts."""
    if DELAY_FROM:
        f, dd = DELAY_FROM.split(":")
        if ts >= int(datetime.fromisoformat(f).replace(tzinfo=timezone.utc).timestamp()):
            return int(float(dd) * 86400)
    return INT_DELAY_S
# the first decision's paths: "year" (fresh F4 paths of the calendar year, the methodology so far) or "cont"
# (continuations from the vote a week before it, a fresh pool on each, over FIT_S like every later decision; user,
# 2026-12-20: the whole chain on the 9-month window, the first decision included)
FIRST = os.environ.get("WF_FIRST", "year")
# the pick (user, 2026-12-20): the highest net yield among the finalists, the search's frontier included, within TOL_NET
# of the best holder outcome (0: the best outcome)
TOL_NET = float(os.environ.get("WF_TOL_NET", "0.01"))
# the incumbent (user, 2026-12-20): the previous decision's pick joins the finalists and stays unless a finalist beats it
# by more than INC_MARGIN of the holder outcome (negative: off)
INC_MARGIN = float(os.environ.get("WF_INC_MARGIN", "0.01"))
# the net yield (mean APY less the peg expense) a pick must keep (user, 2026-12-18: 1%); the search asks NET_MARGIN more,
# as its best sits on the boundary and fresh paths would otherwise knock every such candidate out (H2 2020 at 0%)
MIN_NET, NET_MARGIN = 0.01, 0.0025
# the tail cap: the worst 25% of the weekly TRD within live's at the pick; the search asks for 0.90 x live's, for the
# same reason (2026-12-19: the 2020-01 search's best sat on the cap and every near-best broke it on fresh paths; at a
# 0.95 margin still, the search's best went from 0.948 x live's on its 2000 paths to 1.017 x on the 4000 fresh ones)
CAP_REL, CAP_MARGIN = 1.0, 0.10
A_LO, A_HI = 5000.0, float(os.environ.get("WF_A_HI", "500000"))  # WF_A_HI: a lower cap on A (user, 2026-12-24: 100,000)
START_U = ("0.700000,0.000000,0.317394,0.654313,0.473197,0.302765,0.273003,0.500000,0.305865,0.519798,0.437618,"
           "0.606912,0.682606,0.223607,0.210526")  # live with the hold at 0.1% / 5%, as the v15 searches started
# the capture searched up to 0.9 from H2 2020 on (user, 2026-12-21: arbitrage traders say a pool that keeps more than
# 90% of the edge above the base fee is not worth their while; the model has no such cost, so it sees the capture as
# nearly flat); a search bound, so H1 2020's run (0 .. 0.99, space.py's range) still decodes under its own
CAPTURE_LIVE, CAPTURE_LO, CAPTURE_HI = 0.875, 0.0, 0.9
# WF_DROP_DIMS: parameters left out of the search, so held at live's values like every unsearched one, with their start
# coordinates dropped too (user, 2026-12-23: the policy's step_cap and the pool's adjustment_step_max are both per-touch
# caps on the same price_scale move, interchangeable in the simulator; on chain many transactions fit in a block, so a
# per-touch cap does not set the speed and the policy should: WF_DROP_DIMS=step_cap,adj_step_max, live's 0.3% / 0.6%)
DROP_DIMS = [d for d in os.environ.get("WF_DROP_DIMS", "").split(",") if d]
if DROP_DIMS:
    _base = [d for d in DIMS.split(",") if d not in ("A", "capture")]  # START_U's coordinates (A and capture appended)
    assert len(_base) == len(START_U.split(",")) and all(d in _base for d in DROP_DIMS), DROP_DIMS
    START_U = ",".join(u for d, u in zip(_base, START_U.split(",")) if d not in DROP_DIMS)
    DIMS = ",".join(d for d in DIMS.split(",") if d not in DROP_DIMS)


def a_bounds(a_prev: float | None) -> tuple[float, float]:
    """A's search range: within 10x of the carried A (one ramp_A_gamma), inside A_LO .. A_HI."""
    if a_prev is None:
        return A_LO, A_HI
    return max(A_LO, a_prev / 10), min(A_HI, a_prev * 10)


# WF_ADD_DIMS: parameters added to the search after A and capture, name:start (the start in [0, 1] coordinates), e.g.
# detach_gap:0.1,detach_rpf:0.206 (user, 2026-12-26: the detach override, which kept the H2 2023 1% pick attached through
# the Feb-Mar 2024 rally on the real tape: while |price_oracle / price_scale - 1| >= detach_gap, RPF = detach_rpf)
ADD_DIMS = [tuple(x.split(":")) for x in os.environ.get("WF_ADD_DIMS", "").split(",") if x]
if ADD_DIMS:
    DIMS = DIMS + "," + ",".join(d for d, _ in ADD_DIMS)


def start_u(a_lo: float, a_hi: float, a_start: float) -> str:
    """Live with the hold at 0.1% / 5% (as the v15 searches started), A at the carried A (no ramp) and the live capture;
    then WF_ADD_DIMS's starts. A carried from outside the range (WF_A_HI below it) starts at the nearest bound."""
    a_start = min(max(a_start, a_lo), a_hi)
    return (START_U + f",{(np.log(a_start) - np.log(a_lo)) / (np.log(a_hi) - np.log(a_lo)):.6f}"
            + f",{(CAPTURE_LIVE - CAPTURE_LO) / (CAPTURE_HI - CAPTURE_LO):.6f}"
            + "".join(f",{float(u):.6f}" for _, u in ADD_DIMS))


# WF_CATCHUP_A_FLOOR=1 (user, 2026-12-28: "catch up cannot ramp A down"): a decision made with the detached objective
# (catch-up / other-side re-decisions, and regular decisions detached at the vote) searches A only from the carried A up;
# both of -gs189's large losses were such decisions ramping A 100k -> 10k under a 10-25% gap (Jul 2023 -3.9%, Mar 2024
# -9.5%; Mar-Jun 2024 with A held: -0.7% vs -7.3%, re-attached a month later)
CATCHUP_A_FLOOR = os.environ.get("WF_CATCHUP_A_FLOOR", "0") == "1"


def search_args(gens: int, a_prev: float | None = None, a_floor: bool = False) -> list[str]:
    lo, hi = a_bounds(a_prev)
    if a_floor and a_prev is not None:
        lo = max(lo, min(a_prev, hi))
    if lo >= hi * 0.999:  # the floor at or above the cap (WF_A_HI below the carried A): A held at the cap, a 2% sliver
        lo = hi * 0.98
    extra = os.environ.get("WF_EXTRA_BOUNDS", "")  # e.g. detach_gap=0.02:0.1,detach_rpf=0:0.3 (the catch-up-only override)
    return ["--objective", "gm60_adj", "--dims", DIMS, "--bounds",
            f"rpf=0.1:0.6,A={lo:g}:{hi:g},capture={CAPTURE_LO:g}:{CAPTURE_HI:g}" + (f",{extra}" if extra else ""), "--fixed", "hold_enable=1",
            "--sigma0", "0.2", "--popsize", "16", "--generations", str(gens), "--patience", str(PATIENCE),
            "--mask-q", "65", "--mask-stat", "geocvar", "--fee-mode", "searched", "--holder", HOLDER,
            *(["--holder-soft", HOLDER_SOFT] if HOLDER_SOFT else []), *(["--min-gens", str(MIN_GENS)] if MIN_GENS else []),
            *(["--floor-reserve"] if FLOOR_RESERVE else []),
            "--floor-lam", "10", "--tail-cap-q", "75", "--tail-cap-rel", str(CAP_REL - CAP_MARGIN), "--min-net", str(MIN_NET + NET_MARGIN),
            "--start-u", start_u(lo, hi, a_prev or 50000.0)]


def jan1(y: int) -> int:
    return int(datetime(y, 1, 1, tzinfo=timezone.utc).timestamp())


YEAR_S = 365 * 86400


def decisions(first: str = "2020-01", last: str = "2026-07") -> list[tuple[str, int]]:
    """(label, time) of each decision: 1 January and 1 July, from first to last."""
    out = []
    for y in range(2018, 2027):
        for m in (1, 7):
            lab = f"{y}-{m:02d}"
            if first <= lab <= last:
                out.append((lab, int(datetime(y, m, 1, tzinfo=timezone.utc).timestamp())))
    return out


def stamp() -> str:
    return time.strftime("%H:%M", time.gmtime())


def log(msg: str) -> None:
    print(f"{stamp()} {msg}", flush=True)


def py(script: str, args: list[str], env: dict, logfile: Path) -> None:
    with open(logfile, "a") as fh:
        p = subprocess.run([sys.executable, str(OPT / script), *args], cwd=ROOT, env={**os.environ, **env},
                           stdout=fh, stderr=subprocess.STDOUT)
    if p.returncode:
        raise SystemExit(f"{script} failed: see {logfile}")


def candidate(run: str) -> tuple[dict, dict]:
    """(the run's pick, live), with the same keys, as the evaluator takes them."""
    import driver as D
    import pps_trace as PT
    _, (cand, live) = PT.candidates(run, "chosen")
    cand, live = D.same_keys([cand, live])
    return cand, live


def evaluate(tag: str, cands: list[dict], wf: dict, ids: list[int], a) -> Path:
    """One generation of candidates on the walk-forward source, through the cluster (or locally)."""
    from optimize import evaluate_jobs
    d = OUT / tag
    out = d / "eval"
    if out.exists() and all((out / f"{i:04d}.npz").exists() for i in ids):
        return out
    d.mkdir(parents=True, exist_ok=True)
    gen = d / "gen.json"
    gen.write_text(json.dumps({"source": "wf", "candidates": cands, "fees": [], "wf": wf}))
    got = evaluate_jobs([(gen, out, ids, "wf")], Namespace(hosts=a.hosts, procs=a.procs, workers=a.workers, stall=300.0,
                                                           local=a.local, run=f"wf-{tag}"), d / "logs")[0]
    if len(got) < len(ids):
        raise SystemExit(f"{tag}: {len(ids) - len(got)} of {len(ids)} paths missing")
    return out


def fit(lab: str, t: int, a, env: dict, prev: str | None, a_prev: float | None, mid: dict | None = None,
        obj: str | None = None, side: int = 0) -> str:
    """The fit at decision `lab` (time t), one year forward: on fresh F4 paths of t's calendar year (the first
    decision, a 1 January) or on continuations from the vote, each path from its own state at t. mid (a re-decision
    within a half-year): {"cut": the detection day, "t_end": the half-year's end}: continuations cut at the detection,
    each path from its state at t after the delay run (vote-<lab>), windows to t_end + 90 days. side (mid["side"] in a
    re-decision): the catch-up side the settings start on (0: regular settings), for an objective with base stop -
    the spec's "stop": [mode, side, delay days, forced limit days] (evaluate.with_stop)."""
    run = f"wf{TAG}-fit-{lab}"
    rd = RES / run
    if (rd / "chosen.json").exists():
        return run
    rd.mkdir(parents=True, exist_ok=True)
    common = ["--hosts", a.hosts, "--procs", str(a.procs), "--workers", str(a.workers), "--stall", "300"] + \
        (["--local"] if a.local else [])
    y = datetime.fromtimestamp(t, timezone.utc).year
    e = {**env, "SCAN_WINDOW": f"y{y}", "SCAN_F4": F4_YEAR}
    spec_obj = obj or (mid.get("obj", MID_OBJ) if mid is not None else YIELD_OBJ)
    sd = int(mid.get("side", 0)) if mid is not None else side
    stop = [2 if sd else 1, sd, delay_s(mid["cut"] if mid is not None else t) / 86400 if INTERVENE else 8.0, FORCE_S / 86400]
    STOP = {"stop": stop} if spec_obj and spec_obj.startswith("stop:") else {}
    det = spec_obj == MID_OBJ and MID_OBJ != YIELD_OBJ  # a search on the detached objective (a catch-up)
    TD = TAILD_MID if det else TAILD  # the tail window of this search
    CF = CATCHUP_FIT_S if det and CATCHUP_FIT_S else 0  # a catch-up's own look-ahead (WF_CATCHUP_FIT_DAYS)
    RAMP = seg_ramp(1 if det else 0, t)  # its ramp to the new A (WF_CATCHUP_A_RAMP_DAYS)
    if PAIN and not sd:  # max pain on the regular settings' continuations (needs stop mode 1 in the harness)
        STOP = {"stop": stop, "pain": PAIN}
    if mid is not None:
        h_end = t + CF if CF else t + MID_FIT_S if MID_FIT_S else mid["t_end"] + INT_TAIL_S
        wf = {"cut": mid["cut"], "T0": t, "H": (h_end - t) // 3600, "gen_end": t + YEAR_S, "f4": F4_WF,
              "state_dir": str(OUT / f"vote-{lab}" / "dumps"), "state_ts": t, "a_ramp_s": RAMP, **CASH, **COND, **STOP, **TD}
        (rd / "wf.json").write_text(json.dumps(wf, indent=1))
        src = ["--source", "wf", "--wf", str(rd / "wf.json"), "--cache-inputs", "wf"]
    elif prev is None and FIRST == "cont":  # continuations from the vote before it, a fresh pool on every path
        wf = {"cut": t - VOTE_S, "T0": t, "H": (CF or FIT_S) // 3600, "gen_end": t + YEAR_S, "f4": F4_WF, **COND, **STOP, **TD}
        (rd / "wf.json").write_text(json.dumps(wf, indent=1))
        src = ["--source", "wf", "--wf", str(rd / "wf.json"), "--cache-inputs", "wf"]
    elif prev is None:
        if not lab.endswith("-01"):
            raise SystemExit("the first decision must be a 1 January (fresh F4 of the calendar year)")
        src = ["--source", "f4", "--cache-inputs", "f4"]
    else:
        cut = t - VOTE_S
        wf = {"cut": cut, "T0": t, "H": (CF or FIT_S) // 3600, "gen_end": t + YEAR_S, "f4": F4_WF,
              "state_dir": str(OUT / f"vote-{prev}" / "dumps"), "state_ts": t, "a_ramp_s": RAMP, **CASH, **COND, **STOP, **TD}
        (rd / "wf.json").write_text(json.dumps(wf, indent=1))
        src = ["--source", "wf", "--wf", str(rd / "wf.json"), "--cache-inputs", "wf"]
    if not (rd / "best.json").exists() or "done:" not in (rd / "driver.log").read_text(errors="ignore"):
        log(f"{run}: search")
        detached = (obj or (mid.get("obj", MID_OBJ) if mid is not None else YIELD_OBJ)) == MID_OBJ and MID_OBJ != YIELD_OBJ
        sa = search_args(a.gens, a_prev, a_floor=CATCHUP_A_FLOOR and detached)
        if YIELD_OBJ:  # G in R's place; R's tail cap (relative to live) dropped, as in the comparison
            for flag in ("--tail-cap-q", "--tail-cap-rel"):
                i = sa.index(flag)
                del sa[i:i + 2]
            sa += ["--yield-obj", obj or (mid.get("obj", MID_OBJ) if mid is not None else YIELD_OBJ)]
        py("optimize.py", ["--run", run, *src, "--ids", a.search_ids, *sa, *common], e, rd / "driver.log")
    log(f"{run}: pick on {a.val_ids}")
    if YIELD_OBJ:
        g_pick(run, a)
        return run
    inc = (["--incumbent-run", f"wf{TAG}-fit-{prev}", "--incumbent-margin", str(INC_MARGIN)]
           if prev is not None and INC_MARGIN >= 0 else [])
    py("finalists.py", ["--run", run, "--ids", a.val_ids, "--min-net", str(MIN_NET), "--tail-cap-rel", str(CAP_REL),
                        "--tol-net", str(TOL_NET), *inc, *common], e, rd / "finalists.log")
    return run


def g_pick(run: str, a) -> None:
    """The pick by the run's own --yield-obj (G): the search's six best distinct settings (yield_exp.distinct_best) and
    live on the pick paths, the best of the six; its coordinates into chosen.json, the table into pick.txt."""
    import driver as D_
    import optimize as O
    import yield_exp as Y
    from runner import parse_ids
    from space import FEE_KEY, LIVE_FEE, run_candidate, run_live
    rd = RES / run
    if (rd / "chosen.json").exists():
        return
    cfg = json.loads((rd / "config.json").read_text())
    spec, holder = O.parse_yield(cfg["yield_obj"]), tuple(map(float, cfg["holder"].split(":")))
    best = Y.distinct_best(rd, 6)
    live = {**run_live(cfg), **D_.OFF, FEE_KEY: LIVE_FEE}
    cands = [{**live, **run_candidate(cfg, u)} for _, u, _ in best] + [live]
    d = rd / "pick"
    d.mkdir(exist_ok=True)
    gen = d / "gen.json"
    gen.write_text(json.dumps({"source": "wf", "candidates": cands, "fees": [], "wf": cfg["wf"]}))
    O.WF.update(cfg["wf"])
    got = O.evaluate_jobs([(gen, d / "eval", parse_ids(a.val_ids), "wf")],
                          Namespace(hosts=a.hosts, procs=a.procs, workers=a.workers, stall=300.0, local=a.local,
                                    run=f"{run}-pick"), d / "logs")[0]
    _, T, ext = O.summarise(d / "eval", got, len(cands), 1, O.days_of("wf"), keys=("pool_harvest_share",))
    M = [Y.metrics(ext, T, spec, holder, c) for c in range(len(cands))]
    ch = int(np.argmax([m["objective"] for m in M[:len(best)]]))
    names = [f"{n} (search {v:+.2%})" for n, _, v in best] + ["live"]
    L = [f"{run}: {cfg['yield_obj']} on {len(got)} pick paths ({a.val_ids})",
         f"{'setting':34s} {'objective':>9s} {'APY':>7s} {'net':>7s} {'gm60 mean':>9s} {'60d<=0':>7s} {'wk tail35':>9s} "
         f"{'TRD mean':>8s} {'no reatt':>8s} {'wiped':>6s} {'100%RPF':>7s} | fee  capture"]
    for c, (n, m) in enumerate(zip(names, M)):
        L.append(f"{'-> ' if c == ch else '   '}{n[:31]:31s} {m['objective']*100:8.2f}% {m['apy']*100:6.2f}% {m['net']*100:6.2f}% "
                 f"{m['gm60_mean']*100:8.2f}% {m['loss60']*100:6.1f}% {m['wk_tail']*100:8.2f}% {m['trd_mean']*100:7.2f}% "
                 f"{m['no_reattach']*100:7.1f}% {m['wiped']*100:5.1f}% {m['harvest']*100:6.1f}% | "
                 f"{cands[c]['policy_params.0']*1e4:.0f} bp {cands[c]['policy_params.1']:.2f}"
                 + (f" | life {m['life_days']:.0f} d, ended by a trigger {m['life_trig']:.0%}, yield over it "
                    f"{m['life_apy']*100:.2f}%" if "life_days" in m else ""))
    (rd / "pick.txt").write_text("\n".join(L) + "\n")
    (rd / "chosen.json").write_text(json.dumps(best[ch][1]))


def real_half(lab: str, t: int, t_end: int, vote: int | None, label: str, cand: dict, state: Path | None,
              a, ramp_s: int | None = None) -> tuple[Path, Path | None]:
    """The real tape from decision t to t_end with these settings, the pool from `state` (None: fresh); its end state
    and its state at the next vote (None after the last decision)."""
    end_req = t_end + 60  # past the last event: the end state
    wf = {"T0": t, "H": (t_end - t) // 3600, "dump_ts": ([vote] if vote else []) + [end_req],
          "dump_dir": str(OUT / f"{label}-real-{lab}" / "dumps"), "a_ramp_s": ramp_s or A_RAMP_S, **COND}
    if state is not None:
        wf["state_file"] = str(state)
        wf.update(CASH)
    evaluate(f"{label}-real-{lab}", [cand], wf, [0], a)
    d = OUT / f"{label}-real-{lab}" / "dumps"
    return d / f"0000-{end_req}.json", (d / f"0000-{vote}.json" if vote else None)


def vote_week(lab: str, t_next: int, cand: dict, vote_state: Path, a) -> None:
    """The vote week before decision t_next on each continuation path (search and pick paths), from the real vote
    state with the current settings; each path's state at t_next. The path is generated to t_next + 1 year, as the fit
    after it slices the same path."""
    cut = t_next - VOTE_S
    wf = {"cut": cut, "T0": cut, "H": VOTE_S // 3600, "gen_end": t_next + YEAR_S, "f4": F4_WF, "state_file": str(vote_state),
          "dump_ts": [t_next], "dump_dir": str(OUT / f"vote-{lab}" / "dumps"), **CASH, **COND}
    from runner import parse_ids
    evaluate(f"vote-{lab}", [cand], wf, parse_ids(a.search_ids) + parse_ids(a.val_ids), a)


def delay_run(tag: str, t_cut: int, t_dec: int, cand: dict, state: Path, a) -> None:
    """The current settings from the real state at t_cut to t_dec on each continuation path cut at t_cut (the vote and
    calculation delay of a re-decision); each path's state at t_dec into vote-<tag>."""
    wf = {"cut": t_cut, "T0": t_cut, "H": (t_dec - t_cut) // 3600, "gen_end": t_dec + YEAR_S, "f4": F4_WF,
          "state_file": str(state), "dump_ts": [t_dec], "dump_dir": str(OUT / f"vote-{tag}" / "dumps"), **CASH, **COND}
    from runner import parse_ids
    evaluate(f"vote-{tag}", [cand], wf, parse_ids(a.search_ids) + parse_ids(a.val_ids), a)


def monitor(tag: str, t0: int, t_end: int, cand: dict, state: Path | None, a,
            ramp_s: int | None = None) -> list[tuple[int, float, Path]]:
    """The real tape from t0 to t_end with these settings and a state snapshot at every day boundary: (time, the
    scale's gap price_scale / price - 1 (signed: > 0 the scale above the price), the snapshot) per day."""
    step = rule(t0)[4]  # hourly snapshots for segments under WF_HOURLY_FROM
    days = list(range(t0 + step, t_end, step))
    wf = {"T0": t0, "H": (t_end - t0) // 3600, "dump_ts": days, "dump_dir": str(OUT / f"mon-{tag}" / "dumps"),
          "a_ramp_s": ramp_s or A_RAMP_S, **COND}
    if state is not None:
        wf["state_file"] = str(state)
        wf.update(CASH)
    evaluate(f"mon-{tag}", [cand], wf, [0], a)
    out = []
    for ts in days:
        f = OUT / f"mon-{tag}" / "dumps" / f"0000-{ts}.json"
        if f.exists():
            h = json.loads(f.read_text())["historical_state"]
            out.append((ts, float(h["price_scale"]) / float(h["last_prices"]) - 1.0, f))
    return out


def trigger(days: list[tuple[int, float, Path]], t0: int, t_end: int, side: int = 0,
            after: int = 0) -> tuple[int, Path, str, int] | None:
    """The first day, counted from INT_START_S after t0 and at most INT_END_S before t_end, that completes INT_DAYS
    snapshots in a row of: side 0 (regular settings): the scale at least INT_GAP off the price ("detach"); side +-1
    (catch-up settings, the pool detached with the scale above / below the price): within REATT of the price ("attach")
    or at least INT_GAP off on the other side ("flip", user 2026-12-27: it may detach the other way on the recovery).
    (time, snapshot, kind, the side of the gap then)."""
    run = {"detach": 0, "attach": 0, "flip": 0}
    for ts, gap, f in days:
        if ts < t0 + int_start(t0) or ts <= after:
            continue
        if ts > t_end - INT_END_S:
            return None
        sg = 1 if gap > 0 else -1
        g_thr, need, r_thr, need_r, _ = rule(t0, ts)
        if side == 0:
            cond = {"detach": abs(gap) >= g_thr}
        else:
            cond = {"attach": abs(gap) <= r_thr, "flip": side * gap <= -g_thr}
        for k in run:
            run[k] = run[k] + 1 if cond.get(k) else 0
            if run[k] >= (need_r if k == "attach" else need):
                return ts, f, k, sg
    return None


def event_chain(lab: str, t: int, cand: dict, state: Path | None, side: int, a, env: dict) -> None:
    """The event-driven chain from decision `lab` (time t, its pick `cand`, the pool's state there) to TAPE_END: monitor
    the segment in force, re-decide on the first trigger or when FORCE_S passes without a switch, carry the pool."""
    day = lambda x: datetime.fromtimestamp(x, timezone.utc).strftime("%Y-%m-%d")  # noqa: E731
    seg_t0, seg_state, seg_cand, n, last_sw = t, state, cand, 0, t
    by_rc = False  # the segment in force started by a re-check (WF_RECHECK)
    while True:
        days = monitor(f"{lab}-i{n}", seg_t0, TAPE_END, seg_cand, seg_state, a, seg_ramp(side, seg_t0))
        hit = live_trigger(days, seg_t0, TAPE_END, side, lab) if (not side or REATT) else None
        t_force = last_sw + FORCE_S - delay_s(last_sw + FORCE_S)
        forced = None
        if t_force <= TAPE_END - INT_END_S and (hit is None or hit[0] > t_force):
            forced = next(((ts, g, f) for ts, g, f in days if ts == t_force), None)
        rc = None
        if RECHECK and side:
            nd = (RECHECK[1] if len(RECHECK) > 1 else 30.0) if by_rc else RECHECK[0]
            t_rc = seg_t0 + int(nd * 86400)
            if t_rc <= TAPE_END - INT_END_S and (hit is None or hit[0] > t_rc) and (forced is None or forced[0] > t_rc):
                rc = next(((ts, g, f) for ts, g, f in days if ts == t_rc), None)
                if rc is not None:
                    forced = None
        if hit is None and forced is None and rc is None:
            break
        n += 1
        lab_m = f"{lab}-m{n}"
        if rc is not None:
            t_d, g, st_d = rc
            back = abs(g) <= thresholds(t_d)[1]
            obj, new_side = (REATT_OBJ, 0) if back else (MID_OBJ, 1 if g > 0 else -1)
            t_s = t_d + delay_s(t_d)
            log(f"{lab}: a re-check {nd:g} days into the catch-up, the scale {g:+.1%} off at the cut {day(t_d)}: re-deciding "
                f"({lab_m}) on the {'regular' if back else 'detached'} objective, the switch on {day(t_s)}")
        elif forced is not None:
            t_d, g, st_d = forced
            det = abs(g) >= thresholds(t_d)[0]
            obj, new_side = (MID_OBJ, 1 if g > 0 else -1) if det else (YIELD_OBJ, 0)
            t_s = t_d + delay_s(t_d)
            log(f"{lab}: no switch for {FORCE_S // 86400} days by {day(t_s)}, the scale {g:+.1%} off at the cut {day(t_d)}: "
                f"a forced re-decision ({lab_m}) on the {'detached' if det else 'attached'} objective, the switch on {day(t_s)}")
        else:
            t_d, st_d, kind, sg = hit
            t_s = t_d + delay_s(t_d)
            obj, new_side = (REATT_OBJ, 0) if kind == "attach" else (MID_OBJ, sg)
            if kind == "attach":
                log(f"{lab}: the scale within {rule(seg_t0, t_d)[2]:.1%} of the price {in_a_row(seg_t0, True)} by {when(t_d)}: "
                    f"re-deciding on the regular objective ({lab_m}), the switch on {day(t_s)}")
            else:
                log(f"{lab}: the scale {rule(seg_t0, t_d)[0]:.0%}+ {'above' if sg > 0 else 'below'} the price {in_a_row(seg_t0, False)} by "
                    f"{when(t_d)}{' (the other side, on the catch-up settings)' if kind == 'flip' else ''}: re-deciding "
                    f"({lab_m}), the switch on {day(t_s)}")
        delay_run(lab_m, t_d, t_s, seg_cand, st_d, a)
        st_s, _ = real_half(f"{lab}-s{n - 1}", seg_t0, t_s, None, "wf", seg_cand, seg_state, a, seg_ramp(side, seg_t0))
        run_m = fit(lab_m, t_s, a, env, None, float(seg_cand["pool.A"]),
                    mid={"cut": t_d, "t_end": t_s + FIT_S - INT_TAIL_S, "obj": obj, "side": new_side})
        seg_cand, _ = candidate(run_m)
        by_rc = rc is not None and new_side != 0
        seg_t0, seg_state, side, last_sw = t_s, st_s, new_side, t_s
    log(f"{lab}: the real tape to {day(TAPE_END)} with {lab}-m{n}'s pick (from {day(seg_t0)}; {n} re-decisions since {day(t)})")
    real_half(lab, seg_t0, TAPE_END, None, "wf", seg_cand, seg_state, a, seg_ramp(side, seg_t0))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hosts", default="")
    ap.add_argument("--procs", type=int, default=48)
    ap.add_argument("--workers", type=int, default=128)
    ap.add_argument("--local", action="store_true")
    ap.add_argument("--first", default="2020-01")
    ap.add_argument("--last", default="2026-07")
    ap.add_argument("--gens", type=int, default=200)
    ap.add_argument("--search-ids", default="1-2000")
    ap.add_argument("--val-ids", default="6001-10000")
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    D = decisions(a.first, a.last)
    if a.report:
        return report(D)
    OUT.mkdir(parents=True, exist_ok=True)
    env = {"SCAN_END": "1205", "SCAN_ORACLE": "binance"}
    state = state_live = vote_state = None
    prev = a_prev = None
    for k, (lab, t) in enumerate(D):
        obj, side0 = None, 0
        if DET_OBJ and INTERVENE and vote_state is not None:
            h = json.loads(Path(vote_state).read_text())["historical_state"]
            g = float(h["price_scale"]) / float(h["last_prices"]) - 1.0
            if abs(g) >= thresholds(t)[0]:
                obj = MID_OBJ
                side0 = (1 if g > 0 else -1) if DET_SIDE and REATT and (not DET_SIDE_FROM or lab >= DET_SIDE_FROM) else 0
                log(f"{lab}: the real scale {g:+.1%} off the price at the vote: the detached objective"
                    + (" (the half-year starts in catch-up mode)" if side0 else ""))
        run = fit(lab, t, a, env, prev, a_prev, obj=obj, side=side0)
        cand, live = candidate(run)
        a_prev = float(cand["pool.A"])
        if EVENT_FROM and lab >= EVENT_FROM:  # event-driven from here to the tape's end; live's chain half-yearly
            if obj is None or not side0:
                side0 = 0
            log(f"{lab}: event-driven from here (forced re-decisions after {FORCE_S // 86400} days without a switch)")
            event_chain(lab, t, cand, state, side0, a, env)
            for j in range(k, len(D)):
                lj, tj = D[j]
                tn = min(D[j + 1][1] if j + 1 < len(D) else TAPE_END, TAPE_END)
                state_live, _ = real_half(lj, tj, tn, None, "live", live, state_live, a)
            break
        t_next = D[k + 1][1] if k + 1 < len(D) else None
        t_end = min(t_next or TAPE_END, TAPE_END)
        vote = t_next - VOTE_S if t_next else None
        seg_t0, seg_state, seg_cand, nint, side = t, state, cand, 0, side0
        day = lambda x: datetime.fromtimestamp(x, timezone.utc).strftime("%Y-%m-%d")  # noqa: E731
        while INTERVENE and (not INT_FROM or lab >= INT_FROM) and nint < INT_MAX:
            if side and not REATT:  # without WF_REATTACH a catch-up pick holds to the half-year's end
                break
            hit = live_trigger(monitor(f"{lab}-i{nint}", seg_t0, t_end, seg_cand, seg_state, a, seg_ramp(side, seg_t0)), seg_t0,
                               t_end, side, lab)
            if hit is None:
                break
            t_d, st_d, kind, sg = hit
            t_s = t_d + delay_s(t_d)
            lab_m = f"{lab}-m{nint + 1}"
            where = "above" if sg > 0 else "below"
            if kind == "attach":
                log(f"{lab}: the scale within {rule(seg_t0, t_d)[2]:.1%} of the price {in_a_row(seg_t0, True)} by {when(t_d)}: "
                    f"re-deciding on the regular objective ({lab_m}), the switch on {day(t_s)}")
            else:
                log(f"{lab}: the scale {rule(seg_t0, t_d)[0]:.0%}+ {where} the price {in_a_row(seg_t0, False)} by {when(t_d)}"
                    f"{' (the other side, on the catch-up settings)' if kind == 'flip' else ''}: re-deciding ({lab_m}), "
                    f"the switch on {day(t_s)}")
            delay_run(lab_m, t_d, t_s, seg_cand, st_d, a)
            st_s, _ = real_half(f"{lab}-s{nint}", seg_t0, t_s, None, "wf", seg_cand, seg_state, a, seg_ramp(side, seg_t0))
            run_m = fit(lab_m, t_s, a, env, None, float(seg_cand["pool.A"]),
                        mid={"cut": t_d, "t_end": t_end, "obj": REATT_OBJ if kind == "attach" else MID_OBJ,
                             "side": 0 if kind == "attach" else sg})
            seg_cand, _ = candidate(run_m)
            seg_t0, seg_state, nint, side = t_s, st_s, nint + 1, 0 if kind == "attach" else sg
        cand = seg_cand
        a_prev = float(cand["pool.A"])
        log(f"{lab}: the real tape to {datetime.fromtimestamp(t_end, timezone.utc):%Y-%m-%d} with {run}'s pick"
            + (f" (from {day(seg_t0)} {lab}-m{nint}'s, after {nint} re-decision{'s' if nint > 1 else ''})" if nint else ""))
        state, vote_state = real_half(lab, seg_t0, t_end, vote, "wf", cand, seg_state, a, seg_ramp(side, seg_t0))
        state_live, _ = real_half(lab, t, t_end, None, "live", live, state_live, a)
        if t_next:
            log(f"{lab}: the vote week before {D[k + 1][0]} on the continuation paths")
            vote_week(lab, t_next, cand, vote_state, a)
        prev = lab
    log("walk-forward done")
    if not YIELD_OBJ:  # the report reads finalists.py's outputs
        report(D)


def report(D: list[tuple[str, int]]) -> None:
    from space import FEE_KEY, PARAMS, run_candidate, use_bounds
    L = ["Half-yearly walk-forward: each decision's pick, its forecast one year forward (4000 pick paths) and the real "
         "six months after it (the pool carried; APY annualised over the six months); live's settings on the same "
         "real chain", ""]
    L.append(f"{'decision':8s} {'pick':10s} {'A':>7s} {'fee bp':>6s} {'RPF':>5s} {'rally':>6s} | "
             f"{'year fcst: APY [10-90%]':>24s} {'net':>6s} {'holder':>7s} {'stuck':>5s} {'P(TRDmax>=30%)':>14s} | "
             f"{'real 6 m: APY':>13s} {'wk':>5s} {'TRD max':>7s} {'TRD end':>7s} | {'live APY':>8s} {'wk':>5s} {'TRD max':>7s} "
             f"{'TRD end':>7s}")
    for lab, t in D:
        rd = RES / f"wf{TAG}-fit-{lab}"
        fin = rd / "finalists-paths.npz"
        if not fin.exists() or not (OUT / f"wf-real-{lab}" / "eval" / "0000.npz").exists():
            L.append(f"{lab}: not done")
            continue
        z = np.load(fin, allow_pickle=True)
        names = [str(x) for x in z["names"]]
        picked = next(l[3:].split("  ")[0].split(" (search")[0].strip() for l in (rd / "finalists.txt").read_text().splitlines()
                      if l.startswith("->"))
        c = next(k for k, n in enumerate(names) if n.split(" (search")[0].strip() == picked)
        apy, trd = z["apy"][:, c].astype(float), z["trd_max"][:, c].astype(float)
        pr = z["pressure"][:, c].astype(float)
        net = np.expm1(np.log1p(apy) - 0.2 * np.where(pr >= 0, pr, 0.0))
        nz = lambda x: np.where(np.isfinite(x) & (x >= 0), x, 0.0)  # noqa: E731
        if "tail90min" in z.files:  # the holder outcome as the fit scored it (older fits: n/a)
            from optimize import holder_value, lower_mean
            HW = tuple(map(float, HOLDER.split(":")))
            st = nz(z["tail90min"][:, c].astype(float))
            parts = {"mean_trd": -np.expm1(np.minimum(z["trd_log_avg"][:, c].astype(float), 0)),
                     "worst_week": nz(z["T"][:, c].astype(float)), "stuck": st,
                     **({"gap": nz(z["gap90"][:, c].astype(float))} if "gap90" in z.files else {})}
            R = holder_value(net, parts, HW if "gap" in parts else HW[:4])
            ho, stuck = lower_mean(R, HW[3]), float(np.mean(st >= 0.05))
        else:
            ho = stuck = float("nan")
        r = np.load(OUT / f"wf-real-{lab}" / "eval" / "0000.npz")
        rl = np.load(OUT / f"live-real-{lab}" / "eval" / "0000.npz")
        g = lambda z_, k: float(z_[k][0, 0])  # noqa: E731
        cfg = json.loads((rd / "config.json").read_text())
        use_bounds(cfg.get("bounds", ""))
        p = run_candidate(cfg, json.loads((rd / "chosen.json").read_text()))
        fee, rpf, hu = p.get(FEE_KEY, np.nan), p.get(PARAMS["rpf"].key, np.nan), p.get("pool.hold_up", np.nan)
        A = p.get("pool.A", 50000.0)
        L.append(f"{lab:8s} {picked[:10]:10s} {A:7.0f} {fee * 1e4:6.0f} {rpf:5.2f} {hu:6.1%} | "
                 f"{np.mean(apy):7.1%} [{np.percentile(apy, 10):5.1%}-{np.percentile(apy, 90):5.1%}] "
                 f"{np.mean(net):+6.1%} {ho:+7.1%} {stuck:5.0%} {np.mean(trd >= .3):14.1%} | {g(r, 'yb_apy'):13.1%} "
                 f"{g(r, 'yb_trd_max_7d'):5.1%} {g(r, 'yb_trd_max'):7.1%} {g(r, 'yb_trd_final'):7.1%} | "
                 f"{g(rl, 'yb_apy'):8.1%} {g(rl, 'yb_trd_max_7d'):5.1%} {g(rl, 'yb_trd_max'):7.1%} {g(rl, 'yb_trd_final'):7.1%}")
    (OUT / "report.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
