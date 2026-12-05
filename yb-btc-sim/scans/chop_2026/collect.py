"""Collect a grid's raw results into results/scan<suffix>.npz (scans/lib/collector.py).

  uv run python scans/chop_2026/collect.py                  # results/raw -> results/scan.npz (reserve x hold)
  SCAN_GRID=quiet uv run python scans/chop_2026/collect.py  # -> results/scan-quiet.npz; the others likewise
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SPEC  # noqa: E402  (puts scans/lib on the path)
from collector import main  # noqa: E402

if __name__ == "__main__":
    main(SPEC)
