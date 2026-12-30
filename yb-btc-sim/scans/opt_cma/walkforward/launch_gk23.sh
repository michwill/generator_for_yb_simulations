#!/usr/bin/env bash
# Test -gk23 (code copy yb-dd4, 75ac664): -gf23 exactly (chain A: A floor in catch-ups, 9-month re-decision searches,
# a detached regular decision starts in catch-up mode, half-yearly decisions + re-decisions, pg5a / pg3d, A <= 100k;
# 2023 - H1 2024 from -gs189's end-2022 state, its Jan 1 2023 decision copied from -gf23) with one change (user,
# 2026-12-31): re-decisions switch 1 day after the trigger instead of 8 (WF_DELAY_FROM=2023-01-01:1).
set -e
D=$HOME/generator_for_yb_simulations
S=$D/yb-btc-sim/scans/opt_cma/results; T=$D/yb-dd4/scans/opt_cma/results
mkdir -p $T/walkforward-gk23
for d in $S/wf-gs189-fit-2022-07 $S/wf-gs189-fit-2022-07-m*; do n=$(basename $d); [ -e $T/${n/gs189/gk23} ] || cp -a $d $T/${n/gs189/gk23}; done
for d in $S/walkforward-gs189/*2022-07*; do [ -e $T/walkforward-gk23/$(basename $d) ] || cp -a $d $T/walkforward-gk23/; done
[ -e $T/wf-gk23-fit-2023-01 ] || cp -a $D/yb-dd/scans/opt_cma/results/wf-gf23-fit-2023-01 $T/wf-gk23-fit-2023-01
cd $D/yb-dd4
R=scans/opt_cma/results
EV=$D/yb-btc-sim/build-gapmin/curve-fx-arb-harness/build/report-lean-gapmin/arb_evaluator_f64
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-a9,blade-b1,blade-b2,blade-b3,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
echo "$(date -u +%H:%M) test -gk23 (75ac664): -gf23 exactly (-gs189 to 2022 cached, the Jan 1 2023 decision copied from -gf23; WF_CATCHUP_A_FLOOR=1, WF_MID_FIT_DAYS=273, WF_DETACHED_SIDE=1, pg5a / pg3d, re-attach 2%, detach 5% x 3 days, half-yearly decisions + re-decisions) with re-decisions switching 1 day after the trigger (WF_DELAY_FROM=2023-01-01:1) instead of 8; real tape to 2024-07-01" > $R/walkforward-gk23.log
WF_TAG=-gk23 WF_OBJECTIVE=pg5a WF_OBJECTIVE_MID=pg3d WF_DETACHED_OBJ=1 WF_DETACHED_SIDE=1 WF_DETACHED_SIDE_FROM=2023-01 \
WF_CATCHUP_A_FLOOR=1 WF_MID_FIT_DAYS=273 WF_INTERVENE=0.05:3:99:8 WF_DELAY_FROM=2023-01-01:1 WF_REATTACH=0.02 \
WF_F4=f4_v18_9 WF_A_HI=100000 WF_TAPE_END=1719792000 WF_DROP_DIMS=step_cap,adj_step_max WF_HARVEST=0.004:0.002:600 \
WF_EVALUATOR=$EV WF_FIT_DAYS=273 WF_FIRST=cont WF_HOLDER_SOFT=1:1 SCAN_KLINES=$HOME/data/gena-native-ext-1223 \
nice -n 10 .venv/bin/python scans/opt_cma/walkforward/walkforward.py --hosts $H --procs 64 --workers 128 \
  --first 2022-07 --last 2024-01 --gens 80 >> $R/walkforward-gk23.log 2>&1 < /dev/null
