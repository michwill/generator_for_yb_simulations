"""Extend the BTC finalist inputs (to 2026-11-08 23:59:48) through 2026-11-29 with Binance one-second klines.

The finalist tape was built from Binance trades and the feed is Pyth Pro BTC/USD (which needs an access token). For
2026-11-09 .. 2026-11-29 (the BTC drop from $75k to $55-60k), both are rebuilt from Binance's public one-second klines
(data.binance.vision, checksums verified when downloaded), as close to the finalist recipe as klines allow:

  tape   price[k, o] = BTCUSDT close of second (B_k + o - 1), i.e. the last trade strictly before B_k + o, times the
         60 s trailing mean of 1 / USDCUSDT close (BTC in USDC); volume[k, o] = BTCUSDT base volume in [B + o - 12,
         B + o); arb_price = price[:, 1] / q
  crvUSD the YieldBasis crvUSD aggregator (0x1867...4E62) read on chain every 300 blocks: price() as oracle_live and
         as q (the Curve crvUSD/USDC rate it tracks; at 2026-11-09 they agree to ~2e-4), last_price() as oracle_cached
         with the sample's block time
  feed   a Pyth-like report every second: the tape's price at that second divided by exp(0.93 bp), the median
         Binance-minus-Pyth basis over the finalist window (sd 0.95 bp; lag 0 is the best-correlated)
  WBTC   the WBTC/BTC factor and the Curve 0x839d rate are held at their last values (the policy caps the basis at 1%)

Outputs in data/extended/: btc-tape-20250324-20261129.npz, wbtc-tape-20250324-20261129.npz,
btcusd-feed-20250324-20261129.npz, wbtc-feed-20250324-20261129.npz (the finalist arrays followed by the extension).

usage: uv run python scripts/build_extended_inputs.py
"""

import csv
import io
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
MARKET = ROOT / "curve-fx-sim/curve-fx-optimization/data/market"
TAPES = MARKET / "binance/spot/blocks-20250324-d25-20261109"
KLINES = ROOT / "data/binance-1s"
AGG = ROOT / "data/crvusd-aggregator-202611.csv"
OUT = ROOT / "data/extended"
EXT_START = 1794182400  # 2026-11-09 00:00 UTC (the finalist tape ends at 2026-11-08 23:59:48)
EXT_END = 1795996800  # 2026-11-30 00:00 UTC (exclusive)
BASIS = 0.93e-4


def klines(symbol: str) -> tuple[np.ndarray, np.ndarray]:
    """Close and base volume per second over [EXT_START - 120, EXT_END), close forward-filled (NaN before the first)."""
    lo = EXT_START - 120
    close = np.full(EXT_END - lo, np.nan)
    vol = np.zeros(EXT_END - lo)
    for f in sorted(KLINES.glob(f"{symbol}-1s-2026-11-*.zip")):
        with zipfile.ZipFile(f) as z:
            data = np.loadtxt(io.TextIOWrapper(z.open(z.namelist()[0])), delimiter=",", usecols=(0, 4, 5))
        s = (data[:, 0] // 1_000_000).astype(np.int64) - lo
        keep = (s >= 0) & (s < len(close))
        close[s[keep]], vol[s[keep]] = data[keep, 1], data[keep, 2]
    ok = ~np.isnan(close)
    fill = np.where(ok, np.arange(len(close)), 0)
    np.maximum.accumulate(fill, out=fill)
    close = np.where(np.maximum.accumulate(ok), close[fill], np.nan)
    return close, vol


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    lo = EXT_START - 120
    btc, btc_vol = klines("BTCUSDT")
    usdc, _ = klines("USDCUSDT")
    inv = 1.0 / usdc
    csum = np.concatenate([[0.0], np.nancumsum(inv)])
    cnt = np.concatenate([[0], np.cumsum(~np.isnan(inv))])
    factor = np.full(len(inv), np.nan)
    n60 = cnt[61:] - cnt[1:-60]
    with np.errstate(invalid="ignore", divide="ignore"):  # mean of 1 / USDCUSDT over the trailing 60 s, ending at s
        factor[60:] = np.where(n60 > 0, (csum[61:] - csum[1:-60]) / n60, np.nan)
    usd = btc * factor  # BTC in USDC: the last trade in second s, times the 60 s USDC factor
    vcum = np.concatenate([[0.0], np.cumsum(btc_vol)])

    rows = np.loadtxt(AGG, delimiter=",", skiprows=1, dtype=np.float64)
    agg_ts, agg_price, agg_last = rows[:, 1], rows[:, 2] / 1e18, rows[:, 3] / 1e18

    for name in ("btc", "wbtc"):
        with np.load(TAPES / f"{name}-d22-blocks-20250324-20261109.npz") as z:
            tape = {k: z[k] for k in z.files}
        t0, n0 = int(tape["t0"]), tape["price"].shape[0]
        k = np.arange(n0, (EXT_END - 5 - t0) // 12 + 1)
        B = t0 + 12 * k
        sec = B[:, None] + np.arange(5)[None, :] - 1 - lo  # last trade strictly before B + o
        price = usd[sec]
        if np.isnan(price).any():  # the first slot straddles the junction: carry the finalist tape's last price
            price = np.where(np.isnan(price), tape["price"][-1, -1], price)
        vend = B[:, None] + np.arange(3)[None, :] - lo
        volume = vcum[vend] - vcum[vend - 12]
        wf = 1.0
        if name == "wbtc":
            with np.load(MARKET / "primitives-d25-20250324-20261109/wbtc-factor.npz") as z:
                wf = float(z["factor"][-1])
            price = price * wf
        i = np.clip(np.searchsorted(agg_ts, B, side="right") - 1, 0, len(agg_ts) - 1)
        q = np.interp(B, agg_ts, agg_price)
        ext = {
            "price": price, "volume": volume, "arb_price": price[:, 1] / q,
            "oracle_live": q, "oracle_cached": agg_last[i], "oracle_cached_ts": agg_ts[i],
        }
        merged = dict(tape)
        for key, arr in ext.items():
            merged[key] = np.concatenate([tape[key], arr.astype(tape[key].dtype)])
        np.savez(OUT / f"{name}-tape-20250324-20261129.npz", **merged)
        print(f"{name} tape: {n0} + {len(k)} slots, last slot {B[-1]} ({(B[-1] - EXT_START) / 86400:.2f} days in), "
              f"BTC {price[0, 1]:.0f} -> {price[-1, 1]:.0f}" + (f", WBTC factor {wf:.5f}" if name == "wbtc" else ""))

    s = np.arange(EXT_START, EXT_END)
    pyth = usd[s - lo] / np.exp(BASIS)
    assert not np.isnan(pyth).any()
    with np.load(MARKET / "pyth/btcusd-20261109/reports-20250324-20261109.npz") as z:
        np.savez(OUT / "btcusd-feed-20250324-20261129.npz", ts=np.concatenate([z["ts"], s]),
                 price=np.concatenate([z["price"], pyth]))
    with np.load(MARKET / "pyth/derived-wbtc-20261113/curve-exact-full/c839d/reports.npz") as z:
        rt = np.arange(z["rate_ts"][-1] + 12, EXT_END + 12, 12, dtype=np.float64)
        np.savez(OUT / "wbtc-feed-20250324-20261129.npz", ts=np.concatenate([z["ts"], s]),
                 price=np.concatenate([z["price"], pyth]), rate_ts=np.concatenate([z["rate_ts"], rt]),
                 rate=np.concatenate([z["rate"], np.full(len(rt), z["rate"][-1])]), bank_period_s=z["bank_period_s"])
    print(f"feeds: + {len(s)} seconds, Pyth-like BTC/USD {pyth[0]:.0f} -> {pyth[-1]:.0f}")


if __name__ == "__main__":
    main()
