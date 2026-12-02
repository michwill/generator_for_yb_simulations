"""Collect a rate_lean grid's raw results into results/scan<suffix>.npz (scans/lib/collector.py).

  uv run python scans/rate_policy_2026/collect.py                    # results/raw -> results/scan.npz
  SCAN_GRID=static uv run python scans/rate_policy_2026/collect.py   # -> results/scan-static.npz; smooth likewise
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SPEC  # noqa: E402  (puts scans/lib on the path)
from collector import main  # noqa: E402

if __name__ == "__main__":
    main(SPEC)
