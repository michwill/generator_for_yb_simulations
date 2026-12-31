#!/usr/bin/env bash
# Catch-up decisions re-scored with a TRD-adjusted yield (walkforward/rerank_catchup.py; user, 2026-12-31): -gk23 Jul 1,
# Oct 27 and Mar 22 2023, -gv23 Mar 14 and Jul 1 2023, -gj23 Jul 1 2023 and Feb 16 2024, -gf23 Mar 20 and Apr 6 2023;
# extras on 2000 pick paths with --procs 16 --workers 32 next to the queue, the real tape on the head.
D=$HOME/generator_for_yb_simulations
cd $D/yb-dd4/scans/opt_cma
R=$PWD/results; F=$D/yb-dd/scans/opt_cma/results
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-a9,blade-b1,blade-b2,blade-b3,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
echo "$(date -u +%H:%M) rerank-catchup" > $R/rerank-catchup.log
SCAN_KLINES=$HOME/data/gena-native-ext-1223 SCAN_END=1205 SCAN_ORACLE=binance setsid -f nice -n 10 ../../.venv/bin/python \
  walkforward/rerank_catchup.py --hosts $H --procs 16 --workers 32 --paths 2000 \
  $R/wf-gk23-fit-2023-07:$R/walkforward-gk23/mon-2023-07-i0 \
  $R/wf-gv23-fit-2023-07:$R/walkforward-gv23/mon-2023-07-i0 \
  $R/wf-gk23-fit-2023-07-m2:$R/walkforward-gk23/mon-2023-07-i2 \
  $R/wf-gv23-fit-2023-01-m4:$R/walkforward-gv23/mon-2023-01-i4 \
  $R/wf-gk23-fit-2023-01-m3:$R/walkforward-gk23/mon-2023-01-i3 \
  $R/wf-gj23-fit-2024-01-m1:$R/walkforward-gj23/mon-2024-01-i1 \
  $R/wf-gj23-fit-2023-07:$R/walkforward-gj23/mon-2023-07-i0 \
  $F/wf-gf23-fit-2023-01-m2:$F/walkforward-gf23/mon-2023-01-i2 \
  $F/wf-gf23-fit-2023-01-m3:$F/walkforward-gf23/mon-2023-01-i3 >> $R/rerank-catchup.log 2>&1 < /dev/null
