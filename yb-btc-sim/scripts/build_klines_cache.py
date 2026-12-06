"""Binance BTCUSDT one-second klines -> one array of the close per second, 2024-11-01 .. 2026-12-05 20:00 (exclusive).

data/klines-cache/btcusdt-1s-close.f64: float64 per second from E0 = 2024-11-01 00:00 UTC, the close of that second's
kline, forward-filled over seconds without one (NaN only before the first). Monthly files 2024-11 .. 2026-10 from
data/binance-1s-monthly, daily 2026-11-01 .. 2026-12-04 from data/binance-1s, and 2026-12-05 00:00 .. 20:00 from the REST
API (data/binance-1s-api), all fetched by scripts/fetch_klines.sh. Open times are in ms
before 2025 and in us after. About 0.5 GB; read it with np.memmap.

usage: uv run python scripts/build_klines_cache.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
E0 = 1730419200  # 2024-11-01 00:00 UTC
E1 = 1796500800  # 2026-12-05 20:00 UTC (earlier: 1796392800, 2026-12-04 14:00; 1795996800, 2026-11-30 00:00)
OUT = ROOT / "data/klines-cache/btcusdt-1s-close.f64"


def files():
    for y in range(2024, 2027):
        for m in range(1, 13):
            if (2024, 11) <= (y, m) <= (2026, 10):
                yield ROOT / f"data/binance-1s-monthly/BTCUSDT-1s-{y}-{m:02d}.zip"
    for d in range(1, 31):
        yield ROOT / f"data/binance-1s/BTCUSDT-1s-2026-11-{d:02d}.zip"
    for d in range(1, 5):
        yield ROOT / f"data/binance-1s/BTCUSDT-1s-2026-12-{d:02d}.zip"
    yield ROOT / "data/binance-1s-api/BTCUSDT-1s-2026-12-05-to-2000.csv"


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    close = np.lib.format.open_memmap(OUT.with_suffix(".tmp.npy"), mode="w+", dtype=np.float64, shape=(E1 - E0,))
    close[:] = np.nan
    for f in files():
        df = (pd.read_csv(f, header=None, names=["t", "c"]) if f.suffix == ".csv" else
              pd.read_csv(f, header=None, usecols=[0, 4], names=["t", "c"], compression="zip"))
        if not np.issubdtype(df.t.dtype, np.number):  # a header row
            df = df[pd.to_numeric(df.t, errors="coerce").notna()].astype({"t": np.int64, "c": np.float64})
        t = df.t.to_numpy(np.int64)
        s = np.where(t > 10**14, t // 1_000_000, t // 1000) - E0
        keep = (s >= 0) & (s < len(close))
        close[s[keep]] = df.c.to_numpy(np.float64)[keep]
        print(f.name, len(df), flush=True)
    ok = ~np.isnan(close)
    print("seconds with a kline:", int(ok.sum()), "of", len(close))
    fill = np.where(ok, np.arange(len(close)), 0)
    np.maximum.accumulate(fill, out=fill)
    out = np.memmap(OUT, mode="w+", dtype=np.float64, shape=(E1 - E0,))
    out[:] = np.where(np.maximum.accumulate(ok), close[fill], np.nan)
    out.flush()
    del close
    OUT.with_suffix(".tmp.npy").unlink()
    print("wrote", OUT)


if __name__ == "__main__":
    main()
