#!/usr/bin/env bash
# Binance spot one-second klines for BTCUSDT and ETHUSDT from data.binance.vision: the monthly files 2017-08 .. 2026-11
# and the daily files 2026-12-01 .. 2026-12-09, each checked against its published SHA-256. Into $DEST/<SYMBOL>/;
# files already there and checked are kept, so a stopped fetch resumes. About 14 GB.
#   usage: DEST=~/data/binance-1s bash fetch.sh
set -euo pipefail
DEST=${DEST:-$HOME/data/binance-1s}
BASE=https://data.binance.vision/data/spot
one() {  # $1: monthly|daily, $2: symbol, $3: period (YYYY-MM or YYYY-MM-DD)
  local kind=$1 sym=$2 p=$3 dir=$DEST/$2 f=$2-1s-$3.zip
  mkdir -p "$dir"; cd "$dir"
  [ -f "$f.ok" ] && return 0
  curl -sfL --retry 5 --retry-delay 5 -o "$f.CHECKSUM" "$BASE/$kind/klines/$sym/1s/$f.CHECKSUM"
  curl -sfL --retry 5 --retry-delay 5 -o "$f" "$BASE/$kind/klines/$sym/1s/$f"
  if sha256sum -c --status "$f.CHECKSUM"; then touch "$f.ok"; else echo "checksum failed: $f" >&2; rm -f "$f"; return 1; fi
}
export -f one; export DEST BASE
{
  for sym in BTCUSDT ETHUSDT; do
    for y in $(seq 2017 2026); do for m in $(seq -w 1 12); do
      [[ "$y-$m" < "2017-08" || "$y-$m" > "2026-11" ]] || echo "monthly $sym $y-$m"
    done; done
    for d in $(seq 1 9); do printf "daily %s 2026-12-%02d\n" "$sym" "$d"; done
  done
} | xargs -P 4 -L 1 bash -c 'one "$0" "$1" "$2"'
echo "all fetched: $(ls $DEST/*/*.ok | wc -l) files"
