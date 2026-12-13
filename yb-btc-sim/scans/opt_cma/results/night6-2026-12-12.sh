#!/usr/bin/env bash
# User request, 2026-12-12 (overnight): the best-85% searches at both floors on F4 v8 ALONE, no Generator A in the search
# (what a forward-looking setup would pick): minbody-y2026-b85-v8-f4only-f20w (floor 2%) and -f25w (2.5%), each followed
# by its validate-chain.sh (finalists on fresh F4, compare and static on F4 and Generator A held-out, the real tapes,
# pps traces). Waits for night5 (the same searches with Generator A), then installs driver.py staged in
# ~/generator_for_yb_simulations/staged-night6 (COMPARE_RUNS with the F4-only runs).
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
until grep -qE "night5 done|failed" night5-2026-12-12.log; do sleep 60; done
echo "$(date -u +%H:%M) night5 over: $(tail -n 1 night5-2026-12-12.log)"
rsync -a ~/generator_for_yb_simulations/staged-night6/ ~/generator_for_yb_simulations/ || { echo "install failed"; exit 1; }
echo "$(date -u +%H:%M) code installed"
for RUN in minbody-y2026-b85-v8-f4only-f20w minbody-y2026-b85-v8-f4only-f25w; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; exit 1; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night6 done"
