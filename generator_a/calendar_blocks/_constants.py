"""Units and the fixed sampling law; asset columns are always BTC, ETH."""

ASSETS = ('btc', 'eth')
DAY = 86400
T0 = 1704067200  # Unavailable boundary: 2024-01-01 00:00 UTC.
HISTORY_END = 1793491200  # Exclusive development boundary: 2026-11-01 UTC.
HISTORY = 30 * DAY  # A month of prior closes describes the market at a join.
SAMPLE = 12  # RV12 reduces one-second transaction-price noise in state matching.
BANDWIDTH = 1.0  # Gaussian kernel width in standardized RMS state distance.
CONTINUATION = 0.75  # Retain observed persistence when a natural next block exists.
BUFFER = 28 * DAY  # Separate outside-window donors from the evaluated outcome.
WEEK_DAYS = 7  # Local calendar weeks span 167, 168 or 169 elapsed hours at DST.
RNG_KEY = 3103  # Fixed stream namespace; each target boundary has its own draw.
FULL_START = 1704153600  # 2024-01-02: full-record synthetic calendar origin.
FULL_INITIAL = 1707091200  # 2024-02-05: full-record real initialization origin.
FULL_DAYS = 1033  # Complete daily grid ending 2026-10-31 00:00 UTC.
FULL_END_LAG = 2  # Full-history drift ends 3s before exclusive permitted_end; donor endpoints obey the same lag.
STATE_NAMES = ['common_log_rv24h', 'common_log_rv24h_minus_log_daily_rv30d',
               'eth_minus_btc_log_rv7d', 'common_signed_day_over_prior_sigma',
               'relative_signed_day_over_prior_sigma']

# The extended source (opt-in: GENA_SOURCE=extended): our own build of the native arrays from Binance's one-second
# klines, Aug 2017 .. Dec 2026 (generator_a/extended/build_native.py; GENA_ROOT, default ~/data/gena-native-ext),
# its t0 and exclusive end read from the build. It adds the same-year donor rule (a window draws only on the calendar
# year it falls in), Monday starts of any whole number of weeks from 28 to 371 days, the NYSE calendar for 2017 .. Nov
# 2026, and keeps donor blocks and the two days before them clear of exchange outages (OUTAGE seconds or more
# without a kline).
# Unset, every constant and rule is the release's.
import json as _json
import os as _os
from pathlib import Path as _Path

EXTENDED = _os.environ.get('GENA_SOURCE', 'release') == 'extended'
EXTENDED_ROOT = _Path(_os.environ.get('GENA_ROOT', '~/data/gena-native-ext')).expanduser()
EXTENDED_MAX_DAYS = 371
OUTAGE = 600
if EXTENDED:
    _meta = _json.loads((EXTENDED_ROOT / 'btc' / 'meta.json').read_text())
    T0, HISTORY_END = int(_meta['t0']), int(_meta['end'])
