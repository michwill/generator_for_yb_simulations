#!/usr/bin/env bash
# Walk-forward check of re-tuning every year: the per-year best points (y2024, y2025, y2026) and f4-drv's best, each at
# its own fee, live at 30 bp, on each year's held-out paths: F4 seeds 4001-5000, same-year Generator A seeds 2001-2500
# (ids 2001-2500) and the real tape (Binance, feed = tape). Started by after.sh once launch.sh is done.
cd ~/generator_for_yb_simulations/yb-btc-sim
R=scans/opt_cma/results
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
cp $R/y2026/config.json $R/y2026/best.json $R/years/
D="nice -n 10 .venv/bin/python scans/opt_cma/driver.py --run years --set years"
export SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=cascade
echo "$(date -u +%H:%M) start"
for W in 2024 2025 2026; do
  SCAN_WINDOW=y$W $D --source f4 --ids 0 --tag real-y$W --hosts blade-a5 --procs 1 --workers 112 > $R/years/driver-years-real-y$W.log 2>&1 &
  SCAN_WINDOW=y$W $D --source f4 --ids 4001-5000 --tag f4-y$W --hosts $H --procs 8 --workers 112 > $R/years/driver-years-f4-y$W.log 2>&1
  SCAN_WINDOW=y$W $D --source genay --ids 2001-2500 --tag gena-y$W --hosts $H --procs 8 --workers 112 > $R/years/driver-years-gena-y$W.log 2>&1
  wait
  echo "$(date -u +%H:%M) y$W done"
done
echo "$(date -u +%H:%M) all done"
