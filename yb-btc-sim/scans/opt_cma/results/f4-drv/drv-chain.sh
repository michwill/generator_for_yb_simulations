#!/usr/bin/env bash
# After the f4-drv CMA-ES run: its best point checked (driver.py --set check) on held-out F4 seeds, the real tapes,
# Generator A and F4 over 2025-26; then 32 x 32 heatmaps through it (fee solved per cell): calm x storm RPF, storm RPF x
# the hot multiplier k, the detachment override (gap x RPF while detached), calm RPF x k.
cd ~/generator_for_yb_simulations/yb-btc-sim
R=scans/opt_cma/results/f4-drv
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
D=".venv/bin/python scans/opt_cma/driver.py --run f4-drv --set check"
M=".venv/bin/python scans/opt_cma/heatmap.py --run f4-drv --n 32 --ids 4001-5000 --hosts $H --procs 8 --workers 112"
echo "$(date -u +%H:%M) start"
$D --ids 1-12 --tag sanity --hosts blade-a3 --procs 12 --workers 120 > $R/driver-check-sanity.log 2>&1; echo "$(date -u +%H:%M) sanity done"
$D --ids 4001-5000 --hosts $H --procs 8 --workers 112 > $R/driver-check.log 2>&1; echo "$(date -u +%H:%M) f4 done"
$D --ids 0 --tag real --hosts blade-a5 --procs 1 --workers 112 > $R/driver-check-real.log 2>&1 &
SCAN_ORACLE=pyth $D --ids 0 --tag real-pyth --hosts blade-b7 --procs 1 --workers 112 > $R/driver-check-real-pyth.log 2>&1 &
SCAN_WINDOW=2025-26 $D --ids 0 --tag real2y --hosts blade-a4 --procs 1 --workers 112 > $R/driver-check-real2y.log 2>&1 &
SCAN_WINDOW=2025-26 SCAN_ORACLE=pyth $D --ids 0 --tag real2y-pyth --hosts blade-b9 --procs 1 --workers 112 > $R/driver-check-real2y-pyth.log 2>&1 &
wait; echo "$(date -u +%H:%M) real done"
$D --source gena --tag gena --hosts $H --procs 8 --workers 112 > $R/driver-check-gena.log 2>&1; echo "$(date -u +%H:%M) gena done"
SCAN_WINDOW=2025-26 $D --ids 4001-4500 --tag 2y --hosts $H --procs 8 --workers 112 > $R/driver-check-2y.log 2>&1; echo "$(date -u +%H:%M) f4 2y done"
$M --pair rpf,hot_rpf --range 0.2:0.6,0.2:0.97 > $R/heatmap-rpf-hot_rpf.log 2>&1; echo "$(date -u +%H:%M) calm x storm done"
$M --pair hot_rpf,hot_k --range 0.2:0.97,1.2:6:log > $R/heatmap-hot_rpf-hot_k.log 2>&1; echo "$(date -u +%H:%M) storm x k done"
$M --pair detach_gap,detach_rpf --range 0.01:0.3:log,0:0.97 > $R/heatmap-detach_gap-detach_rpf.log 2>&1; echo "$(date -u +%H:%M) detach done"
$M --pair rpf,hot_k --range 0.2:0.6,1.2:6:log > $R/heatmap-rpf-hot_k.log 2>&1; echo "$(date -u +%H:%M) calm x k done"
echo "$(date -u +%H:%M) all done"
