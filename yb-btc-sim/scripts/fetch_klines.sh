#!/usr/bin/env bash
# Binance BTCUSDT one-second klines (data.binance.vision, public): monthly files 2024-11 .. 2026-10 into
# data/binance-1s-monthly/, daily 2026-11-01 .. 2026-12-04 into data/binance-1s/, each checked against its CHECKSUM;
# then 2026-12-05 00:00 .. 20:00 UTC, not yet in a daily file, from the public REST API (api.binance.com, 1000 klines a
# call) into data/binance-1s-api/BTCUSDT-1s-2026-12-05-to-2000.csv (open time in ms, close).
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
for d in $(seq -w 1 30); do get binance-1s $base/daily/klines/BTCUSDT/1s BTCUSDT-1s-2026-11-$d.zip; done
for d in 01 02 03 04; do get binance-1s $base/daily/klines/BTCUSDT/1s BTCUSDT-1s-2026-12-$d.zip; done
api=binance-1s-api/BTCUSDT-1s-2026-12-05-to-2000.csv
if [[ ! -s $api ]]; then
  mkdir -p binance-1s-api
  t0=1796428800000; t1=1796500800000  # 2026-12-05 00:00 .. 20:00 UTC, ms
  : > $api.tmp
  for ((t = t0; t < t1; t += 1000000)); do
    curl -s -f --retry 3 "https://api.binance.com/api/v3/klines?symbol=BTCUSDT&interval=1s&startTime=$t&endTime=$((t + 999999))&limit=1000" \
      | python3 -c 'import json, sys; [print(f"{k[0]},{k[4]}") for k in json.load(sys.stdin)]' >> $api.tmp
  done
  mv $api.tmp $api
fi
echo "all klines ok"
