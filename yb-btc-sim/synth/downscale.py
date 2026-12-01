"""Turn an hourly BTC log-price path into simulator inputs: a Pyth report every second and a 12 s Binance block tape.

An hourly generator decides each hour's return r_h and volatility sigma_h. What happens inside the hour comes from
real data, the 2025-03-24 .. 2026-11-09 Pyth BTC/USD reports and Binance block tape the historical runs use:

  bootstrap  pick a real hour j whose (ln RV_j, r_j / RV_j) is among the 20 nearest to (ln sigma_h, r_h / sigma_h)
             (RV = realised volatility from 1-minute Pyth returns), take its one-second Pyth path, scale it by
             s = sigma_h / RV_j, and add a straight line so the hour ends exactly at the generator's close:
                 pyth(3600 h + u) = L_h + s (P_j(u) - P_j(0)) + (L_{h+1} - L_h - s r_j) u / 3600
             The tape is that path plus the real Binance-minus-Pyth basis of the same seconds of hour j (unscaled;
             median 0.9 bp, sd 1 bp). Bursts, quiet stretches and the Pyth/Binance relationship within an hour are
             real; the hourly path, its volatility clustering and its tails are the generator's.
  bridge     a Gaussian random walk per second with variance sigma_h^2 / 3600, pinned to the hourly closes; the
             tape adds the real basis at the same time. A cruder reference.
  identity   the real feed and tape themselves (for the historical run through the same pipeline)

crvUSD is at par by default (crvusd_par=True): arb_price = the price at +1 s, the aggregator 1.0 and always fresh, so
BTC is the only moving input. With crvusd_par=False the crvUSD rate (arb_price = price at +1 s / q) and the aggregator
are the real tape's at the same row, exogenous to the BTC path. The volume columns are always the real tape's.

Times: the window starts at T0 = 2025-03-24 00:00 UTC and has H = 14280 hours; the feed has every second of it, the
tape the same 4,283,999 slots (T0 + 11 + 12 k) as the real one, so the session times of the historical configs apply.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import CURVE_FX_SIM  # noqa: E402

FXOPT = Path(os.environ.get("FXOPT", CURVE_FX_SIM / "curve-fx-optimization"))
MARKET = FXOPT / "data" / "market"
REAL_FEED = MARKET / "pyth/btcusd-20261109/reports-20250324-20261109.npz"
REAL_TAPE = MARKET / "binance/spot/blocks-20250324-d25-20261109/btc-d22-blocks-20250324-20261109.npz"

T0 = 1742774400  # 2025-03-24 00:00 UTC
H = 14280  # hours: T0 .. 2026-11-10 00:00 UTC
NSEC = H * 3600
P_START = 86082.5  # BTC at T0 (the templates' initial_price)
TAPE_PHASE = 11  # the tape's first slot is T0 + 11 s
K_NEIGHBOURS = 20


@dataclass
class RealHF:
    P: np.ndarray  # log Pyth BTC/USD per second, T0 .. T0 + NSEC (NSEC + 1 points, forward-filled)
    tape: dict  # the real tape's arrays
    basis: np.ndarray  # log tape price - log Pyth at the same second, (N, 5)
    q: np.ndarray  # crvUSD rate per slot: price[:, 1] / arb_price
    r1h: np.ndarray  # hourly log returns (H)
    rv1m: np.ndarray  # realised volatility per hour from 1-minute returns (H)

    @classmethod
    def load(cls) -> "RealHF":
        with np.load(REAL_FEED) as z:
            ts, pr = z["ts"], z["price"]
        idx = ts - T0
        keep = (idx >= 0) & (idx <= NSEC)
        P = np.full(NSEC + 1, np.nan)
        P[idx[keep]] = np.log(pr[keep])
        ok = ~np.isnan(P)
        fill = np.where(ok, np.arange(NSEC + 1), 0)
        np.maximum.accumulate(fill, out=fill)
        P = P[fill]
        with np.load(REAL_TAPE) as z:
            tape = {k: z[k] for k in z.files}
        assert int(tape["t0"]) == T0 + TAPE_PHASE and int(tape["block_s"]) == 12
        n = tape["price"].shape[0]
        sec = TAPE_PHASE + 12 * np.arange(n)[:, None] + np.arange(5)[None, :]
        basis = np.log(tape["price"]) - P[sec]
        q = tape["price"][:, 1] / tape["arb_price"]
        r1h = np.diff(P[::3600])
        r1m = np.diff(P[::60])
        rv1m = np.sqrt((r1m.reshape(H, 60) ** 2).sum(axis=1))
        return cls(P=P, tape=tape, basis=basis, q=q, r1h=r1h, rv1m=rv1m)

    def tree(self) -> tuple[cKDTree, np.ndarray]:
        f = np.column_stack([np.log(self.rv1m), self.r1h / self.rv1m])
        scale = f.std(axis=0)
        return cKDTree(f / scale), scale


def pick_hours(real: RealHF, tree, scale, logp: np.ndarray, sigma: np.ndarray, rng: np.random.Generator,
               exclude_within: int = 0) -> np.ndarray:
    """For each hour, a real hour among the K nearest in (ln vol, return / vol); never one within exclude_within hours."""
    r = np.diff(logp)
    f = np.column_stack([np.log(sigma), r / sigma]) / scale
    k = K_NEIGHBOURS + (2 * exclude_within + 1 if exclude_within else 0)
    _, nb = tree.query(f, k=k)
    if exclude_within:
        h = np.arange(len(r))[:, None]
        bad = np.abs(nb - h) <= exclude_within
        order = np.argsort(bad, axis=1, kind="stable")  # allowed first, nearest first
        nb = np.take_along_axis(nb, order, axis=1)[:, :K_NEIGHBOURS]
    else:
        nb = nb[:, :K_NEIGHBOURS]
    return nb[np.arange(len(r)), rng.integers(0, K_NEIGHBOURS, len(r))]


def downscale(real: RealHF, logp: np.ndarray, sigma: np.ndarray, method: str, rng: np.random.Generator,
              tree=None, exclude_within: int = 0) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Per-second log Pyth path (NSEC), tape prices (N, 5) and arb prices (N) for an hourly path of H + 1 log prices."""
    assert len(logp) == H + 1 and len(sigma) == H
    u = np.arange(3600) / 3600.0
    if method == "bootstrap":
        tree, scale = tree if tree is not None else real.tree()
        j = pick_hours(real, tree, scale, logp, sigma, rng, exclude_within)
        Ph = real.P[:NSEC].reshape(H, 3600)
        inc = Ph[j] - Ph[j, :1]
        rj = real.P[3600 * (j + 1)] - real.P[3600 * j]
        s = (sigma / real.rv1m[j])[:, None]
        inc *= s
        inc += logp[:-1, None] + (np.diff(logp)[:, None] - s * rj[:, None]) * u[None, :]
        S = inc.reshape(-1)
        del inc
    elif method == "identity":
        return real.P[:NSEC].copy(), real.tape["price"].copy(), real.tape["arb_price"].copy()
    elif method == "bridge":
        W = rng.standard_normal((H, 3600)) * (sigma[:, None] / 60.0)
        np.cumsum(W, axis=1, out=W)
        W -= W[:, :1]
        rj = W[:, -1] + rng.standard_normal(H) * sigma / 60.0
        W += logp[:-1, None] + (np.diff(logp) - rj)[:, None] * u[None, :]
        S = W.reshape(-1)
        j = np.arange(H)
    else:
        raise ValueError(method)

    n = real.basis.shape[0]
    k = np.arange(n)
    hour, slot = k // 300, k % 300
    kj = np.minimum(300 * j[hour] + slot, n - 1)  # the same slot of the chosen real hour
    sec = TAPE_PHASE + 12 * k[:, None] + np.arange(5)[None, :]
    tape_log = S[np.minimum(sec, NSEC - 1)] + real.basis[kj]
    price = np.exp(tape_log)
    arb = price[:, 1] / real.q
    return S, price, arb


def write_inputs(real: RealHF, S: np.ndarray, price: np.ndarray, arb: np.ndarray, out_dir: Path,
                 crvusd_par: bool = True) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    tape_path, feed_path = out_dir / "tape.npz", out_dir / "feed.npz"
    t = real.tape
    crv = {"arb_price": arb, "oracle_live": t["oracle_live"], "oracle_cached": t["oracle_cached"],
           "oracle_cached_ts": t["oracle_cached_ts"]}
    if crvusd_par:
        n = price.shape[0]
        crv = {"arb_price": price[:, 1].copy(), "oracle_live": np.ones(n), "oracle_cached": np.ones(n),
               "oracle_cached_ts": (int(t["t0"]) + 12 * np.arange(n)).astype(np.float64)}
    np.savez(tape_path, format_version=t["format_version"], t0=t["t0"], block_s=t["block_s"],
             price_offsets_s=t["price_offsets_s"], volume_offsets_s=t["volume_offsets_s"], price=price,
             volume=t["volume"], oracle_rule=t["oracle_rule"], **crv)
    np.savez(feed_path, ts=np.arange(T0, T0 + NSEC, dtype=np.int64), price=np.exp(S))
    return tape_path, feed_path
