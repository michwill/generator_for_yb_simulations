#!/usr/bin/env bash
# User request, 2026-12-14: stage 2 of the global scan for the mean of the best 85% of the weekly TRD on F4 v14 alone:
# one short CMA-ES search per basin of the stage-1 map (minbody-map-y2026-v14-b85) at each floor, each followed by its validate-chain.sh.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
until grep -q "night12 done" night12-2026-12-14.log 2>/dev/null; do sleep 300; done
echo "$(date -u +%H:%M) night12-2026-12-14.log: night12 done"
cp -v ~/generator_for_yb_simulations/staged-night13/* ../ && echo "$(date -u +%H:%M) installed staged-night13"
for RUN in minbody-ms-y2026-b85-v14-f20w-s0 minbody-ms-y2026-b85-v14-f20w-s1 minbody-ms-y2026-b85-v14-f20w-s2 minbody-ms-y2026-b85-v14-f20w-s3 minbody-ms-y2026-b85-v14-f25w-s0 minbody-ms-y2026-b85-v14-f25w-s1 minbody-ms-y2026-b85-v14-f25w-s2 minbody-ms-y2026-b85-v14-f25w-s3; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; continue; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night13 done"
