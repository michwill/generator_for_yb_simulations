#!/usr/bin/env bash
# synth/fastmove_years.py for 2018 .. 2026 (user request 2026-12-12: which generator is more like reality, by year)
cd ~/generator_for_yb_simulations/yb-btc-sim
export SCAN_KLINES=$HOME/data/gena-native-ext PROCS=48 GENA_PROCS=40
for y in 2018 2019 2020 2021 2022 2023 2024 2025 2026; do
  SCAN_WINDOW=y$y nice -n 10 .venv/bin/python synth/fastmove_years.py 400 100 || echo "y$y failed"
done
.venv/bin/python synth/fastmove_years.py --table > /dev/null && echo "all done"
