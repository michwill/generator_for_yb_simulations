#!/usr/bin/env bash
# Build twocrypto-cpp and the report_lean evaluator (arb_evaluator_f64) of a curve-fx-sim checkout on the NixOS blades,
# with the reference flags of yb-llamalend/setup.sh (Release, no native tuning, no IPO). Dependencies from nix-shell.
#   scripts/cluster_build.sh [CURVE_FX_SIM]     (default: ~/generator_for_yb_simulations/curve-fx-sim)
set -euo pipefail
cfs=$(realpath "${1:-$HOME/generator_for_yb_simulations/curve-fx-sim}")
exec nix-shell -p cmake gnumake boost minizip zlib pkg-config --run "
set -euo pipefail
tc=$cfs/twocrypto-cpp
cmake -S \$tc -B \$tc/build/release -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=\$tc/_install \
  -DTWOCRYPTO_POOL_BUILD_TESTS=OFF -DTWOCRYPTO_POOL_BUILD_BENCHMARKS=OFF
cmake --build \$tc/build/release --target install --parallel 16
h=$cfs/curve-fx-arb-harness
cmake -S \$h -B \$h/build/report-lean -DCMAKE_BUILD_TYPE=Release -DCURVE_FX_NATIVE_TUNING=OFF -DCURVE_FX_ENABLE_IPO=OFF \
  -DCMAKE_PREFIX_PATH=\$tc/_install -DPOLICY_ID=report_lean \
  -DPOLICY_HEADER_PATH=\$tc/include/pools/twocrypto_fx/policies/report_lean.hpp
cmake --build \$h/build/report-lean --target arb_evaluator_f64 --parallel 16
echo evaluator: \$h/build/report-lean/arb_evaluator_f64
"
