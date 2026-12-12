#!/usr/bin/env bash
# mintail-y2026-fg75-f20's pick without its storm RPF: the driver off at static RPFs 0.30 .. 0.465 (calm 0.326; time
# average 0.356; profit-weighted 0.39; storm 0.465), every other setting the pick's, at its own base fee (35.8 bp, read
# exactly): held-out F4 2026 (4001-5000), Generator A 2026 (2001-2500), the real 2026 tape with both feeds
cd ~/generator_for_yb_simulations/yb-btc-sim
R=scans/opt_cma/results/mintail-y2026-fg75-f20
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
export SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=cascade
echo "$(date -u +%H:%M) start"
D="nice -n 10 .venv/bin/python scans/opt_cma/driver.py --run mintail-y2026-fg75-f20 --set static --values 0.30,0.326,0.356,0.39,0.42,0.465 --at $(cat $R/chosen.json | tr -d ' ')"
$D --ids 0 --tag real --hosts blade-a5 --procs 1 --workers 112 > $R/driver-static-real.log 2>&1 &
SCAN_ORACLE=pyth $D --ids 0 --tag real-pyth --hosts blade-b7 --procs 1 --workers 112 > $R/driver-static-real-pyth.log 2>&1 &
$D --ids 4001-5000 --hosts $H --procs 8 --workers 112 > $R/driver-static.log 2>&1; echo "$(date -u +%H:%M) f4 done"
$D --source genay --ids 2001-2500 --tag gena --hosts $H --procs 8 --workers 112 > $R/driver-static-gena.log 2>&1
wait; echo "$(date -u +%H:%M) all done"
