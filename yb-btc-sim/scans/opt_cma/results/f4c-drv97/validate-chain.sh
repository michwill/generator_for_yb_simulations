#!/usr/bin/env bash
# f4c-drv97's best (driver.py --set compare) against f4c-drv's, f4-drv's and f4-gm60-8d's best points, the ridge
# favourite and live, each at its own fee: held-out F4 seeds with cascades, the real tapes (Binance and Pyth, 2026 and
# 2025-26), Generator A, F4 over 2025-26 and a fresh evaluation on the training seeds (the cap's true level); then the
# real-crash stress set (a check, not a target).
cd ~/generator_for_yb_simulations/yb-btc-sim
R=scans/opt_cma/results/f4c-drv97
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
D="nice -n 10 .venv/bin/python scans/opt_cma/driver.py --run f4c-drv97 --set compare"
echo "$(date -u +%H:%M) start"
$D --ids 4001-5000 --hosts $H --procs 8 --workers 112 > $R/driver-compare.log 2>&1; echo "$(date -u +%H:%M) f4 done"
$D --ids 0 --tag real --hosts blade-a5 --procs 1 --workers 112 > $R/driver-compare-real.log 2>&1 &
SCAN_ORACLE=pyth $D --ids 0 --tag real-pyth --hosts blade-b7 --procs 1 --workers 112 > $R/driver-compare-real-pyth.log 2>&1 &
SCAN_WINDOW=2025-26 $D --ids 0 --tag real2y --hosts blade-a4 --procs 1 --workers 112 > $R/driver-compare-real2y.log 2>&1 &
SCAN_WINDOW=2025-26 SCAN_ORACLE=pyth $D --ids 0 --tag real2y-pyth --hosts blade-b9 --procs 1 --workers 112 > $R/driver-compare-real2y-pyth.log 2>&1 &
wait; echo "$(date -u +%H:%M) real done"
$D --source gena --tag gena --hosts $H --procs 8 --workers 112 > $R/driver-compare-gena.log 2>&1; echo "$(date -u +%H:%M) gena done"
SCAN_WINDOW=2025-26 $D --ids 4001-4500 --tag 2y --hosts $H --procs 8 --workers 112 > $R/driver-compare-2y.log 2>&1; echo "$(date -u +%H:%M) f4 2y done"
$D --ids 1-3000 --tag train --hosts $H --procs 8 --workers 112 > $R/driver-compare-train.log 2>&1; echo "$(date -u +%H:%M) train done"
nice -n 10 .venv/bin/python scans/opt_cma/stress.py --run f4c-drv97 --set compare --hosts $H > $R/stress.log 2>&1; echo "$(date -u +%H:%M) stress done"
echo "$(date -u +%H:%M) all done"
