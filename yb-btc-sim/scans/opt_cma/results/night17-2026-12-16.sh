#!/usr/bin/env bash
# User request, 2026-12-16: hold-and-release free (hold_gap, hold_up), minimising sqrt(the mean of the worst 35% x the mean of the best 90%) at the 2%
# and 2.5% floors, each from live and from round 2's best pick there. Needs the evaluator built with harness-yb-hold.patch.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in minhold-mix-y2026-v14-f20w-live minhold-mix-y2026-v14-f20w-g44c9 minhold-mix-y2026-v14-f25w-live minhold-mix-y2026-v14-f25w-g47c2; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; continue; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night17 done"
