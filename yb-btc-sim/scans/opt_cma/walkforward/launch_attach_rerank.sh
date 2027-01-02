#!/usr/bin/env bash
# Attached decisions before the Q4 2023 and Feb-Mar 2024 breakouts re-scored on 3-month windows: today's check (once in
# days 61-91, 10% free) vs "stuck through the last 14 days" at 5% / 2.5% / 0% free (walkforward/attach_rerank.py; user,
# 2027-01-02). 1000 pick paths, two evaluations each (tail 30 / tail 14), --procs 16 --workers 32 next to the queue.
D=$HOME/generator_for_yb_simulations
cd $D/yb-dd4/scans/opt_cma
R4=$D/yb-dd4/scans/opt_cma/results; R5=$D/yb-dd5/scans/opt_cma/results; R2=$D/yb-dd2/scans/opt_cma/results; R1=$D/yb-dd/scans/opt_cma/results
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-a9,blade-b1,blade-b2,blade-b3,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
echo "$(date -u +%H:%M) attach-rerank" > $R4/attach-rerank2.log
SCAN_KLINES=$HOME/data/gena-native-ext-1223 SCAN_END=1205 SCAN_ORACLE=binance setsid -f nice -n 10 ../../.venv/bin/python \
  walkforward/attach_rerank.py --hosts $H --procs 16 --workers 32 --paths 1000 \
  $R4/wf-gk23-fit-2023-07-m1:$R4/walkforward-gk23/mon-2023-07-i1 \
  $R5/wf-gw23-fit-2023-01-m7:$R5/walkforward-gw23/mon-2023-01-i7 \
  $R4/wf-gj23-fit-2023-07-m3:$R4/walkforward-gj23/mon-2023-07-i3 \
  $R2/wf-ge23-fit-2023-01-m5:$R2/walkforward-ge23/mon-2023-01-i5 \
  $R1/wf-gf23-fit-2024-01:$R1/walkforward-gf23/mon-2024-01-i0 \
  $R4/wf-gj23-fit-2024-01:$R4/walkforward-gj23/mon-2024-01-i0 >> $R4/attach-rerank2.log 2>&1 < /dev/null
