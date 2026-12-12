#!/usr/bin/env bash
# F4's sixth version (SCAN_F4=squeeze, 2026-12-12: cascades modulated by cycle phase and the last 30 days, upward
# squeezes out of calm months) for the picks (user, 2026-12-12: then decide whether to re-optimise on it):
# driver.py --set compare from minbody-y2026-b85-f25w (its pick, the other runs' picks and live, each at its own fee) on
# held-out F4 2026 seeds 4001-5000 with the sixth version: paired with the same seeds on the fifth (driver-compare.npz
# from the run's validate chain). Generator A and the real tapes don't change.
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
R=scans/opt_cma/results/minbody-y2026-b85-f25w
AT="$(cat $R/chosen.json | tr -d ' ')"
export SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext
echo "$(date -u +%H:%M) start"
SCAN_F4=squeeze nice -n 10 .venv/bin/python scans/opt_cma/driver.py --run minbody-y2026-b85-f25w --set compare --at $AT \
  --ids 4001-5000 --tag squeeze --hosts $H --procs 8 --workers 112 > $R/driver-compare-squeeze.log 2>&1 \
  || { echo "compare squeeze failed"; exit 1; }
echo "$(date -u +%H:%M) all done"
