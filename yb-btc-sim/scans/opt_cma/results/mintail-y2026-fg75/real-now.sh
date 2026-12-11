#!/usr/bin/env bash
# fg75's best points (gen 49 and gen 75) on the real 2026 tape, Binance and Pyth feeds, each at its own fee (driver --set compare)
cd ~/generator_for_yb_simulations/yb-btc-sim
R=scans/opt_cma/results/mintail-y2026-fg75
export SCAN_WINDOW=y2026 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=cascade
G49='[0.36797789580287354, 0.32055367362392295, 0.38447624206838815, 0.016471917175984892, 0.22638601259555977, 0.4512087027246895, 0.38843719955558026, 0.3035366380694382, 0.34013854150607803, 0.39301874211592963, 0.9573545653322045]'
G75='[0.3501885150656748, 0.34029467792515733, 0.3675198479608153, 0.024405362155998322, 0.2265802660561531, 0.39556534926657627, 0.40385360604920345, 0.2511262441342857, 0.32651836048336297, 0.3876381606584392, 0.987163711480122]'
D="nice -n 10 .venv/bin/python scans/opt_cma/driver.py --run mintail-y2026-fg75 --set compare --ids 0 --procs 1 --workers 64"
$D --at "$G49" --tag real-g49 --hosts blade-b9 > $R/driver-compare-real-g49.log 2>&1 &
SCAN_ORACLE=pyth $D --at "$G49" --tag real-pyth-g49 --hosts blade-a5 > $R/driver-compare-real-pyth-g49.log 2>&1 &
$D --at "$G75" --tag real-g75 --hosts blade-b7 > $R/driver-compare-real-g75.log 2>&1 &
SCAN_ORACLE=pyth $D --at "$G75" --tag real-pyth-g75 --hosts blade-a3 > $R/driver-compare-real-pyth-g75.log 2>&1 &
wait; echo "$(date -u +%H:%M) done"
