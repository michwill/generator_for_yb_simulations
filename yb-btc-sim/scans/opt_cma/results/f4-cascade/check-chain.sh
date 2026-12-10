#!/usr/bin/env bash
# F4 with deleveraging cascades (SCAN_F4=cascade, 2026-12-10) for the optimiser: driver.py --set compare (f4-drv-soft's
# point 0.27/0.87, f4-drv's best 0.37/0.70, the ridge 0.33/0.95, static 0.42 and live, each at its own fee) on held-out
# seeds with and without cascades (chop, the same seeds as before: also a reproduction check), and over 2025-26; then
# f4-drv-volfee's set with cascades. Results in results/f4-drv-soft/ and results/f4-drv-volfee/ (-cascade tags).
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
R=scans/opt_cma/results
C="nice -n 10 .venv/bin/python scans/opt_cma/driver.py --run f4-drv-soft --set compare --hosts $H --procs 8 --workers 112"
echo "$(date -u +%H:%M) start"
SCAN_F4=cascade $C --ids 4001-5000 --tag cascade > $R/f4-drv-soft/driver-compare-cascade.log 2>&1; echo "$(date -u +%H:%M) cascade done"
SCAN_F4=chop $C --ids 4001-5000 --tag chop > $R/f4-drv-soft/driver-compare-chop.log 2>&1; echo "$(date -u +%H:%M) chop done"
SCAN_F4=cascade SCAN_WINDOW=2025-26 $C --ids 4001-4500 --tag cascade-2y > $R/f4-drv-soft/driver-compare-cascade-2y.log 2>&1; echo "$(date -u +%H:%M) cascade 2y done"
SCAN_F4=cascade nice -n 10 .venv/bin/python scans/opt_cma/driver.py --run f4-drv-volfee --set volfee --hosts $H --procs 8 \
  --workers 112 --ids 4001-5000 --tag cascade > $R/f4-drv-volfee/driver-volfee-cascade.log 2>&1; echo "$(date -u +%H:%M) volfee cascade done"
echo "$(date -u +%H:%M) all done"
