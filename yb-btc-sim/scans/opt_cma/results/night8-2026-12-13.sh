#!/usr/bin/env bash
# User request, 2026-12-13: the F4 v14-alone searches at the best 90% instead of 85% (a fast, deep crash like March 2020 or
# December 2026 comes about one year in six, so the objective should see it): minbody-y2026-b90-v14-f4only-f20w (floor
# 2%) and -f25w (2.5%), each followed by its validate-chain.sh. The best-85% 2.5% run was stopped at generation 22.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in minbody-y2026-b90-v14-f4only-f20w minbody-y2026-b90-v14-f4only-f25w; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; exit 1; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night8 done"
