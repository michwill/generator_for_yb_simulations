#!/usr/bin/env bash
# User request, 2026-12-16: the hold-and-release searches at the 1.5% and 3% floors (for consistency with night17's 2%
# and 2.5%), minimising sqrt(the mean of the worst 35% x the mean of the best 90%). Needs the evaluator built with harness-yb-hold.patch.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in minhold-mix-y2026-v14-f15w-live minhold-mix-y2026-v14-f15w-h20pick minhold-mix-y2026-v14-f30w-live minhold-mix-y2026-v14-f30w-g40c11; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; continue; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night18 done"
