#!/usr/bin/env bash
# The RPF-driver scan, second round: the end-of-window TRD per path, donation controls, the grid's corner extended.
cd ~/generator_for_yb_simulations/yb-btc-sim
R=scans/opt_cma/results/f4-gm60-8d
while pgrep -u michwill -f "[d]river-chain.sh" > /dev/null; do sleep 20; done
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
D=".venv/bin/python scans/opt_cma/driver.py --run f4-gm60-8d"
echo "$(date -u +%H:%M) start"
$D --ids 4001-5000 --hosts $H --procs 8 --workers 112 > $R/driver-grid.log 2>&1; echo "$(date -u +%H:%M) f4 done"
$D --ids 0 --tag real --hosts blade-a5 --procs 1 --workers 112 > $R/driver-real.log 2>&1 &
SCAN_ORACLE=pyth $D --ids 0 --tag real-pyth --hosts blade-b7 --procs 1 --workers 112 > $R/driver-real-pyth.log 2>&1 &
SCAN_WINDOW=2025-26 $D --ids 0 --tag real2y --hosts blade-a4 --procs 1 --workers 112 > $R/driver-real2y.log 2>&1 &
SCAN_WINDOW=2025-26 SCAN_ORACLE=pyth $D --ids 0 --tag real2y-pyth --hosts blade-b9 --procs 1 --workers 112 > $R/driver-real2y-pyth.log 2>&1 &
wait; echo "$(date -u +%H:%M) real done"
$D --source gena --tag gena --hosts $H --procs 8 --workers 112 > $R/driver-gena.log 2>&1; echo "$(date -u +%H:%M) gena done"
SCAN_WINDOW=2025-26 $D --ids 4001-4500 --tag 2y --hosts $H --procs 8 --workers 112 > $R/driver-2y.log 2>&1; echo "$(date -u +%H:%M) f4 2y done"
