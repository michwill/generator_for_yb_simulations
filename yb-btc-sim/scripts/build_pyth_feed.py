"""The BTC/USD Pyth feed to 2026-12-05, all of it real Pyth Pro: the finalist reports to 2026-11-08 23:59:48 followed by
scripts/fetch_pyth_pro.py's fixed_rate@1000ms days.

The earlier file, data/extended/btcusd-feed-20250324-20261129.npz, carried a Binance-based stand-in after 2026-11-08
(the tape's price less 0.93 bp, scripts/build_extended_inputs.py) and ended at 2026-11-29 23:59:59. Past its end
synth/windows.py held the last price, so real-Pyth scans to 2026-12-05 saw the oracle frozen through the fall of
2026-12-03..05. This file replaces the stand-in with the real feed and runs to 2026-12-06 00:00 (exclusive).

The day that overlaps the finalist reports (2026-11-08) is compared second by second as a check.

Output: data/extended/btcusd-feed-20250324-20261205.npz (ts, Unix seconds; price, USD), the old file's format.

usage: uv run python scripts/build_pyth_feed.py
"""

import datetime as dt
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / "data/extended/btcusd-feed-20250324-20261129.npz"
DAYS = ROOT / "data/pyth-pro/btcusd-1000ms"
OUT = ROOT / "data/extended/btcusd-feed-20250324-20261205.npz"
FINALIST_END = 1794182388  # 2026-11-08 23:59:48 UTC, the finalist reports' last
END = 1796515200  # 2026-12-06 00:00 UTC, exclusive


def main() -> None:
    old = np.load(OLD)
    ts, price = old["ts"], old["price"]
    keep = ts <= FINALIST_END
    ts, price = ts[keep], price[keep]
    first = dt.date(2026, 11, 8)
    last = dt.datetime.fromtimestamp(END - 1, dt.UTC).date()
    nts, nprice = [], []
    d = first
    while d <= last:
        z = np.load(DAYS / f"{d.isoformat()}.npz")
        nts.append(z["ts"])
        nprice.append(z["price"])
        d += dt.timedelta(days=1)
    nts, nprice = np.concatenate(nts), np.concatenate(nprice)
    # the overlap: the finalist reports against the fetched ones on 2026-11-08
    lo = int(dt.datetime(2026, 11, 8, tzinfo=dt.UTC).timestamp())
    a = (ts >= lo)
    common, ia, ib = np.intersect1d(ts[a], nts, return_indices=True)
    diff = np.abs(np.log(nprice[ib] / price[a][ia])) * 1e4
    print(f"2026-11-08 overlap: {len(common)} common seconds of {a.sum()} finalist / {(nts < lo + 86400).sum()} fetched;"
          f" |diff| median {np.median(diff):.4f} bp, max {diff.max():.4f} bp, exact {np.mean(diff == 0) * 100:.1f}%")
    tail = (nts > FINALIST_END) & (nts < END)
    ts, price = np.concatenate([ts, nts[tail]]), np.concatenate([price, nprice[tail]])
    if np.any(np.diff(ts) <= 0) or not np.all(np.isfinite(price)) or np.any(price <= 0):
        raise SystemExit("the merged feed is not strictly increasing or has a bad price")
    g = np.diff(ts[ts > FINALIST_END - 1])
    print(f"appended {tail.sum()} reports from {dt.datetime.fromtimestamp(nts[tail][0], dt.UTC)} to "
          f"{dt.datetime.fromtimestamp(nts[tail][-1], dt.UTC)}; gaps > 1 s: {np.sum(g > 1)}, longest {g.max()} s")
    tmp = OUT.with_suffix(".tmp.npz")
    np.savez(tmp, ts=ts, price=price)
    tmp.rename(OUT)
    print(f"{OUT}: {len(ts)} reports, {dt.datetime.fromtimestamp(ts[0], dt.UTC)} .. "
          f"{dt.datetime.fromtimestamp(ts[-1], dt.UTC)}")


if __name__ == "__main__":
    main()
