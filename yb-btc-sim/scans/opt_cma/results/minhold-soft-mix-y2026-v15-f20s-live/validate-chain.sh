#!/usr/bin/env bash
# minhold-soft-mix-y2026-v15-f20s-live (F4 v15 alone in the search, SCAN_F4=v15), after the search: (1) the pick on fresh paths (F4 6001-10000): the best evaluation, the
# final CMA-ES mean and the 5 best distinct feasible candidates, each at its own fee; the lowest (smooth floor) sqrt(the mean of the worst 35% x the mean of the best 90%) with the score at
# least 2.5% and the worst 25% within live's (finalists.py -> finalists.txt, chosen.json). (2) The pick against the other runs' picks and
# live, each at its own fee (driver.py --set compare; own-fee values interpolated between sweep fees). (3) The pick
# read exactly at its own fee against the same with the driver off at static RPFs 0.30 .. 0.45 (--set static). (2) and
# (3) on held-out F4 2026 (4001-5000), Generator A 2026 (2001-2500) and the real 2026 tape with both feeds. (4)
# pricePerShare and redemption on the real tape, both feeds (pps_trace.py --at chosen).
cd ~/generator_for_yb_simulations/yb-btc-sim
R=scans/opt_cma/results/minhold-soft-mix-y2026-v15-f20s-live
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
export SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v15
echo "$(date -u +%H:%M) start"
nice -n 10 .venv/bin/python scans/opt_cma/finalists.py --run minhold-soft-mix-y2026-v15-f20s-live --ids 6001-10000 --hosts $H \
  --procs 48 --workers 128 > $R/finalists.log 2>&1 || { echo "finalists failed"; exit 1; }
echo "$(date -u +%H:%M) finalists done: $(cat $R/chosen.json)"
AT="$(cat $R/chosen.json | tr -d ' ')"
for SET in compare "static --values 0.30,0.33,0.36,0.39,0.42,0.45"; do
  S=${SET%% *}
  D="nice -n 10 .venv/bin/python scans/opt_cma/driver.py --run minhold-soft-mix-y2026-v15-f20s-live --set $SET --at $AT"
  $D --ids 0 --tag real --hosts blade-a5 --procs 1 --workers 112 > $R/driver-$S-real.log 2>&1 &
  SCAN_ORACLE=pyth $D --ids 0 --tag real-pyth --hosts blade-b7 --procs 1 --workers 112 > $R/driver-$S-real-pyth.log 2>&1 &
  $D --ids 4001-5000 --hosts $H --procs 8 --workers 112 > $R/driver-$S.log 2>&1 || echo "$S f4 failed"
  $D --source genay --ids 2001-2500 --tag gena --hosts $H --procs 8 --workers 112 > $R/driver-$S-gena.log 2>&1 \
    || echo "$S gena failed"
  wait; echo "$(date -u +%H:%M) $S done"
done
P=".venv/bin/python scans/opt_cma/pps_trace.py --run minhold-soft-mix-y2026-v15-f20s-live --at chosen --source real"
ssh blade-a4 "cd $PWD && SCAN_WINDOW=y2026 SCAN_KLINES=$SCAN_KLINES SCAN_ORACLE=pyth nice -n 10 $P" > $R/pps-real-pyth.log 2>&1 &
ssh blade-b4 "cd $PWD && SCAN_WINDOW=y2026 SCAN_KLINES=$SCAN_KLINES nice -n 10 $P" > $R/pps-real.log 2>&1 &
wait; echo "$(date -u +%H:%M) all done"
