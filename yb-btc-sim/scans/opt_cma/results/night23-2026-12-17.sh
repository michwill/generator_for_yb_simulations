#!/usr/bin/env bash
# User request, 2026-12-17: the v15 hold search from live again with hold_enable fixed at 1 (needs the evaluator with
# patches/*-hold-enable.patch on the cluster).
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
RUN=minhold-en-mix-y2026-v15-f25w-live
echo "$(date -u +%H:%M) $RUN start"
bash $RUN/launch.sh > $RUN/driver.log 2>&1
grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; exit 1; }
bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
echo "$(date -u +%H:%M) night23 done"
