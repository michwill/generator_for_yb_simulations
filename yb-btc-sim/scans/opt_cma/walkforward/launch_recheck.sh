#!/usr/bin/env bash
# Day-5 re-checks of three real catch-ups (user, 2026-12-31): -gv23's Mar 14 2023 (cut Mar 19), -gk23's Oct 27 2023 (cut
# Nov 1), -gj23's Feb 16 2024 (cut Feb 21); each re-decided with its chain's own settings (walkforward/recheck_replay.py)
# next to the running queue: --procs 16 --workers 32 each on the 18 blades (32 evaluators a blade per replay).
D=$HOME/generator_for_yb_simulations
cd $D/yb-dd4/scans/opt_cma
R=results
EV=$D/yb-btc-sim/build-gapmin/curve-fx-arb-harness/build/report-lean-gapmin/arb_evaluator_f64
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-a9,blade-b1,blade-b2,blade-b3,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
COMMON="WF_OBJECTIVE=pg5a WF_OBJECTIVE_MID=pg3d WF_DETACHED_OBJ=1 WF_DETACHED_SIDE=1 WF_DETACHED_SIDE_FROM=2023-01
WF_CATCHUP_A_FLOOR=1 WF_MID_FIT_DAYS=273 WF_INTERVENE=0.05:3:99:8 WF_DELAY_FROM=2023-01-01:1 WF_REATTACH=0.02
WF_F4=f4_v18_9 WF_TAPE_END=1719792000 WF_DROP_DIMS=step_cap,adj_step_max WF_HARVEST=0.004:0.002:600
WF_EVALUATOR=$EV WF_FIT_DAYS=273 WF_FIRST=cont WF_HOLDER_SOFT=1:1 SCAN_KLINES=$HOME/data/gena-native-ext-1223"
run() {  # tag, extra env, chain, seg, end
    echo "$(date -u +%H:%M) re-check $1: $3 $4 day 5, real tape to $5" > $R/recheck$1.log
    env $COMMON WF_TAG=$1 $2 setsid -f nice -n 10 ../../.venv/bin/python walkforward/recheck_replay.py $R/$3 $4 5 $5 \
        --hosts $H --procs 16 --workers 32 >> $R/recheck$1.log 2>&1 < /dev/null
}
run -rcv "WF_A_HI=100000 WF_HOURLY_FROM=2023-01-01:0.03:6:0.015:24 WF_WITHDRAW_FROM=2023-01-01" walkforward-gv23 2023-01-i4 2023-06-30
run -rck "WF_A_HI=100000" walkforward-gk23 2023-07-i2 2023-12-31
run -rcj "WF_A_HI=60000" walkforward-gj23 2024-01-i1 2024-06-30
