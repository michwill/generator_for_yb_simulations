#!/usr/bin/env bash
# Overnight 2026-12-11/12 (user request): mintail-y2026-fg75-f20w (floor 2%), then mintail-y2026-fg75-f25w (2.5%),
# each search followed by its validate-chain.sh
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in mintail-y2026-fg75-f20w mintail-y2026-fg75-f25w; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; exit 1; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night done"
