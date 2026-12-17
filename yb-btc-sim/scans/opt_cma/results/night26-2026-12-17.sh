#!/usr/bin/env bash
# User request, 2026-12-17: the pooled re-pick test (pooled_repick.py) after night25: the finalists of the 2% and both
# 2.5% v15 runs with their neighbours on 4000 new validation paths, the picks reported on an untouched test set.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
until grep -q "night25 done" night25.log 2>/dev/null; do sleep 60; done
echo "$(date -u +%H:%M) night25 done, starting"
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
export SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v15
P="nice -n 10 .venv/bin/python scans/opt_cma/results/pooled_repick.py"
R=scans/opt_cma/results/pooled-repick
mkdir -p $R
$P all --hosts $H > $R/all.log 2>&1 || { echo "$(date -u +%H:%M) validation/test failed"; exit 1; }
echo "$(date -u +%H:%M) validation and test done: $(grep '^R1' $R/all.log)"
SCAN_ORACLE=pyth $P test-pyth --hosts $H > $R/pyth.log 2>&1 || echo "$(date -u +%H:%M) pyth failed"
$P summary > $R/summary.log 2>&1 || echo "$(date -u +%H:%M) summary failed"
echo "$(date -u +%H:%M) night26 done"
