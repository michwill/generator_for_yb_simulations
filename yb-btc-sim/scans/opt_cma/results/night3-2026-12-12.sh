#!/usr/bin/env bash
# User request, 2026-12-12: the best 85% of paths instead of 80%, at the same two floors: minbody-y2026-b85-f20w
# (floor 2%) and minbody-y2026-b85-f25w (2.5%), each search followed by its validate-chain.sh. The best-80% runs
# (minbody-y2026-f20w / f25w) stay as they are and join the comparison tables.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in minbody-y2026-b85-f20w minbody-y2026-b85-f25w; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; exit 1; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night3 done"
