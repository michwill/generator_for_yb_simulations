#!/usr/bin/env bash
# Test -gy23 (code copy yb-dd7): -gu23's reactive policy on 3-month windows with the end-of-window attached check (user,
# 2027-01-02: "let's schedule a run with this metric next"; results/attach-thresholds.txt). Attached decisions pg2e -
# 2 points of gm60 per 1% of F4 paths above a 10% free level on which the pool is never within 2% of the price at any
# point in days 78-91 (WF_TAIL_DAYS=14); catch-ups pg3d with -gw23's check, back within 3% at least once in days 61-91
# (WF_MID_TAIL_DAYS=30). Every decision searched on the next 91 days (WF_FIT_DAYS = WF_MID_FIT_DAYS = 91), event-driven
# from 2023 with a forced re-decision after 91 days without a switch (as -gw23). -gu23's detection and repair: an hourly
# trigger from 2023 (detach / flip at 3% held 6 h, re-attach within 1.5% held 24 h; the daily 5% x 3 / 2% rules
# before), decisions withdrawn in their day if the pool re-attaches by itself, a 1-day switch, no A floor in catch-ups
# (A <= 100k), 3-day A ramps, a 3-day trigger blackout after a switch from 2023. F4 v19.2 (user, 2027-01-02: "since
# there are so many changes - I'd also do it based on 19.2 generator"; frozen f4_v19_2), the build-tail evaluator.
# 2023 - H1 2024 from -gs189's end-2022 state; the Jan 1 2023 decision searched afresh. Starts when -gw23 ends (ahead
# of -gx23, user 2027-01-02).
D=$HOME/generator_for_yb_simulations
until grep -qE "walk-forward done|Traceback|failed|FAILED|missing" $D/yb-dd5/scans/opt_cma/results/walkforward-gw23.log 2>/dev/null; do sleep 120; done
while pgrep -u michwill -f "scans/opt_cma/walkforward/walkforward.py" | while read p; do tr "\0" "\n" < /proc/$p/environ 2>/dev/null | grep -qx "WF_TAG=-gw23" && echo y; done | grep -q y; do sleep 60; done
set -e
S=$D/yb-btc-sim/scans/opt_cma/results; T=$D/yb-dd7/scans/opt_cma/results
mkdir -p $T/walkforward-gy23
for d in $S/wf-gs189-fit-2022-07 $S/wf-gs189-fit-2022-07-m*; do n=$(basename $d); [ -e $T/${n/gs189/gy23} ] || cp -a $d $T/${n/gs189/gy23}; done
for d in $S/walkforward-gs189/*2022-07*; do [ -e $T/walkforward-gy23/$(basename $d) ] || cp -a $d $T/walkforward-gy23/; done
cd $D/yb-dd7
R=scans/opt_cma/results
EV=$D/yb-btc-sim/build-tail/curve-fx-arb-harness/build/report-lean-tail/arb_evaluator_f64
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-a9,blade-b1,blade-b2,blade-b3,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
echo "$(date -u +%H:%M) test -gy23: -gu23's policy (hourly trigger 3% x 6 h / re-attach 1.5% x 24 h, withdrawal, 1-day switch, no A floor, 3-day A ramps, blackout 3 days) on 3-month windows (WF_FIT_DAYS = WF_MID_FIT_DAYS = 91), event-driven from 2023-01 (forced after 91 days without a switch); attached pg2e (never within 2% in days 78-91, 2 points per 1% above 10%; WF_TAIL_DAYS=14), catch-ups pg3d (back within 3% in days 61-91; WF_MID_TAIL_DAYS=30); A <= 100k, F4 v19.2, build-tail; -gs189 to 2022 cached, the Jan 1 2023 decision searched afresh; real tape to 2024-07-01" > $R/walkforward-gy23.log
WF_TAG=-gy23 WF_OBJECTIVE=pg2e WF_OBJECTIVE_MID=pg3d WF_DETACHED_OBJ=1 WF_DETACHED_SIDE=1 WF_DETACHED_SIDE_FROM=2023-01 \
WF_EVENT_FROM=2023-01 WF_FORCE_DAYS=91 WF_FIT_DAYS=91 WF_MID_FIT_DAYS=91 WF_TAIL_DAYS=14 WF_MID_TAIL_DAYS=30 \
WF_INTERVENE=0.05:3:99:8 WF_DELAY_FROM=2023-01-01:1 WF_REATTACH=0.02 \
WF_HOURLY_FROM=2023-01-01:0.03:6:0.015:24 WF_WITHDRAW_FROM=2023-01-01 \
WF_A_RAMP_DAYS=3 WF_INT_START_DAYS=7 WF_INT_START_FROM=2023-01-01:3 \
WF_F4=f4_v19_2 WF_A_HI=100000 WF_TAPE_END=1719792000 WF_DROP_DIMS=step_cap,adj_step_max WF_HARVEST=0.004:0.002:600 \
WF_EVALUATOR=$EV WF_FIRST=cont WF_HOLDER_SOFT=1:1 SCAN_KLINES=$HOME/data/gena-native-ext-1223 \
nice -n 10 .venv/bin/python scans/opt_cma/walkforward/walkforward.py --hosts $H --procs 64 --workers 128 \
  --first 2022-07 --last 2024-01 --gens 80 >> $R/walkforward-gy23.log 2>&1 < /dev/null
