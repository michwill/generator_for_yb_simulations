"""Real and generated BTC over long windows, as simulator inputs, from Binance one-second klines (crvUSD = 1).

A window is [T0, T0 + H hours). Its real series is L(s) = ln of the last BTCUSDT trade strictly before T0 + s (the
close of the previous second's kline), s = 0 .. NSEC. From any such series S (real or generated):
  feed   a report every second: exp(S(s)), s < NSEC (the Pyth stand-in: Binance and Pyth agree to ~1 bp, lag 0)
  tape   slots B_k = T0 + 11 + 12 k: price[k, o] = exp(S(11 + 12 k + o)), o = 0..4; arb_price = price[:, 1]
         (crvUSD = 1); the aggregator 1.0 and fresh; volume 1 (the harness carries it, the arbitrage does not use it)
  pool   the cbBTC template at the window's opening price, the same $69.6M (34.8M crvUSD + its worth in BTC)
Generated paths take the window's own hours as sub-hour texture (downscale.py's bootstrap, basis 0).
An oracle feed other than the tape's series (write_inputs(oracle=)): the real Pyth feed (pyth_log), or a synthetic Pyth
oracle (pyth_filter): the series as Pyth's aggregation follows it, with no noise added.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/klines-cache/btcusdt-1s-close.f64"
E0, E1 = 1730419200, 1796500800  # the cache: 2024-11-01 .. 2026-12-05 20:00 (earlier: to 2026-12-04 14:00, 2026-11-30)
# SCAN_KLINES: a directory of generator_a/extended/build_native.py arrays (on the cluster ~/data/gena-native-ext,
# 2017-08-17 .. 2026-12-10) read in place of the cache; there btc/price.npy[i] is the close of the kline opening at
# t0 + i - 1, so it is the cache's layout from E0 = t0 - 1. Equal to the cache where both have data.
KLINES = os.environ.get("SCAN_KLINES", "")


def klines() -> tuple[np.ndarray, int, int]:
    """(closes, E0, E1): closes[j] is the close of the kline of second E0 + j, j < E1 - E0."""
    if not KLINES:
        return np.memmap(CACHE, mode="r", dtype=np.float64, shape=(E1 - E0,)), E0, E1
    root = Path(KLINES).expanduser()
    meta = json.loads((root / "btc" / "meta.json").read_text())
    return np.load(root / "btc" / "price.npy", mmap_mode="r"), meta["t0"] - 1, meta["end"] - 1
TEMPLATE = ROOT / "curve-fx-sim/curve-fx-optimization/configs/templates/btcusd-yb-wbtc-live-20250324.json"
POOL_USD = 34_819_959.0  # crvUSD side of the template's initial liquidity
K_NEIGHBOURS = 20


@dataclass
class Window:
    name: str
    T0: int
    H: int

    @property
    def nsec(self) -> int:
        return self.H * 3600

    @property
    def n_slots(self) -> int:
        return (self.nsec - 16) // 12 + 1  # B_k + 4 < T0 + NSEC

    def end_time(self) -> int:
        return self.T0 + 11 + 12 * (self.n_slots - 1) + 1


@dataclass
class Library:
    win: Window
    L: np.ndarray  # NSEC + 1 log prices
    r1h: np.ndarray
    rv1m: np.ndarray
    tree: cKDTree
    scale: np.ndarray

    @classmethod
    def load(cls, win: Window) -> "Library":
        close, e0, e1 = klines()
        a = win.T0 - 1 - e0
        assert 0 < a and a + win.nsec + 1 <= e1 - e0, f"{win.name}: outside the klines (SCAN_KLINES for other dates)"
        L = np.log(np.asarray(close[a:a + win.nsec + 1]))
        assert not np.isnan(L).any(), f"{win.name}: missing klines"
        r1h = np.diff(L[::3600])
        r1m = np.diff(L[::60])
        rv1m = np.sqrt((r1m.reshape(win.H, 60) ** 2).sum(axis=1))
        rv1m = np.maximum(rv1m, 1e-5)  # a few frozen hours in 2018-19 (exchange halts)
        f = np.column_stack([np.log(rv1m), r1h / rv1m])
        scale = f.std(axis=0)
        return cls(win, L, r1h, rv1m, cKDTree(f / scale), scale)


def downscale(lib: Library, logp: np.ndarray, sigma: np.ndarray, rng: np.random.Generator,
              exclude_within: int = 0, return_choice: bool = False):
    """Per-second log path (NSEC + 1) for an hourly path (H + 1 log prices, H sigmas): each hour takes the second-by-
    second shape of one of the 20 real hours of the window nearest in (ln vol, return / vol), scaled to sigma and
    pinned to the hourly closes."""
    H = lib.win.H
    r = np.diff(logp)
    f = np.column_stack([np.log(sigma), r / sigma]) / lib.scale
    k = K_NEIGHBOURS + (2 * exclude_within + 1 if exclude_within else 0)
    _, nb = lib.tree.query(f, k=k)
    if exclude_within:
        bad = np.abs(nb - np.arange(H)[:, None]) <= exclude_within
        nb = np.take_along_axis(nb, np.argsort(bad, axis=1, kind="stable"), axis=1)
    j = nb[np.arange(H), rng.integers(0, K_NEIGHBOURS, H)]
    Ph = lib.L[:lib.win.nsec].reshape(H, 3600)
    inc = Ph[j] - Ph[j, :1]
    rj = lib.L[3600 * (j + 1)] - lib.L[3600 * j]
    s = (sigma / lib.rv1m[j])[:, None]
    inc *= s
    u = np.arange(3600) / 3600.0
    inc += logp[:-1, None] + (r[:, None] - s * rj[:, None]) * u[None, :]
    out = np.concatenate([inc.reshape(-1), logp[-1:]])
    return (out, j, s[:, 0]) if return_choice else out  # the real hour each hour took its texture from, and its scale


# ---------------------------------------------------------------- the Pyth oracle
# Pyth Pro BTC/USD per second, all real (scripts/build_pyth_feed.py): the finalist reports to 2026-11-08 23:59:48, then
# the fixed_rate@1000ms channel fetched by scripts/fetch_pyth_pro.py to 2026-12-05 23:59:59. The earlier
# btcusd-feed-20250324-20261129.npz had a Binance-based stand-in after 2026-11-08 and ended at 2026-11-29.
PYTH_FEED = ROOT / "data/extended/btcusd-feed-20250324-20261205.npz"
# Pyth's 1 s return on Binance's (BTCUSDT, the last trade before each second) at t - k, k = -2 .. 5, least squares over
# 2026-01-01 .. 2026-11-08 (R2 0.81; what is left, sd 0.27 bp against Pyth's 0.62 bp, reverts within seconds:
# autocorrelation -0.34); normalised to sum 1 so the filtered series keeps the level. Pyth is a cross-venue aggregate:
# mostly Binance's second, a little of the one before, and a trace of the next two (venues that move first).
PYTH_LAGS = np.arange(-2, 6)
PYTH_WEIGHTS = np.array([0.010, 0.024, 0.842, 0.110, -0.003, -0.001, -0.001, -0.001])
PYTH_WEIGHTS = PYTH_WEIGHTS / PYTH_WEIGHTS.sum()


def pyth_filter(S: np.ndarray) -> np.ndarray:
    """A synthetic Pyth oracle for the per-second log series S: its increments through PYTH_WEIGHTS (leads and lags past
    the ends taken as zero increments), cumulated from S[0]. Deterministic: how Pyth's aggregation follows the price,
    without its residual cross-venue noise or the USD-vs-USDT level."""
    d = np.diff(S)
    out = np.zeros_like(d)
    for k, w in zip(PYTH_LAGS, PYTH_WEIGHTS):
        if k >= 0:
            out[k:] += w * d[:len(d) - k]
        else:
            out[:k] += w * d[-k:]
    return np.concatenate([S[:1], S[0] + np.cumsum(out)])


def pyth_log(t0: int, nsec: int) -> np.ndarray:
    """ln of the feed's latest price at each second t0 .. t0 + nsec - 1 (NaN before the feed starts): the real Pyth
    Pro feed (PYTH_FEED)."""
    f = np.load(PYTH_FEED)
    ts, price = f["ts"], f["price"]
    if t0 + nsec - 1 > ts[-1]:  # past the file the last report would be held: a frozen oracle (it was, to 2026-12-05)
        raise SystemExit(f"pyth_log: the window runs to {t0 + nsec - 1}, past {PYTH_FEED.name}'s last report at "
                         f"{int(ts[-1])}; extend the feed first")
    i = np.searchsorted(ts, np.arange(t0, t0 + nsec), side="right") - 1
    out = np.log(price[np.maximum(i, 0)])
    out[i < 0] = np.nan
    return out


def write_inputs(win: Window, S: np.ndarray, out: Path, oracle: np.ndarray | None = None) -> tuple[Path, Path, Path]:
    """The tape (12 s slots) from S; the feed from oracle when given (an oracle other than the tape's series), else
    from S."""
    out.mkdir(parents=True, exist_ok=True)
    n = win.n_slots
    sec = 11 + 12 * np.arange(n)[:, None] + np.arange(5)[None, :]
    price = np.exp(S[sec])
    B = (win.T0 + 11 + 12 * np.arange(n)).astype(np.float64)
    tape, feed, template = out / "tape.npz", out / "feed.npz", out / "template.json"
    np.savez(tape, format_version=np.uint32(1), t0=np.int64(win.T0 + 11), block_s=np.int64(12),
             price_offsets_s=np.arange(5, dtype=np.int64), volume_offsets_s=np.arange(3, dtype=np.int64),
             price=price, volume=np.ones((n, 3)), arb_price=price[:, 1].copy(), oracle_live=np.ones(n),
             oracle_cached=np.ones(n), oracle_cached_ts=B, oracle_rule=np.array([14400.0, 14400.0, 0.002]))
    np.savez(feed, ts=np.arange(win.T0, win.T0 + win.nsec, dtype=np.int64),
             price=np.exp((S if oracle is None else oracle)[:win.nsec]))
    p0 = float(np.exp(S[0]))
    t = json.loads(TEMPLATE.read_text())
    pool = t["pools"][0]
    pool["tag"] = f"btcusd_yb_cbbtc_{win.name}"
    pool["pool"]["initial_price"] = str(int(round(p0 * 1e18)))
    pool["pool"]["initial_liquidity"] = [str(int(POOL_USD * 1e18)), str(int(round(POOL_USD / p0 * 1e18)))]
    pool["pool"]["start_timestamp"] = str(win.T0 - 5)
    template.write_text(json.dumps(t, indent=2))
    return tape, feed, template


def config_for(win: Window, tape: Path, feed: Path, template: Path, run_id: str) -> str:
    text = (ROOT / "sim/cbbtc-live-pyth.toml").read_text().replace('"../curve-fx-sim/', f'"{ROOT}/curve-fx-sim/')
    out = []
    for line in text.splitlines():
        key = line.split("=")[0].strip()
        line = {"block_tape": f'block_tape = "{tape}"', "price_feed": f'price_feed = "{feed}"',
                "template": f'template = "{template}"', "start_time": f"start_time = {win.T0}",
                "end_time": f"end_time = {win.end_time()}"}.get(key, line)
        if key == "id" and "live-pyth" in line:
            line = f'id = "{run_id}"'
        out.append(line)
    return "\n".join(out) + "\n"
