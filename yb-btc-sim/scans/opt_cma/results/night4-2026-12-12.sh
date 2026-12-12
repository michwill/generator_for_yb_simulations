#!/usr/bin/env bash
# User request, 2026-12-12: the best-85% searches again at both floors on F4's sixth version (SCAN_F4=squeeze) with
# Generator A as before: minbody-y2026-b85-sq-f20w (floor 2%) and minbody-y2026-b85-sq-f25w (2.5%), each followed by
# its validate-chain.sh (finalists, compare and static on squeeze F4 paths, the real tapes, pps traces).
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in minbody-y2026-b85-sq-f20w minbody-y2026-b85-sq-f25w; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; exit 1; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night4 done"
