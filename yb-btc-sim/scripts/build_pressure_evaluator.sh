#!/usr/bin/env bash
# Build the report_lean evaluator with the YB price-pressure and TRD metrics (patches/harness-yb-pressure.patch) without
# touching the curve-fx-sim checkout: its harness sources are copied to build/curve-fx-arb-harness, patched and built
# there, against the twocrypto-cpp install of the same checkout (build it first: scripts/cluster_build.sh on the
# blades).
#   scripts/build_pressure_evaluator.sh [CURVE_FX_SIM]   (default: ./curve-fx-sim)
#   -> build/curve-fx-arb-harness/build/report-lean/arb_evaluator_f64
# The patch only adds metrics (yb_pressure_*, yb_trd_*); every other metric is bit-identical to the unpatched
# evaluator.
# On NixOS (the blades) the build runs under nix-shell with the dependencies of scripts/cluster_build.sh.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
cfs=$(realpath "${1:-$here/curve-fx-sim}")
src=$here/build/curve-fx-arb-harness
tc=$cfs/twocrypto-cpp
[ -d "$tc/_install" ] || { echo "no twocrypto-cpp install at $tc/_install: build twocrypto-cpp first" >&2; exit 1; }
rm -rf "$src"
mkdir -p "$src"
rsync -a --exclude build --exclude .git "$cfs/curve-fx-arb-harness/" "$src/"
patch -d "$src" -p1 -s < "$here/patches/harness-yb-pressure.patch"
build="cmake -S $src -B $src/build/report-lean -DCMAKE_BUILD_TYPE=Release -DCURVE_FX_NATIVE_TUNING=OFF \
  -DCURVE_FX_ENABLE_IPO=OFF -DCMAKE_PREFIX_PATH=$tc/_install -DPOLICY_ID=report_lean \
  -DPOLICY_HEADER_PATH=$tc/include/pools/twocrypto_fx/policies/report_lean.hpp > $src/build-config.log \
  && cmake --build $src/build/report-lean --target arb_evaluator_f64 --parallel 16"
if [ -e /etc/NIXOS ]; then
  nix-shell -p cmake gnumake boost minizip zlib pkg-config --run "set -euo pipefail; $build"
else
  bash -c "set -euo pipefail; $build"
fi
echo "evaluator: $src/build/report-lean/arb_evaluator_f64"
