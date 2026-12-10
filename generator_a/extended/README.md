# Generator A on an extended source, used by year

The released Generator A (`../calendar_blocks`) reads George's native BTC/ETH one-second arrays, 2024-01-01 ..
2026-11-01. This directory rebuilds those arrays from Binance's published one-second klines over 2017-08-17 ..
2026-12-10, and `calendar_blocks` gains an opt-in mode that uses them **by year**: a window draws only on the calendar
year it falls in, so 2018's rougher data never enters a 2026 path and the reverse.

| Step | Script | Where (cluster) |
| --- | --- | --- |
| Download BTCUSDT and ETHUSDT 1 s klines, monthly 2017-08 .. 2026-11 and daily 2026-12-01 .. 09, each SHA-256 checked (about 14 GB) | `fetch.sh` | `~/data/binance-1s` |
| Build price/high/low arrays in the released layout, list the outages, compare the overlap with the released arrays | `build_native.py` | `~/data/gena-native-ext` |
| One same-year path per year 2018 .. 2026 against that year's real BTC | `try_years.py` | |

**Check against the release.** On 2024-01-01 .. 2026-11-02 the rebuilt arrays equal the released ones exactly:
89,510,399 seconds per array, price, high and low, both coins, no difference. The release's own frozen tests (73,
the slow full-record ones included) pass unchanged with the mode switched off.

**Outages.** Binance writes a kline for every second it trades, quiet or not, so a second without one is an exchange
outage; the arrays carry the last close over it (`meta.json`: missing seconds per year; `gaps.json`: every gap of a
minute or more). 2024–26 have none; 2017–2021 and 2023-03-24 have 34 of ten minutes or more, the longest 33.5 h on
2018-02-08.

**The mode** (`GENA_SOURCE=extended`; `GENA_ROOT` for another build directory):
- t0 and the end come from the build's `meta.json`;
- donor rule `same-year`: donor blocks and the drift estimate lie inside the calendar year (UTC) of the window's
  midpoint (a block's 30-day state, used for matching only and never copied into the path, may begin before it);
- Monday starts of any whole number of weeks from 28 to 371 days (the release: 28 or 112);
- the NYSE closures and early closes of 2017 .. Nov 2026 (the release: 2024 .. Sep 2026);
- donor blocks and the two days before them (the state's last-day terms) clear of outages of ten minutes or more.

Weeks that hold a daylight-saving change match only weeks with the same change, one a year, so these two weeks may
draw on the same week of the neighbouring years as well: the one place the year boundary bends.

## Same-year paths against each real year (`compare_years.py`, 2026-12-10)

50 one-year paths a year, 2018 .. 2026, against the real year over the same window (BTC; `results/compare_years.txt`,
`-measures.png`, `-clustering.png`):

- **Volatility** (hourly and daily) matches every year: the real value is inside the 10th–90th percentile band
  and the medians are within 0.06.
- **Swing-backs** match: variance ratios at 5, 15 and 60 minutes, and the one-second structure, which differs a lot
  between years (1 s → 60 s variance ratio 0.21 in 2018, 1.50 in 2024). This is a reason to keep years apart.
- **Fast falls** match in count. Each year's deepest 72 h fall is that year's real one, replayed in 48–100% of the
  paths. Rebounds are close where there are falls to compare.
- **Volatility clustering** matches up to a day. Beyond two days it is weaker than real in 2018–2021 (at 168 h, 0.06
  against 0.15 in 2018), because the weeks are reshuffled. So the driver's hot share (8 h against 10-day variance,
  2.21×) runs about 1 pp higher than real in most years: 2018 6.6% against 4.5%, 2025 6.7% against 5.0%.
- **30-day drops** are shallower than real in the crash years (2018 −49% against −64%, 2020 −51% against −60%,
  2026 −37% against −48%). The trend is removed, and multi-week slides seldom reassemble in full.
- **Newness.** A path is the real year cut into pieces of about a month (longest contiguous copy, median 32–42 days)
  and reordered. 14–33% of a path sits at its own real time, it draws on about 44 distinct weeks, and no single week
  supplies more than about 7%.
- **Cleaning.** No outage stretch reaches a path: the longest unchanged run is 42–415 s, against real gaps of up to
  33.5 h. The share of unchanged seconds matches each year (18–52%).
