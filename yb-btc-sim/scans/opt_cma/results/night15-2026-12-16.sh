#!/usr/bin/env bash
# User request, 2026-12-16: the storm donation rate free (hot_donation), the worst-35% mean at the 2% and 2.5% floors,
# each from live and from the worst-35% scan's best realistic pick. Needs the evaluator built with
# harness-yb-hot-donation.patch.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in mindon-w35-y2026-v14-f20w-live mindon-w35-y2026-v14-f20w-g49c1 mindon-w35-y2026-v14-f25w-live mindon-w35-y2026-v14-f25w-g44c5; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; continue; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night15 done"
