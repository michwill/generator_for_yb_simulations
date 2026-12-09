#!/usr/bin/env bash
# The real-Pyth validations again, on the refetched feed (see pyth-rerun.sh); run locally like the first time.
cd "$(dirname "$0")/../../.."
V="nice -n 10 .venv/bin/python scans/opt_cma/validate.py"
P=""
for r in 0.58 0.60 0.62 0.64 0.70 0.76; do P="$P --point r$r:g25c1:rpf=$r,donation=0.0005"; done
SCAN_ORACLE=pyth $V --run f4-ema --ids 0 --top 8 --sep 0.08 --tag real --local --procs 1 --workers 12 \
  > scans/opt_cma/results/f4-ema/validate-pyth-real.log 2>&1; echo "f4-ema real: exit $?"
SCAN_ORACLE=pyth $V --run f4-cvar --top 8 --top-loss 6 --sep 0.08 --within 0.01 --ids 0 --tag real --local --draws 0 \
  --procs 1 --workers 14 > scans/opt_cma/results/f4-cvar/validate-pyth-real.log 2>&1; echo "f4-cvar real: exit $?"
SCAN_ORACLE=pyth $V --run f4-cvar --top 0 --extra f4-cvar/g25c1 $P --ids 0 --tag band-real --local --draws 0 \
  --procs 1 --workers 12 > scans/opt_cma/results/f4-cvar/validate-pyth-band-real.log 2>&1; echo "f4-cvar band-real: exit $?"
