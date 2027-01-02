#!/usr/bin/env bash
# The stuck-14d check's cost in calm / high-yield stretches (user, 2027-01-02: "whether it will make it bad for some other
# things, like choosing low-yielding parameters in some points which deserve a higher yield"): eight attached decisions
# away from the breakouts, as launch_attach_rerank.sh (results/rerank-attach-calm).
D=$HOME/generator_for_yb_simulations
cd $D/yb-dd4/scans/opt_cma
R4=$D/yb-dd4/scans/opt_cma/results; R2=$D/yb-dd2/scans/opt_cma/results; R1=$D/yb-dd/scans/opt_cma/results
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-a9,blade-b1,blade-b2,blade-b3,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
echo "$(date -u +%H:%M) attach-rerank-calm" > $R4/attach-rerank-calm.log
ATTACH_OUT=results/rerank-attach-calm SCAN_KLINES=$HOME/data/gena-native-ext-1223 SCAN_END=1205 SCAN_ORACLE=binance setsid -f nice -n 10 \
  ../../.venv/bin/python walkforward/attach_rerank.py --hosts $H --procs 16 --workers 32 --paths 1000 \
  $R4/wf-gv23-fit-2023-01-m1:$R4/walkforward-gv23/mon-2023-01-i1 \
  $R4/wf-gk23-fit-2023-01-m4:$R4/walkforward-gk23/mon-2023-01-i4 \
  $R2/wf-ge23-fit-2023-01-m4:$R2/walkforward-ge23/mon-2023-01-i4 \
  $R1/wf-gf23-fit-2023-07:$R1/walkforward-gf23/mon-2023-07-i0 \
  $R4/wf-gu23-fit-2024-01-m2:$R4/walkforward-gu23/mon-2024-01-i2 \
  $R4/wf-gv23-fit-2024-01-m2:$R4/walkforward-gv23/mon-2024-01-i2 \
  $R4/wf-gu23-fit-2024-01-m4:$R4/walkforward-gu23/mon-2024-01-i4 \
  $R4/wf-gj23-fit-2024-01-m2:$R4/walkforward-gj23/mon-2024-01-i2 >> $R4/attach-rerank-calm.log 2>&1 < /dev/null
