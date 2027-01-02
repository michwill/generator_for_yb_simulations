#!/usr/bin/env bash
# -gy23 continued in code copy yb-dd8 with persistent per-path simulator sessions (OPT_PERSIST=1, persist.py: each
# search's paths loaded and built once per host, results bundled per host; identical results to the per-generation
# route, generations ~5 s instead of ~17-25 s) - user, 2027-01-02: "apply it to gy23 run so that it already runs
# faster". Its completed decisions (to the Jan 16 2023 re-attachment, 2023-01-m1) copied from yb-dd7 beforehand; the
# Jan 22 catch-up's search (2023-01-m2, interrupted at generation ~17) starts over. Settings exactly as launch_gy23.sh.
D=$HOME/generator_for_yb_simulations
set -e
cd $D/yb-dd8
R=scans/opt_cma/results
EV=$D/yb-btc-sim/build-tail/curve-fx-arb-harness/build/report-lean-tail/arb_evaluator_f64
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-a9,blade-b1,blade-b2,blade-b3,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
echo "$(date -u +%H:%M) -gy23 continued in yb-dd8 with persistent simulator sessions (OPT_PERSIST=1); decisions to 2023-01-m1 reused from yb-dd7, 2023-01-m2 searched again" >> $R/walkforward-gy23.log
OPT_PERSIST=1 WF_TAG=-gy23 WF_OBJECTIVE=pg2e WF_OBJECTIVE_MID=pg3d WF_DETACHED_OBJ=1 WF_DETACHED_SIDE=1 WF_DETACHED_SIDE_FROM=2023-01 \
WF_EVENT_FROM=2023-01 WF_FORCE_DAYS=91 WF_FIT_DAYS=91 WF_MID_FIT_DAYS=91 WF_TAIL_DAYS=14 WF_MID_TAIL_DAYS=30 \
WF_INTERVENE=0.05:3:99:8 WF_DELAY_FROM=2023-01-01:1 WF_REATTACH=0.02 \
WF_HOURLY_FROM=2023-01-01:0.03:6:0.015:24 WF_WITHDRAW_FROM=2023-01-01 \
WF_A_RAMP_DAYS=3 WF_INT_START_DAYS=7 WF_INT_START_FROM=2023-01-01:3 \
WF_F4=f4_v19_2 WF_A_HI=100000 WF_TAPE_END=1719792000 WF_DROP_DIMS=step_cap,adj_step_max WF_HARVEST=0.004:0.002:600 \
WF_EVALUATOR=$EV WF_FIRST=cont WF_HOLDER_SOFT=1:1 SCAN_KLINES=$HOME/data/gena-native-ext-1223 \
nice -n 10 .venv/bin/python scans/opt_cma/walkforward/walkforward.py --hosts $H --procs 64 --workers 128 \
  --first 2022-07 --last 2024-01 --gens 80 >> $R/walkforward-gy23.log 2>&1 < /dev/null
