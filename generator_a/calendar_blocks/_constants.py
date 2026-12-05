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
