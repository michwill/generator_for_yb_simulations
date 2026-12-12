#!/usr/bin/env bash
# After night-2026-12-12.sh (user request, 2026-12-12): install the code staged in scans/opt_cma_next (the body
# statistic and the tail cap; staged so that the first night kept the code it started with), then
# minbody-y2026-f20w (floor 2%) and minbody-y2026-f25w (2.5%), each search followed by its validate-chain.sh
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
while pgrep -u "$USER" -f "[n]ight-2026-12-12.sh" > /dev/null; do sleep 60; done
echo "$(date -u +%H:%M) the first night ended: $(tail -n 1 night-2026-12-12.log)"
cp ../../opt_cma_next/*.py ../ && echo "$(date -u +%H:%M) code installed"
for RUN in minbody-y2026-f20w minbody-y2026-f25w; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || { echo "$(date -u +%H:%M) $RUN search failed"; exit 1; }
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night2 done"
