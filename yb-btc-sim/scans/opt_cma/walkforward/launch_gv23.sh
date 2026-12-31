#!/usr/bin/env bash
# Test -gv23 (code copy yb-dd4): -gk23 (-gf23 exactly with a 1-day switch: A floor, 9-month re-decision searches,
# half-yearly decisions + re-decisions, pg5a / pg3d, A <= 100k, 2023 - H1 2024 from -gs189's end-2022 state, the Jan 1
# 2023 decision copied from -gf23) with an hourly trigger from 2023 (user, 2026-12-31): detach / flip once the scale is
# 3%+ off the price at 6 hourly snapshots in a row, re-attach once within 1.5% at 24 in a row; segments monitored
# hourly; the cut at that hour, the switch a day later. (On -gs189's real tape the hourly 3% x 6 h fires 3.0 days earlier
# than 5% x 3 daily snapshots at a 5.0% gap instead of 8.3%, 2.1x as often.) A decision is withdrawn in its day if the
# pool re-attaches by itself (WF_WITHDRAW_FROM; user, 2026-12-31: the admin withdraws it). Starts when -gj23 ends.
D=$HOME/generator_for_yb_simulations
until grep -qE "walk-forward done|Traceback|failed|FAILED|missing" $D/yb-dd4/scans/opt_cma/results/walkforward-gj23.log 2>/dev/null; do sleep 120; done
while pgrep -u michwill -f "scans/opt_cma/walkforward/walkforward.py" | while read p; do tr "\0" "\n" < /proc/$p/environ 2>/dev/null | grep -qx "WF_TAG=-gj23" && echo y; done | grep -q y; do sleep 60; done
set -e
cp /tmp/yb-sim-phil-michwill/walkforward_gj23.py $D/yb-dd4/scans/opt_cma/walkforward/walkforward.py
S=$D/yb-btc-sim/scans/opt_cma/results; T=$D/yb-dd4/scans/opt_cma/results
mkdir -p $T/walkforward-gv23
for d in $S/wf-gs189-fit-2022-07 $S/wf-gs189-fit-2022-07-m*; do n=$(basename $d); [ -e $T/${n/gs189/gv23} ] || cp -a $d $T/${n/gs189/gv23}; done
for d in $S/walkforward-gs189/*2022-07*; do [ -e $T/walkforward-gv23/$(basename $d) ] || cp -a $d $T/walkforward-gv23/; done
[ -e $T/wf-gv23-fit-2023-01 ] || cp -a $D/yb-dd/scans/opt_cma/results/wf-gf23-fit-2023-01 $T/wf-gv23-fit-2023-01
cd $D/yb-dd4
R=scans/opt_cma/results
EV=$D/yb-btc-sim/build-gapmin/curve-fx-arb-harness/build/report-lean-gapmin/arb_evaluator_f64
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-a9,blade-b1,blade-b2,blade-b3,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
echo "$(date -u +%H:%M) test -gv23: -gk23 (-gf23 + 1-day switch) with an hourly trigger from 2023-01-01 (WF_HOURLY_FROM: detach / flip at 3% held 6 h, re-attach within 1.5% held 24 h; decisions withdrawn if back within 1.5% at their switch, WF_WITHDRAW_FROM); -gs189 to 2022 cached, the Jan 1 2023 decision copied from -gf23; real tape to 2024-07-01" > $R/walkforward-gv23.log
WF_TAG=-gv23 WF_OBJECTIVE=pg5a WF_OBJECTIVE_MID=pg3d WF_DETACHED_OBJ=1 WF_DETACHED_SIDE=1 WF_DETACHED_SIDE_FROM=2023-01 \
WF_CATCHUP_A_FLOOR=1 WF_MID_FIT_DAYS=273 WF_INTERVENE=0.05:3:99:8 WF_DELAY_FROM=2023-01-01:1 WF_REATTACH=0.02 \
WF_HOURLY_FROM=2023-01-01:0.03:6:0.015:24 WF_WITHDRAW_FROM=2023-01-01 \
WF_F4=f4_v18_9 WF_A_HI=100000 WF_TAPE_END=1719792000 WF_DROP_DIMS=step_cap,adj_step_max WF_HARVEST=0.004:0.002:600 \
WF_EVALUATOR=$EV WF_FIT_DAYS=273 WF_FIRST=cont WF_HOLDER_SOFT=1:1 SCAN_KLINES=$HOME/data/gena-native-ext-1223 \
nice -n 10 .venv/bin/python scans/opt_cma/walkforward/walkforward.py --hosts $H --procs 64 --workers 128 \
  --first 2022-07 --last 2024-01 --gens 80 >> $R/walkforward-gv23.log 2>&1 < /dev/null
