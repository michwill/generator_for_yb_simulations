#!/usr/bin/env bash
# mintail-y2026-fg75-f20, after the search (as mintail-y2026-fg75): (1) the pick on fresh paths (F4 seeds 6001-7000 and
# Generator A seeds 3001-3500, used neither by the search nor by the checks): the best evaluation, the final CMA-ES mean
# and the 5 best distinct feasible candidates, each at its own fee; the lowest tail with the score at least 2% on each
# source (finalists.py -> finalists.txt, chosen.json). (2) The pick against the other runs' picks (f15's, fg75's and
# g1's among them) and live, each at its own fee (driver.py --set compare --at the pick): held-out F4 2026
# (4001-5000), the real 2026 tape (Binance; and the real Pyth feed), same-year Generator A 2026 (seeds 2000-2499);
# loss% in each table: paths whose redemption value is gone at some point.
cd ~/generator_for_yb_simulations/yb-btc-sim
R=scans/opt_cma/results/mintail-y2026-fg75-f20
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
export SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=cascade
echo "$(date -u +%H:%M) start"
nice -n 10 .venv/bin/python scans/opt_cma/finalists.py --run mintail-y2026-fg75-f20 --ids 6001-7000 --ids2 3001-3500 --hosts $H --procs 16 \
  --workers 112 > $R/finalists.log 2>&1 || { echo "finalists failed"; exit 1; }
echo "$(date -u +%H:%M) finalists done: $(cat $R/chosen.json)"
AT="$(cat $R/chosen.json)"
D="nice -n 10 .venv/bin/python scans/opt_cma/driver.py --run mintail-y2026-fg75-f20 --set compare"
$D --at "$AT" --ids 0 --tag real --hosts blade-a5 --procs 1 --workers 112 > $R/driver-compare-real.log 2>&1 &
SCAN_ORACLE=pyth $D --at "$AT" --ids 0 --tag real-pyth --hosts blade-b7 --procs 1 --workers 112 > $R/driver-compare-real-pyth.log 2>&1 &
$D --at "$AT" --ids 4001-5000 --hosts $H --procs 8 --workers 112 > $R/driver-compare.log 2>&1; echo "$(date -u +%H:%M) f4 done"
$D --at "$AT" --source genay --ids 2001-2500 --tag gena --hosts $H --procs 8 --workers 112 > $R/driver-compare-gena.log 2>&1
wait; echo "$(date -u +%H:%M) all done"
