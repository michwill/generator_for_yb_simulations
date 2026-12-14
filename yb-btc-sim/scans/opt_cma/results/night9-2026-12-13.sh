#!/usr/bin/env bash
# User request, 2026-12-13: the F4 v14-alone searches at both floors minimising sqrt(trd_50 x trd_90) (the geometric mean
# of the best-50% and best-90% means of the weekly TRD; --mask-stat geobody): mingeo-y2026-v14-f4only-f20w (floor 2%) and
# -f25w (2.5%), each followed by its validate-chain.sh. A separate filter: smaller discounts in calm years and fewer hard
# ones.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in mingeo-y2026-v14-f4only-f20w mingeo-y2026-v14-f4only-f25w; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; exit 1; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night9 done"
