#!/usr/bin/env bash
# f4-drv-volfee's best (driver.py --set volfee): the point (vol e +0.17), the same with e 0 (off), 0.01 (the sizing-floor
# control), 0.5 and 1, f4-drv's best and live, each at its own fee, on held-out F4 seeds, the real tapes (Binance and
# Pyth, 2026 and 2025-26), Generator A and F4 over 2025-26; then the real-crash stress set (a check, not a target).
cd ~/generator_for_yb_simulations/yb-btc-sim
R=scans/opt_cma/results/f4-drv-volfee
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
D="nice -n 10 .venv/bin/python scans/opt_cma/driver.py --run f4-drv-volfee --set volfee"
echo "$(date -u +%H:%M) start"
$D --ids 4001-5000 --hosts $H --procs 8 --workers 112 > $R/driver-volfee.log 2>&1; echo "$(date -u +%H:%M) f4 done"
$D --ids 0 --tag real --hosts blade-a5 --procs 1 --workers 112 > $R/driver-volfee-real.log 2>&1 &
SCAN_ORACLE=pyth $D --ids 0 --tag real-pyth --hosts blade-b7 --procs 1 --workers 112 > $R/driver-volfee-real-pyth.log 2>&1 &
SCAN_WINDOW=2025-26 $D --ids 0 --tag real2y --hosts blade-a4 --procs 1 --workers 112 > $R/driver-volfee-real2y.log 2>&1 &
SCAN_WINDOW=2025-26 SCAN_ORACLE=pyth $D --ids 0 --tag real2y-pyth --hosts blade-b9 --procs 1 --workers 112 > $R/driver-volfee-real2y-pyth.log 2>&1 &
wait; echo "$(date -u +%H:%M) real done"
$D --source gena --tag gena --hosts $H --procs 8 --workers 112 > $R/driver-volfee-gena.log 2>&1; echo "$(date -u +%H:%M) gena done"
SCAN_WINDOW=2025-26 $D --ids 4001-4500 --tag 2y --hosts $H --procs 8 --workers 112 > $R/driver-volfee-2y.log 2>&1; echo "$(date -u +%H:%M) f4 2y done"
nice -n 10 .venv/bin/python scans/opt_cma/stress.py --run f4-drv-volfee --set volfee --hosts $H > $R/stress.log 2>&1; echo "$(date -u +%H:%M) stress done"
echo "$(date -u +%H:%M) all done"
