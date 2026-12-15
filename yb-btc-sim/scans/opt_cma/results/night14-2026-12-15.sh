#!/usr/bin/env bash
# User request, 2026-12-14: stage 2 of the global scan for sqrt(the mean of the worst 35% x the mean of the best 90%) of the weekly TRD on F4 v14 alone:
# one short CMA-ES search per basin of the stage-1 map (minmix-map-y2026-v14) at each floor, each followed by its validate-chain.sh.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in minmix-ms-y2026-v14-f20w-s0 minmix-ms-y2026-v14-f20w-s1 minmix-ms-y2026-v14-f20w-s2 minmix-ms-y2026-v14-f20w-s3 minmix-ms-y2026-v14-f25w-s0 minmix-ms-y2026-v14-f25w-s1 minmix-ms-y2026-v14-f25w-s2 minmix-ms-y2026-v14-f25w-s3; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; continue; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night14 done"
