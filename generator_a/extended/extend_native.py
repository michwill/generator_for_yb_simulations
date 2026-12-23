"""Extend build_native.py's arrays past their end, into a new directory, without rebuilding the years before.

The new seconds come from the daily files in --src (data.binance.vision, checked as fetch.sh checks them) and, for the
hours not yet in a daily file, from CSVs of the public REST API (open time in ms, open, high, low, close: one row per
second). The layout is build_native.py's: index i holds the bar that opened at t0 + i - 1, seconds without a kline carry
the last close in price, high and low, and meta.json / gaps.json count the missing seconds and list the gaps of a
minute or more (the old ones kept, the new part's added). The old arrays are copied unchanged.

  usage: python extend_native.py --base ~/data/gena-native-ext --src ~/data/binance-1s --api ~/data/binance-1s-api \
             --end 2026-12-23T20:00 --out ~/data/gena-native-ext-1223
"""
from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from build_native import COINS, FIELDS, read, year_of


def new_files(src: Path, api: Path | None, sym: str, end_old: int, end_new: int) -> list[Path]:
    """The daily zips from the day of the old end's last bar on, then the API CSVs (both checked by name and date)."""
    first = datetime.fromtimestamp(end_old - 1, timezone.utc).strftime("%Y-%m-%d")
    last = datetime.fromtimestamp(end_new - 1, timezone.utc).strftime("%Y-%m-%d")
    out = [f for f in sorted((src / sym).glob(f"{sym}-1s-????-??-??.zip")) if first <= f.name[len(sym) + 4:len(sym) + 14] <= last]
    missing = [f for f in out if not Path(str(f) + ".ok").exists()]
    if missing:
        raise SystemExit(f"unchecked files: {missing[:3]}")
    if api is not None:
        out += sorted(api.glob(f"{sym}-1s-*-api-*.csv"))
    return out


def read_any(f: Path) -> pd.DataFrame:
    if f.suffix == ".zip":
        return read(f)
    df = pd.read_csv(f, header=None, usecols=[0, 2, 3, 4], names=["t", "h", "l", "c"])
    df = df.astype({"t": np.int64, "h": float, "l": float, "c": float})
    df["t"] = np.where(df["t"] > 10**14, df["t"] // 10**6, df["t"] // 10**3)
    return df


def extend(base: Path, src: Path, api: Path | None, out: Path, coin: str, end_new: int) -> dict:
    sym = COINS[coin]
    meta = json.loads((base / coin / "meta.json").read_text())
    t0, end_old = meta["t0"], meta["end"]
    if end_new <= end_old:
        raise SystemExit(f"{coin}: the new end is not past the old one ({end_old})")
    n_old, n = end_old - t0, end_new - t0
    d = out / coin
    d.mkdir(parents=True, exist_ok=True)
    arr = {k: np.lib.format.open_memmap(d / f"{k}.tmp.npy", mode="w+", dtype=np.float64, shape=(n,)) for k in FIELDS}
    for k in FIELDS:  # the old arrays, unchanged
        old = np.load(base / coin / f"{k}.npy", mmap_mode="r")
        for s in range(0, n_old, 10**7):
            arr[k][s:min(n_old, s + 10**7)] = old[s:min(n_old, s + 10**7)]
    m = n - n_old
    new = {k: np.full(m, np.nan) for k in FIELDS}
    seen = np.zeros(m, dtype=bool)
    for f in new_files(src, api, sym, end_old, end_new):
        df = read_any(f)
        i = df["t"].to_numpy() - t0 + 1 - n_old  # completion second t + 1, in the new part
        ok = (i >= 0) & (i < m)
        i = i[ok]
        if len(np.unique(i)) != len(i) or seen[i].any():
            raise SystemExit(f"{f.name}: repeated seconds")
        for k, col in zip(FIELDS, ("c", "h", "l")):
            new[k][i] = df[col].to_numpy()[ok]
        seen[i] = True
        print(f"{coin} {f.name}: {ok.sum()} new seconds", flush=True)
    last = float(arr["price"][n_old - 1])
    idx = np.where(seen, np.arange(m), -1)
    np.maximum.accumulate(idx, out=idx)
    fill = np.where(idx >= 0, new["price"][np.maximum(idx, 0)], last)
    for k in FIELDS:
        arr[k][n_old:] = np.where(seen, new[k], fill)
        arr[k].flush()
        del arr[k]
        (d / f"{k}.tmp.npy").replace(d / f"{k}.npy")
    miss = ~seen
    edges = np.flatnonzero(np.diff(np.r_[0, miss.astype(np.int8), 0]))
    starts, stops = edges[::2] + n_old, edges[1::2] + n_old  # index ranges [start, stop) in the full arrays
    gaps = json.loads((base / coin / "gaps.json").read_text())
    gaps += [{"from": int(t0 + a), "to": int(t0 + b), "seconds": int(b - a)} for a, b in zip(starts, stops) if b - a >= 60]
    per_year = {int(y): v for y, v in meta["missing_seconds_by_year"].items()}
    for a, b in zip(starts, stops):
        for y in range(year_of(t0 + a), year_of(t0 + b - 1) + 1):
            lo = max(a, int(datetime(y, 1, 1, tzinfo=timezone.utc).timestamp()) - t0)
            hi = min(b, int(datetime(y + 1, 1, 1, tzinfo=timezone.utc).timestamp()) - t0)
            per_year[y] = per_year.get(y, 0) + int(max(0, hi - lo))
    meta.update({"end": end_new, "observed_seconds": int(meta["observed_seconds"] + seen.sum()),
                 "missing_seconds": int(meta["missing_seconds"] + miss.sum()),
                 "missing_seconds_by_year": {str(y): v for y, v in sorted(per_year.items())},
                 "gaps_of_a_minute_or_more": len(gaps),
                 "source": meta["source"] + (f"; from {datetime.fromtimestamp(end_old, timezone.utc):%Y-%m-%d %H:%M} extended by "
                                             "extend_native.py (daily files, then the public REST API for the hours "
                                             "not yet in one)")})
    (d / "meta.json").write_text(json.dumps(meta, indent=2))
    (d / "gaps.json").write_text(json.dumps(gaps, indent=1))
    return meta


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", type=Path, required=True)
    ap.add_argument("--src", type=Path, required=True)
    ap.add_argument("--api", type=Path, default=None)
    ap.add_argument("--end", required=True, help="the new end, UTC, exclusive (YYYY-MM-DDTHH:MM)")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    end = int(datetime.fromisoformat(a.end).replace(tzinfo=timezone.utc).timestamp())
    if a.out.resolve() == a.base.resolve():
        raise SystemExit("--out must differ from --base (the old arrays stay as they are)")
    a.out.mkdir(parents=True, exist_ok=True)
    for coin in COINS:
        m = extend(a.base.expanduser(), a.src.expanduser(), a.api.expanduser() if a.api else None, a.out, coin, end)
        print(coin, {k: m[k] for k in ("t0", "end", "observed_seconds", "missing_seconds", "gaps_of_a_minute_or_more")}, flush=True)
    for f in a.base.glob("*"):  # anything else the base holds (none expected), copied as is
        if f.is_file():
            shutil.copy2(f, a.out / f.name)


if __name__ == "__main__":
    main()
