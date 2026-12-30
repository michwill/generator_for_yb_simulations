#!/usr/bin/env bash
# Test -gt23 (code copy yb-dd4, 66165bb): -gs189 from its end-2022 state (its H2 2022 cached, as -ge23 / -gf23) with
# (user, 2026-12-30): no half-yearly re-scan - event-driven, a forced re-decision only after 182 days without a change;
# every decision searching the next 9 months (WF_MID_FIT_DAYS=273) on -gs189's objectives (pg5a attached, pg3d
# detached); a 1-day cut-to-switch delay for cuts from 2023; no A floor; A <= 60,000. Real tape to 2024-07-01.
set -e
D=$HOME/generator_for_yb_simulations
S=$D/yb-btc-sim/scans/opt_cma/results; T=$D/yb-dd4/scans/opt_cma/results
mkdir -p $T/walkforward-gt23
for d in $S/wf-gs189-fit-2022-07 $S/wf-gs189-fit-2022-07-m*; do n=$(basename $d); [ -e $T/${n/gs189/gt23} ] || cp -a $d $T/${n/gs189/gt23}; done
for d in $S/walkforward-gs189/*2022-07*; do [ -e $T/walkforward-gt23/$(basename $d) ] || cp -a $d $T/walkforward-gt23/; done
cd $D/yb-dd4
R=scans/opt_cma/results
EV=$D/yb-btc-sim/build-gapmin/curve-fx-arb-harness/build/report-lean-gapmin/arb_evaluator_f64
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-a9,blade-b1,blade-b2,blade-b3,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
echo "$(date -u +%H:%M) test -gt23 (66165bb): -gs189 to 2022 (cached), from 2023-01 -gs189's rules with: event-driven (forced re-decisions after 182 days without a switch, no half-yearly re-scan), every decision on the next 9 months (WF_MID_FIT_DAYS=273; pg5a attached, pg3d detached), a 1-day cut-to-switch delay for cuts from 2023-01-01, no A floor, A <= 60000; re-attach 2%, detach 5% x 3 days; real tape to 2024-07-01" > $R/walkforward-gt23.log
WF_TAG=-gt23 WF_OBJECTIVE=pg5a WF_OBJECTIVE_MID=pg3d WF_DETACHED_OBJ=1 WF_DETACHED_SIDE=1 WF_DETACHED_SIDE_FROM=2023-01 \
WF_EVENT_FROM=2023-01 WF_FORCE_DAYS=182 WF_MID_FIT_DAYS=273 WF_INTERVENE=0.05:3:99:8 WF_DELAY_FROM=2023-01-01:1 \
WF_REATTACH=0.02 WF_F4=f4_v18_9 WF_A_HI=60000 WF_TAPE_END=1719792000 WF_DROP_DIMS=step_cap,adj_step_max \
WF_HARVEST=0.004:0.002:600 WF_EVALUATOR=$EV WF_FIT_DAYS=273 WF_FIRST=cont WF_HOLDER_SOFT=1:1 \
SCAN_KLINES=$HOME/data/gena-native-ext-1223 \
nice -n 10 .venv/bin/python scans/opt_cma/walkforward/walkforward.py --hosts $H --procs 64 --workers 128 \
  --first 2022-07 --last 2024-01 --gens 80 >> $R/walkforward-gt23.log 2>&1 < /dev/null
