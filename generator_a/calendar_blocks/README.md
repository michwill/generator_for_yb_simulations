# Joint BTC/ETH calendar blocks

With the default **before-start** donors, mean five-minute BTC/ETH correlation
is 0.814 against real 0.831. The corresponding outside-window comparison gives
0.8298 against 0.8303. Narrow-band outside-start shares are:

| Measure | Before-start: generated / real | Outside-window: generated / real |
|---|---|---|
| BTC narrow-band outside-start share | 38.8% / 33.8% | 35.9% / 35.9% |
| ETH narrow-band outside-start share | 50.3% / 48.4% | 47.4% / 48.1% |

Before-start BTC variance is about 1.38 times real (recomputed RV12 ratio 1.368).
ETH-minus-BTC month-scale memory is weak: the measured memory ratio is 9.2
against real 17.2. These exploratory historical measurements use different
comparison samples; definitions and sample scopes are in the
[generator summary](/home/george/defi/gen/generator-a-against-component-law-summary.md) and
[descriptive comparison](/home/george/defi/gen/generator-descriptive-comparison.md). Fidelity
numbers for rolling windows come from before-start and outside-window donors.
The research comparison used full-history donors only for the full record.

The generator assembles joint one-second Binance spot BTC/ETH blocks aligned
on the New York clock, splices US exceptional sessions, matches the market
state before each join, and removes the allowed donor history's mean log drift.
Both assets always come from the same real interval.

1. Admit whole donor blocks and their preceding 30-day states under the requested
   donor rule. Fit five state-coordinate standard deviations on eligible weekly
   phases and exceptional sessions.
2. Schedule local calendar weeks, of 167/168/169 elapsed hours around daylight
   saving changes. Splice exceptional sessions from 16:00 on the preceding
   regular day through 16:00 on the following regular day. Prefer a complete
   matching episode, relax weekday if necessary, then use the fewest matching
   session pieces.
3. At each join, compare candidates to the preceding generated state. The state
   uses 12-second sampled closes over 30 days, ending 12 seconds before entry:
   common daily log variance, daily-versus-month variance, ETH/BTC weekly
   variance ratio, and common and relative signed daily moves standardized by
   the preceding day's volatility. Draw with a Gaussian kernel of bandwidth
   1.0 in standardized root-mean-square distance. On ordinary blocks, take an
   eligible natural continuation with probability 0.75; otherwise use the draw.
4. Subtract each block's duration times the donor-history mean return, distributing
   the correction over that asset's nonzero-return seconds. Preserve all zero
   seconds and the donor's log high/close and low/close offsets. Reconstruct prices
   and use the adjusted generated history at subsequent joins.

## Interface and supported starts

```python
from calendar_blocks import generate, JointPath

path = generate('2026-01-05', days=28, seed=0, donors='before-start')
path.check()
path.save('path.npz')
restored = JointPath.load('path.npz')
print(restored.close.shape)  # (2419201, 2), columns BTC then ETH
```

`generate(start, days, seed, donors='before-start', source=None)` is the single
generation entry point. `start` accepts an ISO string, a UTC datetime or integer
UTC seconds. Naive strings/datetimes mean UTC. Fractional seconds and non-UTC
offsets are rejected. `seed` is a nonnegative integer; identical arguments and
unchanged source arrays give bitwise identical paths in the same NumPy environment.

For the default source, these are **all** supported ordinary starts. Every date
in the table means Monday 00:00 UTC; ranges include both endpoints.

| Donors | Days | Supported Mondays |
|---|---:|---|
| `before-start` | 28 | 2024-03-11 through 2024-06-03; 2024-07-08 through 2024-09-30; 2024-11-04 through 2026-09-28 (126 starts) |
| `before-start` | 112 | 2024-03-11; 2024-07-08; 2024-11-04 through 2026-07-06 (90 starts) |
| `outside-window` | 28 | 2024-02-05 through 2026-09-28 (139 starts) |
| `outside-window` | 112 | 2024-02-05 through 2026-07-06 (127 starts) |
| `full-history` | 28 | 2024-02-05 through 2026-09-28 (139 starts) |
| `full-history` | 112 | 2024-02-05 through 2026-07-06 (127 starts) |

Ordinary starts need 30 days plus 12 seconds of real prior state. Before-start
also needs enough *eligible* prior history for every scheduled block/session.
Among otherwise valid Mondays, the 2024 failures are:

- 28 days: 2024-02-05 through 2024-03-04; 2024-06-10 through 2024-07-01;
  2024-10-07 through 2024-10-28 (13 starts).
- 112 days: 2024-02-05 through 2024-03-04; 2024-03-18 through 2024-07-01;
  2024-07-15 through 2024-10-28 (37 starts).

Early supported starts still have small pools: the seven scheduled blocks for
2024-03-11, 28 days, before-start have 3, 3, 3, 6, 1, 4 and 2 eligible donors.
The first three weekly blocks draw from the same three source weeks; across
all seven blocks/pieces there are 16 distinct candidate starts in six source
weeks. Shorter source histories can shrink these supported sets. Missing donors raise an error naming the block/session.
The generated calendar must finish strictly before the supported history end.

| `donors` | Real history admitted, including candidate states and unused tails | Use |
|---|---|---|
| `before-start` | Completed strictly before `start` | Scenarios conditioned on the real starting state; historical forecasting comparisons |
| `outside-window` | Excludes the path window and 28 days either side; a donor may start exactly at the right boundary | Retrospective fidelity comparisons; no forecasting claim |
| `full-history` | All permitted history completing before `source.permitted_end` minus two seconds | In-sample scenario generation using the window's own history; no forecasting or out-of-sample claim |

Full-history on ordinary Mondays is an extension for downstream scenario
generation. Its frozen tests establish reproducibility, while the fidelity
numbers above describe the other two donor rules. Because full-history resamples
the window's own history, it supports no out-of-sample validation claim.

The real starting close at `start` and the preceding real state initialize
ordinary paths under every rule. They are separately labelled initialization
inputs, outside the donor restriction. A before-start path therefore records
`latest_real_time_used=start` while its fitted/donor inputs finish before `start`.

There is one additional supported calendar: `generate('2024-01-02', 1033, seed,
'full-history')`. It uses real prices and prior state at **5 February 2024**,
on a synthetic calendar beginning **2 January 2024**. Lineage records both dates;
it is an in-sample full-record scenario. Full-history drift ends three seconds
before the exclusive source boundary: one second for exclusivity plus the
fixed two-second lag. Complete donor endpoints obey the same lag; their hourly
grid means this two-second margin removes no additional donor candidates at
the default midnight boundary.

```sh
/home/george/defi/envs/analysis/.venv/bin/python -m calendar_blocks \
  --start 2026-01-05 --days 28 --seed 0 --donors before-start --out path.npz
```

## Path, audit and storage

`JointPath.timestamps` covers the completed starting second through the last
generated second, inclusive. `close`, `high`, `low` have shape
`(days * 86400 + 1, 2)`, in USDT, with BTC then ETH columns.
`starting_prices` contains the exact two real initialization closes.
`close[0]` is `exp(log(starting_prices))`, preserving bitwise equivalence and
lossless reconstruction. Log/exp rounding need not stay within one unit in the
last place (ulp): at 2026-01-05 both assets differ by **5 ulps** in the frozen
environment (relative errors about $7.9\times10^{-16}$ and $7.2\times10^{-16}$).
The starting high and low equal this reconstructed starting close.
`log_returns` has one row per subsequent second. `high_offset` and `low_offset`
store log high/close and low/close, and `high = close * exp(high_offset)`
(likewise low).

`lineage` is an independent, mutable audit dictionary: editing it cannot change
cached fits, the read-only source metadata, or later generated paths. `blocks`
maps every generated interval to its real source interval, complete donor
interval, prior-state support, matching tier, candidate starts, draw
probabilities, random uniforms and continuation decision. `weekday_tier` is
recorded only for split pieces, where `tier='split piece'` alone does not say
whether weekdays matched. `source_support` lists inclusive real input supports,
separating initialization, state fitting and donor-history drift. Other fields
record source identities and permitted end, seed, initialization origin, donor
rule, state scales, drift per second, latest fitted/donor completion and latest
real time used. `check()` asserts price reconstruction, contiguous coverage and
complete donor eligibility.

`replay_share_by_source_week` apportions copied return seconds to the source's
New York Monday-to-Monday weeks, splitting copied intervals at those boundaries.
`max_single_source_week_share` is the largest of these shares; repeated partial
uses of a week add together. It quantifies replay concentration for each path.

`save(path)` and `JointPath.load(path)` use one lossless NPZ file, schema 1.
It contains float64 `log_returns`, `starting_prices`, `high_offset`, `low_offset`,
and `lineage` as a uint8 UTF-8 JSON array. Closes and timestamps reconstruct
exactly; loading needs no source files or pickle. Save writes only the requested
file and requires its parent directory to exist.

For 2026-01-05, 28 days, seed 0, a saved before-start path is **28,246,969
bytes (28.25 MB)**; outside-window is 28,529,597 bytes (28.53 MB). On the shared
host, fresh-process fitting took **8.42 s / 9.96 s** for before-start /
outside-window; first generation including that fit took **9.01 s / 10.57 s**.
Cached generation medians over seeds 0–5 were **0.54 s / 0.55 s**. Compression
size depends on the path; timings describe this measured run.

## What the paths preserve

Blocks retain observed joint return sequences, carried closes, intrabar
high/low offsets and much calendar and volatility clustering. Drift removal
changes nonzero returns and prices leave the exchange tick grid. Calendar
matching can force a holiday week to replay a single donor. The variance excess
and weak relative memory above remain properties of these paths; the generator
does not establish causal calendar mechanisms or validate unseen rare events.
Seeds measure simulation spread conditional on one source history and fitting
law; they are not independent market histories.

## Source and tests

Dependencies are Python 3.10 or later, NumPy, and system IANA timezone data.
Tests additionally require pytest. No dependency is installed by this package.
The default read-only source is
`/home/george/derived/reversals/btc_eth_paths/native/`, with `btc/` and `eth/`
subdirectories containing `price.npy`, `high.npy`, `low.npy` and `meta.json`.
Arrays must cover the one-second grid from 1 January 2024, with index zero an
unavailable boundary. Metadata identifies Binance spot BTCUSDT/ETHUSDT,
USDT quotes and recorded transaction-close bars: native bar open plus one second
is the completion timestamp. No-trade seconds carry the last close; there are
no missing seconds.

`HISTORY_END` in `_constants.py` is the single supported history boundary:
**2026-11-01T00:00:00Z**, exclusive. Calendar limits derive from it. Values at
indices 89,424,000 and above are excluded before sampling or transformation.
For another directory or shorter history, explicitly import the source
constructor with `from calendar_blocks._source import Source`, then pass
`source=Source(directory, permitted_end='2026-01-01T00:00:00Z')`.
A later `permitted_end` is rejected before any file is opened; the error names
`HISTORY_END` and the US holiday/early-close calendar table that must be extended.
Source metadata is read-only, including nested file records. Treat a source
as immutable for the process lifetime because fits and prior states are cached.
All implementation modules have private names; `generate` and `JointPath` are
the package's public exports.

Run from the `generator_a/` directory:

```sh
/home/george/defi/envs/analysis/.venv/bin/python -m pytest calendar_blocks/tests -q -p no:cacheprovider
```

The default suite has 16 frozen native-source cases, covering both lengths and
all three donor rules. Each hashes arrays and canonical numerical lineage
(state scales, drift, probabilities, prior states and source intervals).
An always-run full-record fit golden hashes scales, drift, exact initial prices
and the complete schedule. Independent test code spells out all donor rules.
Tests also check the full supported-start table, lineage isolation, metadata
immutability, source boundaries, zero seconds, serialization and argument
rejection. They import no research implementation and write only temporary files.
The verification environment is recorded in `tests/golden-environment.json`.

The full 1,033-day array/lineage golden is marked slow and skipped by default.
Run it explicitly with:

```sh
/home/george/defi/envs/analysis/.venv/bin/python -m pytest calendar_blocks/tests -q -p no:cacheprovider --run-slow -k full_record
```
