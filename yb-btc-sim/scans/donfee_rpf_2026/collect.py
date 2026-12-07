"""Collect a donation x base fee grid's raw results into results/scan<suffix>.npz (scans/lib/collector.py).

  SCAN_END=1205 uv run python scans/donfee_rpf_2026/collect.py                      # -> results/scan-to1205.npz
  SCAN_END=1205 SCAN_WINDOW=2025-26 uv run python scans/donfee_rpf_2026/collect.py  # -> results/scan-2025-26-to1205.npz
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SPEC  # noqa: E402  (puts scans/lib on the path)
from collector import main  # noqa: E402

if __name__ == "__main__":
    main(SPEC)
