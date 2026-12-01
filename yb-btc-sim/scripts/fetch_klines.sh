#!/usr/bin/env bash
# Binance BTCUSDT one-second klines (data.binance.vision, public): monthly files 2024-11 .. 2026-10 into
# data/binance-1s-monthly/, daily 2026-11-01 .. 2026-11-29 into data/binance-1s/, each checked against its CHECKSUM.
set -euo pipefail
cd "$(dirname "$0")/../data"
base=https://data.binance.vision/data/spot
get() {  # dir url_dir file
  [[ -s $1/$3 && -s $1/$3.CHECKSUM ]] && (cd "$1" && sha256sum -c --quiet "$3.CHECKSUM" 2>/dev/null) && return 0
  curl -s -f --retry 3 -o "$1/$3" "$2/$3" && curl -s -f --retry 3 -o "$1/$3.CHECKSUM" "$2/$3.CHECKSUM"
  (cd "$1" && sha256sum -c --quiet "$3.CHECKSUM") || { echo "checksum failed: $3"; return 1; }
}
for y in $(seq 2024 2026); do for m in $(seq -w 1 12); do
  [[ $y == 2024 && $m < 11 ]] && continue
  [[ $y == 2026 && $m > 10 ]] && continue
  get binance-1s-monthly $base/monthly/klines/BTCUSDT/1s BTCUSDT-1s-$y-$m.zip
done; echo "$y done"; done
for d in $(seq -w 1 29); do get binance-1s $base/daily/klines/BTCUSDT/1s BTCUSDT-1s-2026-11-$d.zip; done
echo "all klines ok"
