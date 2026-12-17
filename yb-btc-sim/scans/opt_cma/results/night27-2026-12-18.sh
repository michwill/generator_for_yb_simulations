#!/usr/bin/env bash
# User idea, 2026-12-18: the v15 hold search with a smooth score floor (near 2.5%), its checks, then the untouched test
# set for its pick against g48c4, g43c15, g48c11 and g46c3 (test_set.py).
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
RUN=minhold-soft-mix-y2026-v15-f25s-live
echo "$(date -u +%H:%M) $RUN start"
bash $RUN/launch.sh > $RUN/driver.log 2>&1
grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; exit 1; }
bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
export SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v15
T="nice -n 10 .venv/bin/python scans/opt_cma/results/test_set.py --name soft25 minhold-soft-mix-y2026-v15-f25s-live minhold-mix-y2026-v15-f25w-live minhold-mix-y2026-v15-f25w-g40c11 minhold-mix-y2026-v15-f25w-g40c11:g48c11 minhold-mix-y2026-v15-f25w-live:g46c3"
mkdir -p scans/opt_cma/results/test-set/soft25
$T --hosts $H > scans/opt_cma/results/test-set/soft25/run.log 2>&1 || echo "$(date -u +%H:%M) test set failed"
SCAN_ORACLE=pyth $T --pyth --hosts $H >> scans/opt_cma/results/test-set/soft25/run.log 2>&1 || echo "$(date -u +%H:%M) pyth failed"
$T --summary > scans/opt_cma/results/test-set/soft25/summary.log 2>&1 || echo "$(date -u +%H:%M) summary failed"
echo "$(date -u +%H:%M) night27 done"
