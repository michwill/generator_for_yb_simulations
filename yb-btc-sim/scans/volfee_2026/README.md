# A base fee that follows volatility, cbBTC: Generator A, F4 and the real tape

`policies/vol_lean.hpp` is `report_lean` with a base fee that moves with volatility; everything else is live, the
capture included. Its volatility is an exponentially weighted variance of the oracle report's log returns, updated at
each delivered report. The base fee is

```
base = clamp(30 bp * (short / ref)^(e / 2), base_min_fee, base_max_fee)
```

where `short` is that variance at the volatility half-life. Elasticity e = 0 is `report_lean` bit for bit (checked on
three real windows and on every grid's live column).

| grid | reference | elasticity | half-life | what it tests |
| --- | --- | --- | --- | --- |
| `volfee` | 50%/yr, fixed | 0.5 .. 2 | 1 h .. 7 d | the fee follows volatility, including the level |
| `volfeen` | its own 30-day level | 0.5 .. 2 | 1 h .. 7 d | fee-neutral: only the timing changes |
| `volfeei`, `volfeeni` | as above | −0.5 .. −2 | 1 h .. 7 d | the inverse: higher when calm, lower when volatile |
| `volup` | its own 30-day level | 0.5 .. 3 | 15 min .. 24 h | the fee only rises after a spike, never below 30 bp |

Notes on the grids:
- `volfee`, `volfeen`, `volfeei` and `volfeeni` clamp between 5 and 150 bp. Their e = ±0.01 column is a control: the
  arbitrageur's sizing floor drops to 5 bp while the fee stays at about 30 bp. On Generator A it averages −0.1 to −0.45
  pp.
- `volup` clamps between 30 and 150 bp. Its arbitrageur floor is live's, so it needs no control.

The sources are the same as `scans/lagfee_2026`:
- Generator A: 22 × 50 paths of 112 days plus the 22 real windows (`scans/gena_112d`);
- F4: 500 paths plus the real tape, over 2026 and 2025–26, to 2026-12-05 (here).

`compare.py` puts each against live, static fees and reserves on the same paths; the output is in
`results/compare-*.txt`.

## Results

Changes against live are in pp, annualised over each source's window. The mean is over cells with |e| ≥ 0.5, using
`yb_apy_trd_adj` at 20%.

**1. A fee that rises with volatility is worse than live everywhere.**

| `volfee` / `volfeen`, mean change | Generator A | F4 2026 | F4 2025–26 |
| --- | --- | --- | --- |
| range over cells | −1.3 .. −0.1 | −1.4 .. +0.02 | −2.2 .. −0.2 |
| share of cells above 0 | 0% | 0–4% | 0% |

- The worst 10% is mostly worse too (F4 2025–26: −0.5 to −7.5).
- The harm grows with the path's volatility.
- No freeze is prevented.
- The only positive medians are on F4 2026 at a fixed reference and low elasticity (+0.05 to +0.17). That is a lower
  average fee in a calmer year, not timing.

**2. A fee that only rises after a spike (`volup`) lowers APR on every source.**

| `volup` | Generator A | F4 2026 | F4 2025–26 |
| --- | --- | --- | --- |
| plain `yb_apy`, median | −0.2 .. −2.9 | −0.2 .. −2.7 | −0.2 .. −3.0 |
| share of paths better | 6–33% | 2–17% | 1–18% |
| real tapes | −0.0 .. −2.7 | −1.6 .. +0.3 | −3.4 .. −0.4 |

- The pool's own LP return (virtual price) also falls, −0.2 to −0.3 at 1 h / e 1.
- The worst 10% improves at a median cost, much as with a static fee.
- No cell beats live on both the median and the worst 10% under any metric.

Why: with capture at 87.5%, an arbitrageur facing an edge E pays about `0.875 E + 0.125 base`. The pool already takes
most of every large move. Raising the base adds only 12.5% of the increase per trade, while it widens the band inside
which nobody trades. That band is where the chop after a spike earns, through back-and-forth round trips.

**3. The inverse is the only variant with gains** (`volfeei` / `volfeeni`: higher when calm). It works as insurance
cheaper than a static fee.

| best cells | median | worst 10% | mean |
| --- | --- | --- | --- |
| Generator A, 72 h, e −1 .. −2 | −0.04 .. +0.08 | +0.5 .. +1.8 | +0.26 .. +0.30 |
| F4 2026, 12 h, e −0.5 | −0.34 .. −0.09 | +1.6 .. +2.0 | +0.08 .. +0.24 |
| F4 2025–26, 4–12 h, e −0.5 .. −1 | −0.32 .. −0.13 | +1.3 .. +1.9 | +0.08 .. +0.29 |

- Under end-marked the means rise to +0.3 .. +1.0.
- One cell beats live on both the median and the worst 10% with both 5% bounds above zero: Generator A fee-neutral,
  72 h / e −1.5, end-marked. It gains +0.10 median, +2.6 worst 10% and +0.74 mean, and the real windows +6.0 (10 of 22
  better).
- For comparison, a static 42.4 bp costs −1.1 median for +3.1 worst 10% on Generator A.
- This fits the freeze finding: what protects the pool is a higher fee before the trend, in calm periods. Long
  half-lives (12–72 h) work best.

## The real trades: YB-WETH 2026 pool, 3–4 December 2026

These are the pool's `TokenExchange` logs for 0x656341Ef90b622c6634e0573772FfB7f3669b9f3 (coin 0 crvUSD, coin 1 WETH),
fetched from a public RPC: 502 swaps, $30.1M of volume, $375k of fees (124.7 bp volume-weighted). Its base fee is
60 bp.

- **Arbitrage pays exactly the base.** The two largest arbitrage bots did 57% of the volume at a median 60 bp: they
  trade as soon as the edge clears the base, so the capture rarely engages.
- **The spike's revenue came at the 2% cap.** On Friday 21:00–24:00 UTC, ETH fell 15% (1,532 → 1,306). In those hours
  62 trades paid 2%: $9.3M of volume and $208k of fees, 55% of the two days' income in three hours.
  - The pool quoted 2–6% below its `price_scale`.
  - The fee formula caps at the 2% fallback once the edge passes about 2.2%, and the base does not matter for capped
    trades.
  - From the swaps alone, capped arbitrage cannot be told apart from trades without a fresh report: both pay 2%.
- **Outside the spike,** arbitrage earned $166k at about 60 bp. Its direction reversals were small: a median 40 bp
  apart, and 92% within 120 bp. A doubled base would have blocked most of those round trips.

On the real trades, then, the temporary revenue boost in a spike already happens, through the capture and the 2% cap.
A higher base fee would not have changed the capped trades. Around the spike it would mainly have blocked marginal
arbitrage.

Scripts and data are in `onchain/`:
- `fetch_logs.py`: dRPC's free tier, 100-block ranges, cached per chunk;
- `keccak.py`: event topics;
- `analyze.py`;
- `weth-pool-swaps-20261203-04.json`: the decoded swaps.

## Running it

```sh
SCAN_END=1205 SCAN_GRID=<grid> [SCAN_WINDOW=2025-26] .venv/bin/python scans/volfee_2026/run_scan.py --ids 0-500 --dispatch <hosts> --procs 4 --workers 8
.venv/bin/python scans/gena_112d/run_scan.py --grids volfee,volfeen,volfeei,volfeeni,volup --ids all --dispatch <hosts> ...
SCAN_END=1205 SCAN_GRID=<grid> [SCAN_WINDOW=2025-26] uv run python scans/volfee_2026/collect.py
uv run python scans/gena_112d/collect.py volfee volfeen volfeei volfeeni volup
uv run python scans/volfee_2026/compare.py [--metric trd_adj|end|market|apy] [--grids ...]
```
