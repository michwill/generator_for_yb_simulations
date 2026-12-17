#!/usr/bin/env bash
# User request, 2026-12-17: the one hold-and-release search with the linear ramps free (hold_shape 5), minimising
# sqrt(the mean of the worst 35% x the mean of the best 90%) at the 2.5% floor from g49c15. Needs the evaluator built with *-hold-ramp2.patch.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in minhold-ramp-mix-y2026-v14-f25w-g49c15; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; continue; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night21 done"
