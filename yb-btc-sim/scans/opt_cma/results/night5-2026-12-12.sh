#!/usr/bin/env bash
# User request, 2026-12-12: the best-85% searches at both floors on F4's eighth version (SCAN_F4=v8) with Generator A
# as before: minbody-y2026-b85-v8-f20w (floor 2%) and minbody-y2026-b85-v8-f25w (2.5%), each followed by its
# validate-chain.sh. Waits for night4 (minbody-y2026-b85-sq-f25w on the sixth version) to finish, then installs the code
# staged in ~/generator_for_yb_simulations/staged-night5 (the frozen F4 versions, SCAN_F4=v8, COMPARE_RUNS), so that
# nothing night4 runs changes under it.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
until grep -qE "night4 done|failed" night4-2026-12-12.log; do sleep 60; done
echo "$(date -u +%H:%M) night4 over: $(tail -n 1 night4-2026-12-12.log)"
rsync -a ~/generator_for_yb_simulations/staged-night5/ ~/generator_for_yb_simulations/ || { echo "install failed"; exit 1; }
echo "$(date -u +%H:%M) code installed"
for RUN in minbody-y2026-b85-v8-f20w minbody-y2026-b85-v8-f25w; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; exit 1; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night5 done"
