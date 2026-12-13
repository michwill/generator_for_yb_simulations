#!/usr/bin/env bash
# User request, 2026-12-13: the best-85% searches at both floors on F4's fourteenth version alone (SCAN_F4=v14, no
# Generator A in the search): minbody-y2026-b85-v14-f4only-f20w (floor 2%) and -f25w (2.5%), each followed by its
# validate-chain.sh (finalists on fresh F4 v14, compare and static on F4 v14 and Generator A held-out, the real tapes,
# pps traces): what Generator A and the real feed say about the optimum F4 v14 alone finds.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in minbody-y2026-b85-v14-f4only-f20w minbody-y2026-b85-v14-f4only-f25w; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; exit 1; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night7 done"
