#!/usr/bin/env bash
# The real-Pyth results again, on the refetched feed (data/extended/btcusd-feed-20250324-20261205.npz: real Pyth Pro to
# 2026-12-05). Before, the feed file ended at 2026-11-29 and synth/windows.py held its last price, so the oracle froze
# at $59,949 through the fall of 2026-12-03..05; 2026-11-09..29 were a Binance-based stand-in. Same commands as the
# first runs (f4-drv/drv-chain.sh, ridge-chain.sh; f4-gm60-8d/driver-chain.sh and its heatmaps).
cd ~/generator_for_yb_simulations/yb-btc-sim
O=scans/opt_cma
R=$O/results
P="--ids 0 --procs 1 --workers 112"
echo "$(date -u +%H:%M) start"
for s in check ridge; do
  SCAN_ORACLE=pyth .venv/bin/python $O/driver.py --run f4-drv --set $s $P --tag real-pyth --hosts blade-b7 \
    > $R/f4-drv/driver-$s-real-pyth.log 2>&1
  SCAN_WINDOW=2025-26 SCAN_ORACLE=pyth .venv/bin/python $O/driver.py --run f4-drv --set $s $P --tag real2y-pyth \
    --hosts blade-b9 > $R/f4-drv/driver-$s-real2y-pyth.log 2>&1
  echo "$(date -u +%H:%M) f4-drv $s done"
done &
(SCAN_ORACLE=pyth .venv/bin/python $O/driver.py --run f4-gm60-8d $P --tag real-pyth --hosts blade-a5 \
   > $R/f4-gm60-8d/driver-real-pyth.log 2>&1
 SCAN_WINDOW=2025-26 SCAN_ORACLE=pyth .venv/bin/python $O/driver.py --run f4-gm60-8d $P --tag real2y-pyth \
   --hosts blade-a4 > $R/f4-gm60-8d/driver-real2y-pyth.log 2>&1
 echo "$(date -u +%H:%M) f4-gm60-8d driver done") &
(SCAN_ORACLE=pyth .venv/bin/python $O/heatmap.py --run f4-gm60-8d --at best $P --tag real-pyth --hosts blade-b5 \
   > $R/f4-gm60-8d/heatmap-real-pyth.log 2>&1
 SCAN_WINDOW=2025-26 SCAN_ORACLE=pyth .venv/bin/python $O/heatmap.py --run f4-gm60-8d --at best --n 32 $P \
   --tag real2y-pyth --hosts blade-b6 > $R/f4-gm60-8d/heatmap-real2y-pyth.log 2>&1
 echo "$(date -u +%H:%M) f4-gm60-8d heatmaps done") &
wait
echo "$(date -u +%H:%M) all done"
