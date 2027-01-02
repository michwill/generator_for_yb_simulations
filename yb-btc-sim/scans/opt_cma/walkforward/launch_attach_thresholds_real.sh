#!/usr/bin/env bash
# attach_thresholds.py --real: the 2% check's new winners at 5-10% free (and 15% at -gj23 Sep 2023) on the real tape,
# plus the lowest real |gap| over days 78-91 for every candidate already run (results/attach-thresholds-real.txt)
D=$HOME/generator_for_yb_simulations
cd $D/yb-dd4/scans/opt_cma
R4=$D/yb-dd4/scans/opt_cma/results; R5=$D/yb-dd5/scans/opt_cma/results; R2=$D/yb-dd2/scans/opt_cma/results; R1=$D/yb-dd/scans/opt_cma/results
A2=results/rerank-attach2; AC=results/rerank-attach-calm
SCAN_KLINES=$HOME/data/gena-native-ext-1223 SCAN_END=1205 SCAN_ORACLE=binance setsid -f nice -n 10 \
  ../../.venv/bin/python walkforward/attach_thresholds.py --real \
  $A2:$R4/wf-gk23-fit-2023-07-m1:$R4/walkforward-gk23/mon-2023-07-i1:g64c7 \
  $A2:$R5/wf-gw23-fit-2023-01-m7:$R5/walkforward-gw23/mon-2023-01-i7:- \
  $A2:$R4/wf-gj23-fit-2023-07-m3:$R4/walkforward-gj23/mon-2023-07-i3:g69c10 \
  $A2:$R2/wf-ge23-fit-2023-01-m5:$R2/walkforward-ge23/mon-2023-01-i5:g55c14 \
  $A2:$R1/wf-gf23-fit-2024-01:$R1/walkforward-gf23/mon-2024-01-i0:- \
  $A2:$R4/wf-gj23-fit-2024-01:$R4/walkforward-gj23/mon-2024-01-i0:- \
  $AC:$R4/wf-gv23-fit-2023-01-m1:$R4/walkforward-gv23/mon-2023-01-i1:g52c2 \
  $AC:$R4/wf-gk23-fit-2023-01-m4:$R4/walkforward-gk23/mon-2023-01-i4:g53c4 \
  $AC:$R2/wf-ge23-fit-2023-01-m4:$R2/walkforward-ge23/mon-2023-01-i4:- \
  $AC:$R1/wf-gf23-fit-2023-07:$R1/walkforward-gf23/mon-2023-07-i0:- \
  $AC:$R4/wf-gu23-fit-2024-01-m2:$R4/walkforward-gu23/mon-2024-01-i2:- \
  $AC:$R4/wf-gv23-fit-2024-01-m2:$R4/walkforward-gv23/mon-2024-01-i2:- \
  $AC:$R4/wf-gu23-fit-2024-01-m4:$R4/walkforward-gu23/mon-2024-01-i4:- \
  $AC:$R4/wf-gj23-fit-2024-01-m2:$R4/walkforward-gj23/mon-2024-01-i2:- > results/attach-thresholds-real.txt 2>&1 < /dev/null
