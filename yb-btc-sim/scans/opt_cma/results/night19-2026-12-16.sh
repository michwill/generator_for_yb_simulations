#!/usr/bin/env bash
# User request, 2026-12-16: the hold-and-release searches at the 2.5% floor minimising the mean of the worst 25% and,
# for comparison, of the worst 10%, each from live and from g40c11. Starts when night18 has ended.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
until grep -q "night18 done" night18-2026-12-16.log; do sleep 60; done
for RUN in minhold-w25-y2026-v14-f25w-live minhold-w25-y2026-v14-f25w-g40c11 minhold-w10-y2026-v14-f25w-live minhold-w10-y2026-v14-f25w-g40c11; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; continue; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night19 done"
