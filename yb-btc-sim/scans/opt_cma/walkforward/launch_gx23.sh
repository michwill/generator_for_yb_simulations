#!/usr/bin/env bash
# Test -gx23 (code copy yb-dd6): -gw23 with catch-ups scored at re-peg weight 0.5 (pg3d-l05) and re-checked (WF_RECHECK=5:30;
# user, 2026-12-31: "yes do that next test also" - results/rerank-catchup-23.txt: at 0.5, 8 of 9 catch-ups chose less
# donation and kept more fundamental value; the re-check reconsiders a catch-up 5 days in, then every 30 days while
# detached). -gw23: 3-month windows with a month-3 attachment check (user, 2026-12-31: "at least one moment
# attached 3 months after the decision", re-scans at least every 3 months; F4 v18.9 forecasts month 3 a little calm -
# results/f4-timing-v18.9.txt - so the free level 10% rather than 1/6). Every decision searched on the next 91 days
# (WF_FIT_DAYS = WF_MID_FIT_DAYS = 91) with the objectives' tail check over days 61-91 (WF_TAIL_DAYS=30, the build-tail
# evaluator, harness-yb-tail-days.patch): attached decisions pg5b (2 points per 1% of paths above 10% never within 5% of
# the price in month 3), catch-ups pg3d (back within 3% in month 3); event-driven from 2023 (re-decisions on the
# triggers - 5%+ off 3 days in a row, back within 2% 3 days in a row - and forced after 91 days without a switch), a
# 1-day switch, the A floor in catch-ups, A <= 100k. 2023 - H1 2024 from -gs189's end-2022 state; the Jan 1 2023
# decision searched afresh. Starts when -gy23 ends (user, 2027-01-02: -gy23 ahead of it; -gy23 continues in yb-dd8).
# Searches on persistent per-path simulator sessions (OPT_PERSIST=1, persist.py; identical results, ~4x faster).
D=$HOME/generator_for_yb_simulations
until grep -qE "walk-forward done|Traceback|failed|FAILED|missing" $D/yb-dd8/scans/opt_cma/results/walkforward-gy23.log 2>/dev/null; do sleep 120; done
while pgrep -u michwill -f "scans/opt_cma/walkforward/walkforward.py" | while read p; do tr "\0" "\n" < /proc/$p/environ 2>/dev/null | grep -qx "WF_TAG=-gy23" && echo y; done | grep -q y; do sleep 60; done
set -e
S=$D/yb-btc-sim/scans/opt_cma/results; T=$D/yb-dd6/scans/opt_cma/results
mkdir -p $T/walkforward-gx23
for d in $S/wf-gs189-fit-2022-07 $S/wf-gs189-fit-2022-07-m*; do n=$(basename $d); [ -e $T/${n/gs189/gx23} ] || cp -a $d $T/${n/gs189/gx23}; done
for d in $S/walkforward-gs189/*2022-07*; do [ -e $T/walkforward-gx23/$(basename $d) ] || cp -a $d $T/walkforward-gx23/; done
cd $D/yb-dd6
R=scans/opt_cma/results
EV=$D/yb-btc-sim/build-tail/curve-fx-arb-harness/build/report-lean-tail/arb_evaluator_f64
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-a9,blade-b1,blade-b2,blade-b3,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
echo "$(date -u +%H:%M) test -gx23: 3-month windows (WF_FIT_DAYS = WF_MID_FIT_DAYS = 91) with the check over days 61-91 (WF_TAIL_DAYS=30, build-tail); pg5b attached (free level 10%), pg3d-l05 catch-ups (re-peg weight 0.5) re-checked 5 days in, then every 30 days while detached (WF_RECHECK=5:30); event-driven from 2023-01 (forced after 91 days without a switch), 1-day switch, A floor in catch-ups, A <= 100k; -gs189 to 2022 cached, the Jan 1 2023 decision searched afresh; re-attach 2%, detach 5% x 3 days; real tape to 2024-07-01" > $R/walkforward-gx23.log
OPT_PERSIST=1 WF_TAG=-gx23 WF_OBJECTIVE=pg5b WF_OBJECTIVE_MID=pg3d-l05 WF_RECHECK=5:30 WF_DETACHED_OBJ=1 WF_DETACHED_SIDE=1 WF_DETACHED_SIDE_FROM=2023-01 \
WF_EVENT_FROM=2023-01 WF_FORCE_DAYS=91 WF_FIT_DAYS=91 WF_MID_FIT_DAYS=91 WF_TAIL_DAYS=30 \
WF_CATCHUP_A_FLOOR=1 WF_INTERVENE=0.05:3:99:8 WF_DELAY_FROM=2023-01-01:1 WF_REATTACH=0.02 \
WF_F4=f4_v18_9 WF_A_HI=100000 WF_TAPE_END=1719792000 WF_DROP_DIMS=step_cap,adj_step_max WF_HARVEST=0.004:0.002:600 \
WF_EVALUATOR=$EV WF_FIRST=cont WF_HOLDER_SOFT=1:1 SCAN_KLINES=$HOME/data/gena-native-ext-1223 \
nice -n 10 .venv/bin/python scans/opt_cma/walkforward/walkforward.py --hosts $H --procs 64 --workers 128 \
  --first 2022-07 --last 2024-01 --gens 80 >> $R/walkforward-gx23.log 2>&1 < /dev/null
