#!/usr/bin/env bash
# User request, 2026-12-17: the hold-and-release searches on F4 v15, minimising sqrt(the mean of the worst 35% x the mean of the best 90%) at the 2.5% floor,
# from live and from g40c11. Needs the generator's v15 (synth/f4_frozen/f4_v15.py) on the cluster.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in minhold-mix-y2026-v15-f25w-live minhold-mix-y2026-v15-f25w-g40c11; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; continue; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night22 done"
