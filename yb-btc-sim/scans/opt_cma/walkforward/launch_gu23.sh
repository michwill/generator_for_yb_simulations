#!/usr/bin/env bash
# Test -gu23 (code copy yb-dd4): -gv23's policy (-gf23's structure with a 1-day switch; an hourly trigger from 2023 -
# detach / flip at 3% held 6 h, re-attach within 1.5% held 24 h; decisions withdrawn in their day if the pool
# re-attaches by itself) with no A floor (catch-ups may lower A; the cap stays 100k) and 3-day A ramps, the trigger
# blackout after a switch 3 days from 2023 (user, 2026-12-31: a ramp is much cheaper while the gap is still small; but
# ~2x more decisions may start ramps). 2023 - H1 2024 from -gs189's end-2022 state; the Jan 1 2023 decision searched
# afresh (no floor). Starts when -gv23 ends.
D=$HOME/generator_for_yb_simulations
until grep -qE "walk-forward done|Traceback|failed|FAILED|missing" $D/yb-dd4/scans/opt_cma/results/walkforward-gv23.log 2>/dev/null; do sleep 120; done
while pgrep -u michwill -f "scans/opt_cma/walkforward/walkforward.py" | while read p; do tr "\0" "\n" < /proc/$p/environ 2>/dev/null | grep -qx "WF_TAG=-gv23" && echo y; done | grep -q y; do sleep 60; done
set -e
cp /tmp/yb-sim-phil-michwill/walkforward_gj23.py $D/yb-dd4/scans/opt_cma/walkforward/walkforward.py
S=$D/yb-btc-sim/scans/opt_cma/results; T=$D/yb-dd4/scans/opt_cma/results
mkdir -p $T/walkforward-gu23
for d in $S/wf-gs189-fit-2022-07 $S/wf-gs189-fit-2022-07-m*; do n=$(basename $d); [ -e $T/${n/gs189/gu23} ] || cp -a $d $T/${n/gs189/gu23}; done
for d in $S/walkforward-gs189/*2022-07*; do [ -e $T/walkforward-gu23/$(basename $d) ] || cp -a $d $T/walkforward-gu23/; done
cd $D/yb-dd4
R=scans/opt_cma/results
EV=$D/yb-btc-sim/build-gapmin/curve-fx-arb-harness/build/report-lean-gapmin/arb_evaluator_f64
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-a9,blade-b1,blade-b2,blade-b3,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
echo "$(date -u +%H:%M) test -gu23: -gv23's policy (1-day switch, hourly trigger 3% x 6 h / re-attach 1.5% x 24 h, withdrawal) with no A floor and 3-day A ramps (blackout 3 days from 2023); -gs189 to 2022 cached, the Jan 1 2023 decision searched afresh; pg5a / pg3d, 9-month re-decision searches, A <= 100k; real tape to 2024-07-01" > $R/walkforward-gu23.log
WF_TAG=-gu23 WF_OBJECTIVE=pg5a WF_OBJECTIVE_MID=pg3d WF_DETACHED_OBJ=1 WF_DETACHED_SIDE=1 WF_DETACHED_SIDE_FROM=2023-01 \
WF_MID_FIT_DAYS=273 WF_INTERVENE=0.05:3:99:8 WF_DELAY_FROM=2023-01-01:1 WF_REATTACH=0.02 \
WF_HOURLY_FROM=2023-01-01:0.03:6:0.015:24 WF_WITHDRAW_FROM=2023-01-01 \
WF_A_RAMP_DAYS=3 WF_INT_START_DAYS=7 WF_INT_START_FROM=2023-01-01:3 \
WF_F4=f4_v18_9 WF_A_HI=100000 WF_TAPE_END=1719792000 WF_DROP_DIMS=step_cap,adj_step_max WF_HARVEST=0.004:0.002:600 \
WF_EVALUATOR=$EV WF_FIT_DAYS=273 WF_FIRST=cont WF_HOLDER_SOFT=1:1 SCAN_KLINES=$HOME/data/gena-native-ext-1223 \
nice -n 10 .venv/bin/python scans/opt_cma/walkforward/walkforward.py --hosts $H --procs 64 --workers 128 \
  --first 2022-07 --last 2024-01 --gens 80 >> $R/walkforward-gu23.log 2>&1 < /dev/null
