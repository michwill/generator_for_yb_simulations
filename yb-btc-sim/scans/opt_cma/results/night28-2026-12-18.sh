#!/usr/bin/env bash
# User request, 2026-12-18: the smooth-floor search at targets 1.5-5% (with 2.5% from night27), then the 14 picks
# (smooth and hard floors) on the untouched test set and the picks' stability (floor_stability.py).
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in minhold-soft-mix-y2026-v15-f15s-live minhold-soft-mix-y2026-v15-f20s-live minhold-soft-mix-y2026-v15-f30s-live minhold-soft-mix-y2026-v15-f35s-live minhold-soft-mix-y2026-v15-f40s-live minhold-soft-mix-y2026-v15-f50s-live; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; continue; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
export SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v15
R=scans/opt_cma/results
# the 2.5% run's pick stage again, deterministic, for its per-path data (it ran before finalists.py saved it)
cp $R/minhold-soft-mix-y2026-v15-f25s-live/finalists.txt $R/minhold-soft-mix-y2026-v15-f25s-live/finalists-night27.txt; cp $R/minhold-soft-mix-y2026-v15-f25s-live/chosen.json $R/minhold-soft-mix-y2026-v15-f25s-live/chosen-night27.json
nice -n 10 .venv/bin/python scans/opt_cma/finalists.py --run minhold-soft-mix-y2026-v15-f25s-live --ids 6001-10000 --hosts $H --procs 48 --workers 128   > $R/minhold-soft-mix-y2026-v15-f25s-live/finalists-again.log 2>&1 || echo "$(date -u +%H:%M) 2.5% pick stage again failed"
cmp -s $R/minhold-soft-mix-y2026-v15-f25s-live/chosen.json $R/minhold-soft-mix-y2026-v15-f25s-live/chosen-night27.json && echo "$(date -u +%H:%M) 2.5% pick reproduced"   || echo "$(date -u +%H:%M) 2.5% pick differs on the rerun"
T="nice -n 10 .venv/bin/python scans/opt_cma/results/test_set.py --name floors minhold-soft-mix-y2026-v15-f15s-live minhold-soft-mix-y2026-v15-f20s-live minhold-soft-mix-y2026-v15-f25s-live minhold-soft-mix-y2026-v15-f30s-live minhold-soft-mix-y2026-v15-f35s-live minhold-soft-mix-y2026-v15-f40s-live minhold-soft-mix-y2026-v15-f50s-live minhold-en-mix-y2026-v15-f15w-live minhold-en-mix-y2026-v15-f20w-live minhold-mix-y2026-v15-f25w-live minhold-en-mix-y2026-v15-f30w-live minhold-en-mix-y2026-v15-f35w-live minhold-en-mix-y2026-v15-f40w-live minhold-en-mix-y2026-v15-f50w-live"
mkdir -p $R/test-set/floors
$T --hosts $H > $R/test-set/floors/run.log 2>&1 || echo "$(date -u +%H:%M) test set failed"
SCAN_ORACLE=pyth $T --pyth --hosts $H >> $R/test-set/floors/run.log 2>&1 || echo "$(date -u +%H:%M) pyth failed"
$T --summary > $R/test-set/floors/summary.log 2>&1 || echo "$(date -u +%H:%M) summary failed"
nice -n 10 .venv/bin/python scans/opt_cma/results/floor_stability.py > $R/floor-stability.log 2>&1 || echo "$(date -u +%H:%M) stability failed"
echo "$(date -u +%H:%M) night28 done"
