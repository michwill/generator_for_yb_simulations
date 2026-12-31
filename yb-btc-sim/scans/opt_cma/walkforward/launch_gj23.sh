#!/usr/bin/env bash
# Test -gj23 (code copy yb-dd4): -gk23 (-gf23 exactly with a 1-day switch: A floor in catch-ups, 9-month re-decision
# searches, half-yearly decisions + re-decisions, pg5a / pg3d, 2023 - H1 2024 from -gs189's end-2022 state) with A at
# most 60,000 (user, 2026-12-31). The first decision (a catch-up from the carried A 96.4k) is held at the cap: a one-off
# ramp to 60k, as -gt23's. Starts when -gk23 ends.
while pgrep -u michwill -f "scans/opt_cma/walkforward/walkforward.py" | while read p; do tr "\0" "\n" < /proc/$p/environ 2>/dev/null | grep -qx "WF_TAG=-gk23" && echo y; done | grep -q y; do sleep 120; done
set -e
D=$HOME/generator_for_yb_simulations
cp /tmp/yb-sim-phil-michwill/walkforward_gj23.py $D/yb-dd4/scans/opt_cma/walkforward/walkforward.py  # after -gk23 (it ran the older copy)
S=$D/yb-btc-sim/scans/opt_cma/results; T=$D/yb-dd4/scans/opt_cma/results
mkdir -p $T/walkforward-gj23
for d in $S/wf-gs189-fit-2022-07 $S/wf-gs189-fit-2022-07-m*; do n=$(basename $d); [ -e $T/${n/gs189/gj23} ] || cp -a $d $T/${n/gs189/gj23}; done
for d in $S/walkforward-gs189/*2022-07*; do [ -e $T/walkforward-gj23/$(basename $d) ] || cp -a $d $T/walkforward-gj23/; done
cd $D/yb-dd4
R=scans/opt_cma/results
EV=$D/yb-btc-sim/build-gapmin/curve-fx-arb-harness/build/report-lean-gapmin/arb_evaluator_f64
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-a9,blade-b1,blade-b2,blade-b3,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
echo "$(date -u +%H:%M) test -gj23: -gk23 (-gf23 + 1-day switch: A floor, 9-month re-decision searches, pg5a / pg3d, half-yearly + re-decisions) with A <= 60000 (the first decision held at the cap); -gs189 to 2022 cached; real tape to 2024-07-01" > $R/walkforward-gj23.log
WF_TAG=-gj23 WF_OBJECTIVE=pg5a WF_OBJECTIVE_MID=pg3d WF_DETACHED_OBJ=1 WF_DETACHED_SIDE=1 WF_DETACHED_SIDE_FROM=2023-01 \
WF_CATCHUP_A_FLOOR=1 WF_MID_FIT_DAYS=273 WF_INTERVENE=0.05:3:99:8 WF_DELAY_FROM=2023-01-01:1 WF_REATTACH=0.02 \
WF_F4=f4_v18_9 WF_A_HI=60000 WF_TAPE_END=1719792000 WF_DROP_DIMS=step_cap,adj_step_max WF_HARVEST=0.004:0.002:600 \
WF_EVALUATOR=$EV WF_FIT_DAYS=273 WF_FIRST=cont WF_HOLDER_SOFT=1:1 SCAN_KLINES=$HOME/data/gena-native-ext-1223 \
nice -n 10 .venv/bin/python scans/opt_cma/walkforward/walkforward.py --hosts $H --procs 64 --workers 128 \
  --first 2022-07 --last 2024-01 --gens 80 >> $R/walkforward-gj23.log 2>&1 < /dev/null
