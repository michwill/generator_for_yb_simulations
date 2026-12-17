#!/usr/bin/env bash
# User request, 2026-12-17: the v15 hold search (hold_enable 1, mixed metric, from live) at score floors 3, 3.5, 4, 5%.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in minhold-en-mix-y2026-v15-f30w-live minhold-en-mix-y2026-v15-f35w-live minhold-en-mix-y2026-v15-f40w-live minhold-en-mix-y2026-v15-f50w-live; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; continue; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night24 done"
