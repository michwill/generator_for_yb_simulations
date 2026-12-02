"""Interactive view of the reserve scans (scans/lib/explorer.py; its docs follow). Reserve 0 is the live pool; the
star marks the live cell (no reserve, live driver).

  uv run python scans/reserve_2026/explore.py                  # reserve x trend gate (results/scan.npz)
  uv run python scans/reserve_2026/explore.py --scan fast      # reserve x fast EMA half-life
  uv run python scans/reserve_2026/explore.py --scan gap       # reserve x the gap from which it may be spent
  uv run python scans/reserve_2026/explore.py --scan ema1      # reserve x a single EMA target's half-life (fast = slow)
  uv run python scans/reserve_2026/explore.py --scan emax      # reserve x the live driver's half-lives scaled
  uv run python scans/reserve_2026/explore.py --scan static    # the reserve not refilled (static RPF)
  uv run python scans/reserve_2026/explore.py --metric pool_reserve_avg   # how full it stays
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import main  # noqa: E402

if __name__ == "__main__":
    main(HERE / "results", default="scan.npz", usage=__doc__)
