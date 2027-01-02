#!/usr/bin/env bash
# Test -gr23 (code copy yb-dd10): -gz23 with catch-ups ramping A over 1 day instead of 3 (user, 2027-01-02: "having A
# ramped down fast to chase might as well work" - "fast-ramp is a good idea"; WF_CATCHUP_A_RAMP_DAYS=1:2023-01-01 -
# twocrypto-ng's minimum ramp, for catch-up settings switched in from 2023, in their searches' paths and on the real
# tape; attached settings keep 3-day ramps, the trigger blackout after a switch stays 3 days). -gz23: -gy23's rules
# with attached decisions on 91-day windows (pg2e, never within 2% in days 78-91) and catch-ups on 273-day windows (pg3d,
# back within 3% in months 6-9); hourly trigger, withdrawal, 1-day switch, no A floor, event-driven with a forced
# re-decision after 91 days, A <= 100k, F4 v19.2, persistent sessions. Starts when -gz23 ends.
D=$HOME/generator_for_yb_simulations
until grep -qE "walk-forward done|Traceback|failed|FAILED|missing" $D/yb-dd9/scans/opt_cma/results/walkforward-gz23.log 2>/dev/null; do sleep 60; done
while pgrep -u michwill -f "scans/opt_cma/walkforward/walkforward.py" | while read p; do tr "\0" "\n" < /proc/$p/environ 2>/dev/null | grep -qx "WF_TAG=-gz23" && echo y; done | grep -q y; do sleep 30; done
set -e
S=$D/yb-btc-sim/scans/opt_cma/results; T=$D/yb-dd10/scans/opt_cma/results
mkdir -p $T/walkforward-gr23
for d in $S/wf-gs189-fit-2022-07 $S/wf-gs189-fit-2022-07-m*; do n=$(basename $d); [ -e $T/${n/gs189/gr23} ] || cp -a $d $T/${n/gs189/gr23}; done
for d in $S/walkforward-gs189/*2022-07*; do [ -e $T/walkforward-gr23/$(basename $d) ] || cp -a $d $T/walkforward-gr23/; done
cd $D/yb-dd10
R=scans/opt_cma/results
EV=$D/yb-btc-sim/build-tail/curve-fx-arb-harness/build/report-lean-tail/arb_evaluator_f64
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-a9,blade-b1,blade-b2,blade-b3,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
echo "$(date -u +%H:%M) test -gr23: -gz23 with 1-day A ramps for catch-ups from 2023 (WF_CATCHUP_A_RAMP_DAYS=1:2023-01-01); -gz23: -gy23's rules (hourly trigger 3% x 6 h / re-attach 1.5% x 24 h, withdrawal, 1-day switch, no A floor, 3-day A ramps, blackout 3 days; event-driven from 2023-01, forced after 91 days) with attached decisions on 91-day windows (pg2e, never within 2% in days 78-91; WF_TAIL_DAYS=14) and catch-ups on 273-day windows (pg3d, back within 3% in months 6-9; WF_CATCHUP_FIT_DAYS=273, WF_MID_TAIL_DAYS=90); A <= 100k, F4 v19.2, build-tail, persistent sessions; -gs189 to 2022 cached, the Jan 1 2023 decision searched afresh; real tape to 2024-07-01" > $R/walkforward-gr23.log
OPT_PERSIST=1 WF_TAG=-gr23 WF_OBJECTIVE=pg2e WF_OBJECTIVE_MID=pg3d WF_DETACHED_OBJ=1 WF_DETACHED_SIDE=1 WF_DETACHED_SIDE_FROM=2023-01 \
WF_EVENT_FROM=2023-01 WF_FORCE_DAYS=91 WF_FIT_DAYS=91 WF_MID_FIT_DAYS=91 WF_CATCHUP_FIT_DAYS=273 WF_CATCHUP_A_RAMP_DAYS=1:2023-01-01 WF_TAIL_DAYS=14 WF_MID_TAIL_DAYS=90 \
WF_INTERVENE=0.05:3:99:8 WF_DELAY_FROM=2023-01-01:1 WF_REATTACH=0.02 \
WF_HOURLY_FROM=2023-01-01:0.03:6:0.015:24 WF_WITHDRAW_FROM=2023-01-01 \
WF_A_RAMP_DAYS=3 WF_INT_START_DAYS=7 WF_INT_START_FROM=2023-01-01:3 \
WF_F4=f4_v19_2 WF_A_HI=100000 WF_TAPE_END=1719792000 WF_DROP_DIMS=step_cap,adj_step_max WF_HARVEST=0.004:0.002:600 \
WF_EVALUATOR=$EV WF_FIRST=cont WF_HOLDER_SOFT=1:1 SCAN_KLINES=$HOME/data/gena-native-ext-1223 \
nice -n 10 .venv/bin/python scans/opt_cma/walkforward/walkforward.py --hosts $H --procs 64 --workers 128 \
  --first 2022-07 --last 2024-01 --gens 80 >> $R/walkforward-gr23.log 2>&1 < /dev/null
