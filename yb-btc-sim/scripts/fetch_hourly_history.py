"""Binance BTCUSDT hourly klines from 2017-08-17 to 2024-11-01 (where the 1 s close cache starts), for real-history
paths (scans/lib/gridscan.py: SCAN_PATHS=history): open time, close, high and low of each hour from Binance's public
market-data API, into data/btc-1h-history.npz (~2 MB; data/ is not tracked).

usage: uv run python scripts/fetch_hourly_history.py
"""

import json
import time
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/btc-1h-history.npz"
START, END = 1502942400, 1730419200  # 2017-08-17 00:00, 2024-11-01 00:00 UTC
URL = "https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1h&startTime={}&limit=1000"


def main():
    rows, cur = [], START * 1000
    while cur < END * 1000:
        for attempt in range(5):
            try:
                batch = json.load(urllib.request.urlopen(URL.format(cur), timeout=30))
                break
            except OSError:
                time.sleep(2 ** attempt)
        else:
            raise SystemExit(f"failed at {cur}")
        if not batch:
            break
        rows += [(int(k[0]) // 1000, float(k[4]), float(k[2]), float(k[3])) for k in batch if int(k[0]) < END * 1000]
        cur = int(batch[-1][0]) + 3_600_000
    a = np.array(rows)
    np.savez_compressed(OUT, t=a[:, 0].astype(np.int64), close=a[:, 1], high=a[:, 2], low=a[:, 3])
    print(f"{len(a)} hours, {a[0, 0]:.0f} .. {a[-1, 0]:.0f} -> {OUT}")


if __name__ == "__main__":
    main()
