"""Pyth Pro Crypto.BTC/USD (feed 1), the fixed_rate@1000ms channel, one report per second, into one file per UTC day.

GET https://pyth.dourolabs.app/v1/fixed_rate@1000ms/price/range, a window of at most 60 s per request (inclusive ends),
authorised with the Pyth Pro API key: $PYTH_PRO_TOKEN, else ~/.config/pyth/token (chmod 600; never in the repository).
Days already on disk are skipped, so a run can be resumed.

Each day: data/pyth-pro/btcusd-1000ms/YYYY-MM-DD.npz with ts (publish time, Unix seconds), price, bid, ask, conf (USD)
and publishers. The finalist feed (data/extended/btcusd-feed-*.npz) used this channel from 2026-10-01 on.

usage: uv run python scripts/fetch_pyth_pro.py 2026-11-08 2026-12-06 [--threads 8]   # [first day, last day)
"""

import argparse
import datetime as dt
import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/pyth-pro/btcusd-1000ms"
URL = "https://pyth.dourolabs.app/v1/fixed_rate@1000ms/price/range"
FEED = 1  # Crypto.BTC/USD
UA = "yb-btc-sim-pyth-fetch/1.0"  # a client name of our own: Cloudflare refuses urllib's default (error 1010)


def token() -> str:
    t = os.environ.get("PYTH_PRO_TOKEN") or (Path.home() / ".config/pyth/token").read_text().strip()
    if not t:
        raise SystemExit("no Pyth Pro key: set PYTH_PRO_TOKEN or write ~/.config/pyth/token")
    return t


def minute(t0: int, key: str) -> list[dict]:
    """The reports in [t0, t0 + 59] s, retried with backoff on rate limits, server errors and timeouts."""
    q = f"{URL}?ids={FEED}&start_timestamp={t0 * 1_000_000}&end_timestamp={(t0 + 59) * 1_000_000}&limit=1000"
    for attempt in range(8):
        try:
            req = urllib.request.Request(q, headers={"Authorization": f"Bearer {key}", "User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.load(r)
            if d.get("next"):
                raise RuntimeError(f"{t0}: more than one page")
            return d["data"]
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise RuntimeError(f"{t0}: HTTP {e.code} {e.read()[:200]!r}") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(min(60, 2 ** attempt))
    raise RuntimeError(f"{t0}: gave up")


def day(d: dt.date, key: str, threads: int) -> Path:
    path = OUT / f"{d.isoformat()}.npz"
    if path.exists():
        return path
    t0 = int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.UTC).timestamp())
    with ThreadPoolExecutor(threads) as ex:
        rows = [x for chunk in ex.map(lambda m: minute(t0 + 60 * m, key), range(1440)) for x in chunk]
    rows = [x for x in rows if x.get("price") is not None and x["price_feed_id"] == FEED]
    ts = np.array([x["publish_time"] // 1_000_000 for x in rows], dtype=np.int64)
    if np.any(np.array([x["publish_time"] % 1_000_000 for x in rows]) != 0):
        raise RuntimeError(f"{d}: a publish time off the whole second")
    o = np.argsort(ts, kind="stable")
    ts, rows = ts[o], [rows[i] for i in o]
    keep = np.r_[True, np.diff(ts) > 0]
    scale = lambda k: np.array([float(x[k]) * 10.0 ** x["exponent"] if x.get(k) is not None else np.nan
                                for x in rows])[keep]
    tmp = path.with_suffix(".tmp.npz")
    np.savez(tmp, ts=ts[keep], price=scale("price"), bid=scale("best_bid_price"), ask=scale("best_ask_price"),
             conf=scale("confidence"), publishers=np.array([x.get("publisher_count") or 0 for x in rows])[keep])
    tmp.rename(path)
    return path


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("first", type=dt.date.fromisoformat)
    ap.add_argument("end", type=dt.date.fromisoformat, help="exclusive")
    ap.add_argument("--threads", type=int, default=8)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    key = token()
    d = args.first
    while d < args.end:
        t = time.time()
        z = np.load(day(d, key, args.threads))
        gaps = np.diff(z["ts"])
        print(f"{d}: {len(z['ts'])} reports, longest gap {gaps.max() if len(gaps) else 0} s, "
              f"{z['price'][0]:.2f} .. {z['price'][-1]:.2f}, {time.time() - t:.0f} s", flush=True)
        d += dt.timedelta(days=1)


if __name__ == "__main__":
    main()
