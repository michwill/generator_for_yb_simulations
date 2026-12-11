#!/usr/bin/env bash
# mintail-y2026-fg75-f15's pick at other fallback fees (0.5% .. 10%; live 2%), every one at the pick's own base fee
# (32.7 bp, added to the sweep: read exactly): held-out F4 2026 (4001-5000), Generator A 2026 (2001-2500), the real
# 2026 tape with both feeds (driver.py --set fallback)
cd ~/generator_for_yb_simulations/yb-btc-sim
R=scans/opt_cma/results/mintail-y2026-fg75-f15
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
export SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=cascade
echo "$(date -u +%H:%M) start"
D="nice -n 10 .venv/bin/python scans/opt_cma/driver.py --run mintail-y2026-fg75-f15 --set fallback --at $(cat $R/chosen.json | tr -d ' ')"
$D --ids 0 --tag real --hosts blade-a5 --procs 1 --workers 112 > $R/driver-fallback-real.log 2>&1 &
SCAN_ORACLE=pyth $D --ids 0 --tag real-pyth --hosts blade-b7 --procs 1 --workers 112 > $R/driver-fallback-real-pyth.log 2>&1 &
$D --ids 4001-5000 --hosts $H --procs 8 --workers 112 > $R/driver-fallback.log 2>&1; echo "$(date -u +%H:%M) f4 done"
$D --source genay --ids 2001-2500 --tag gena --hosts $H --procs 8 --workers 112 > $R/driver-fallback-gena.log 2>&1
wait; echo "$(date -u +%H:%M) all done"
