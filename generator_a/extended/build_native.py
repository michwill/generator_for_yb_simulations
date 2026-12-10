"""Binance one-second klines (fetch.sh) -> Generator A's native source arrays, extended to Aug 2017 .. Dec 2026.

The layout is that of the released source (/home/george/derived/reversals/btc_eth_paths/native, read-only): per coin a
directory with price.npy, high.npy and low.npy (float64) and meta.json; index i holds the bar that opened at t0 + i - 1
(its UTC completion second t0 + i), index 0 is an unavailable boundary. Seconds without a kline (exchange outages:
Binance writes a kline for every second it trades or not) carry the last close in all three arrays and are counted in
meta.json, per year, with every gap of a minute or more listed in gaps.json.

t0 is the first second both coins have a kline (BTCUSDT and ETHUSDT opened on 2017-08-17); end is 2026-12-10 00:00 UTC
(exclusive, the last daily file). --check compares the overlap with the released arrays (2024-01-01 .. 2026-11-02),
which must agree exactly.

  usage: python build_native.py --src ~/data/binance-1s --out ~/data/gena-native-ext [--check]
"""
from __future__ import annotations

import argparse
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

COINS = {"btc": "BTCUSDT", "eth": "ETHUSDT"}
END = 1796860800  # 2026-12-10 00:00 UTC, exclusive
RELEASED = Path("/home/george/derived/reversals/btc_eth_paths/native")
FIELDS = ("price", "high", "low")


def year_of(t: int) -> int:
    return datetime.fromtimestamp(t, timezone.utc).year


def files(src: Path, sym: str) -> list[Path]:
    out = sorted((src / sym).glob(f"{sym}-1s-????-??.zip")) + sorted((src / sym).glob(f"{sym}-1s-????-??-??.zip"))
    missing = [f for f in out if not Path(str(f) + ".ok").exists()]
    if missing:
        raise SystemExit(f"unchecked files: {missing[:3]}")
    return out


def read(f: Path) -> pd.DataFrame:
    with zipfile.ZipFile(f) as z:
        with z.open(z.namelist()[0]) as fh:
            df = pd.read_csv(fh, header=None, usecols=[0, 2, 3, 4], names=["t", "h", "l", "c"])
    df = df[pd.to_numeric(df["t"], errors="coerce").notna()].astype({"t": np.int64, "h": float, "l": float, "c": float})
    # open times in ms before 2025, in us from 2025
    df["t"] = np.where(df["t"] > 10**14, df["t"] // 10**6, df["t"] // 10**3)
    return df


def first_open(src: Path, sym: str) -> int:
    return int(read(files(src, sym)[0])["t"].min())


def build(src: Path, out: Path, coin: str, t0: int) -> dict:
    sym = COINS[coin]
    n = END - t0
    d = out / coin
    d.mkdir(parents=True, exist_ok=True)
    arr = {k: np.lib.format.open_memmap(d / f"{k}.tmp.npy", mode="w+", dtype=np.float64, shape=(n,)) for k in FIELDS}
    seen = np.lib.format.open_memmap(d / "seen.tmp.npy", mode="w+", dtype=np.bool_, shape=(n,))
    for a in arr.values():
        a[:] = np.nan
    seen[:] = False
    for f in files(src, sym):
        df = read(f)
        i = df["t"].to_numpy() - t0 + 1  # completion second t + 1
        ok = (i >= 1) & (i < n)
        i = i[ok]
        if len(np.unique(i)) != len(i):
            raise SystemExit(f"{f.name}: repeated seconds")
        for k, col in zip(FIELDS, ("c", "h", "l")):
            arr[k][i] = df[col].to_numpy()[ok]
        seen[i] = True
        print(f"{coin} {f.name}: {ok.sum()} seconds", flush=True)
    # carry the last close over seconds without a kline (all three arrays), in chunks
    last, step = np.nan, 10**7
    for s in range(1, n, step):
        e = min(n, s + step)
        c, m = np.array(arr["price"][s:e]), np.array(seen[s:e])
        idx = np.where(m, np.arange(e - s), -1)
        np.maximum.accumulate(idx, out=idx)
        fill = np.where(idx >= 0, c[np.maximum(idx, 0)], last)
        for k in FIELDS:
            v = np.array(arr[k][s:e])
            arr[k][s:e] = np.where(m, v, fill)
        if m.any():
            last = c[np.flatnonzero(m)[-1]]
    if not np.isfinite(arr["price"][1]):
        raise SystemExit(f"{coin}: no kline at t0")
    # gaps of a minute or more, and missing seconds per year
    miss = ~np.array(seen[1:])
    edges = np.flatnonzero(np.diff(np.r_[0, miss.astype(np.int8), 0]))
    starts, stops = edges[::2] + 1, edges[1::2] + 1  # index ranges [start, stop)
    gaps = [{"from": int(t0 + a), "to": int(t0 + b), "seconds": int(b - a)} for a, b in zip(starts, stops) if b - a >= 60]
    per_year: dict[int, int] = {}
    for a, b in zip(starts, stops):
        for y in range(year_of(t0 + a), year_of(t0 + b - 1) + 1):
            lo = max(a, int(datetime(y, 1, 1, tzinfo=timezone.utc).timestamp()) - t0)
            hi = min(b, int(datetime(y + 1, 1, 1, tzinfo=timezone.utc).timestamp()) - t0)
            per_year[y] = per_year.get(y, 0) + int(max(0, hi - lo))
    for k in FIELDS:
        arr[k].flush()
        del arr[k]
        (d / f"{k}.tmp.npy").replace(d / f"{k}.npy")
    del seen
    (d / "seen.tmp.npy").unlink()
    meta = {"coin": coin, "symbol": sym, "t0": t0, "end": END, "observed_seconds": int(n - 1 - miss.sum()),
            "missing_seconds": int(miss.sum()), "missing_seconds_by_year": {str(y): v for y, v in sorted(per_year.items())},
            "gaps_of_a_minute_or_more": len(gaps),
            "clock": "Native bar open plus one second; index0 is an unavailable boundary",
            "no_kline": "last close carried in price, high and low", "source": "data.binance.vision spot 1s klines"}
    (d / "meta.json").write_text(json.dumps(meta, indent=2))
    (d / "gaps.json").write_text(json.dumps(gaps, indent=1))
    return meta


def check(out: Path) -> None:
    for coin in COINS:
        rm = json.loads((RELEASED / coin / "meta.json").read_text())
        em = json.loads((out / coin / "meta.json").read_text())
        lo, hi = rm["t0"] + 1, min(rm["end"], em["end"])
        for k in FIELDS:
            r = np.load(RELEASED / coin / f"{k}.npy", mmap_mode="r")
            e = np.load(out / coin / f"{k}.npy", mmap_mode="r")
            worst, unequal = 0.0, 0
            for s in range(lo, hi, 10**7):
                t = min(hi, s + 10**7)
                a, b = np.array(r[s - rm["t0"]:t - rm["t0"]]), np.array(e[s - em["t0"]:t - em["t0"]])
                worst = max(worst, float(np.nanmax(np.abs(a - b))))
                unequal += int((a != b).sum())
            print(f"{coin} {k}: {hi - lo} seconds compared, {unequal} unequal, largest difference {worst}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--check", action="store_true", help="only compare with the released arrays")
    args = ap.parse_args()
    if not args.check:
        t0 = max(first_open(args.src, s) for s in COINS.values())
        print("t0", t0, datetime.fromtimestamp(t0, timezone.utc).isoformat(), flush=True)
        for coin in COINS:
            print(json.dumps(build(args.src, args.out, coin, t0)), flush=True)
    check(args.out)


if __name__ == "__main__":
    main()
