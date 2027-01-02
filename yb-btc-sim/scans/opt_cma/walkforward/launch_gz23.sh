#!/usr/bin/env bash
# Test -gz23 (code copy yb-dd9): -gy23's rules with catch-ups searched over 9 months (user, 2027-01-02: "-gy23's rules
# with catch-ups searched over 9 months, using -gu23's months 6-9 check" - "yes do it"). All three runs with 91-day
# catch-up windows (-gw23, -gx23, -gy23) stranded for good: on 3 months a catch-up never found chasing worth its cost;
# -gu23's 273-day catch-ups chased (A down to 13.7k by the March 2023 V) and never stranded. So: attached decisions as
# -gy23 - 91-day windows, pg2e (2 points per 1% of F4 paths above 10% never within 2% of the price in days 78-91;
# WF_TAIL_DAYS=14); catch-ups as -gu23 - 273-day windows (WF_CATCHUP_FIT_DAYS=273), pg3d with the check over months
# 6-9 (WF_MID_TAIL_DAYS=90: back within 3% at least once). -gu23's detection and repair: hourly trigger from 2023 (3% x
# 6 h, re-attach within 1.5% x 24 h), withdrawal, 1-day switch, no A floor, 3-day A ramps and blackout; event-driven
# from 2023 with a forced re-decision after 91 days without a switch (as -gy23); A <= 100k; F4 v19.2 (as -gy23);
# persistent simulator sessions (OPT_PERSIST=1). 2023 - H1 2024 from -gs189's end-2022 state.
D=$HOME/generator_for_yb_simulations
set -e
S=$D/yb-btc-sim/scans/opt_cma/results; T=$D/yb-dd9/scans/opt_cma/results
mkdir -p $T/walkforward-gz23
for d in $S/wf-gs189-fit-2022-07 $S/wf-gs189-fit-2022-07-m*; do n=$(basename $d); [ -e $T/${n/gs189/gz23} ] || cp -a $d $T/${n/gs189/gz23}; done
for d in $S/walkforward-gs189/*2022-07*; do [ -e $T/walkforward-gz23/$(basename $d) ] || cp -a $d $T/walkforward-gz23/; done
cd $D/yb-dd9
R=scans/opt_cma/results
EV=$D/yb-btc-sim/build-tail/curve-fx-arb-harness/build/report-lean-tail/arb_evaluator_f64
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-a9,blade-b1,blade-b2,blade-b3,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
echo "$(date -u +%H:%M) test -gz23: -gy23's rules (hourly trigger 3% x 6 h / re-attach 1.5% x 24 h, withdrawal, 1-day switch, no A floor, 3-day A ramps, blackout 3 days; event-driven from 2023-01, forced after 91 days) with attached decisions on 91-day windows (pg2e, never within 2% in days 78-91; WF_TAIL_DAYS=14) and catch-ups on 273-day windows (pg3d, back within 3% in months 6-9; WF_CATCHUP_FIT_DAYS=273, WF_MID_TAIL_DAYS=90); A <= 100k, F4 v19.2, build-tail, persistent sessions; -gs189 to 2022 cached, the Jan 1 2023 decision searched afresh; real tape to 2024-07-01" > $R/walkforward-gz23.log
OPT_PERSIST=1 WF_TAG=-gz23 WF_OBJECTIVE=pg2e WF_OBJECTIVE_MID=pg3d WF_DETACHED_OBJ=1 WF_DETACHED_SIDE=1 WF_DETACHED_SIDE_FROM=2023-01 \
WF_EVENT_FROM=2023-01 WF_FORCE_DAYS=91 WF_FIT_DAYS=91 WF_MID_FIT_DAYS=91 WF_CATCHUP_FIT_DAYS=273 WF_TAIL_DAYS=14 WF_MID_TAIL_DAYS=90 \
WF_INTERVENE=0.05:3:99:8 WF_DELAY_FROM=2023-01-01:1 WF_REATTACH=0.02 \
WF_HOURLY_FROM=2023-01-01:0.03:6:0.015:24 WF_WITHDRAW_FROM=2023-01-01 \
WF_A_RAMP_DAYS=3 WF_INT_START_DAYS=7 WF_INT_START_FROM=2023-01-01:3 \
WF_F4=f4_v19_2 WF_A_HI=100000 WF_TAPE_END=1719792000 WF_DROP_DIMS=step_cap,adj_step_max WF_HARVEST=0.004:0.002:600 \
WF_EVALUATOR=$EV WF_FIRST=cont WF_HOLDER_SOFT=1:1 SCAN_KLINES=$HOME/data/gena-native-ext-1223 \
nice -n 10 .venv/bin/python scans/opt_cma/walkforward/walkforward.py --hosts $H --procs 64 --workers 128 \
  --first 2022-07 --last 2024-01 --gens 80 >> $R/walkforward-gz23.log 2>&1 < /dev/null
