"""Run this scan's grid on each path (scans/lib/runner.py: inputs, fxopt, results/raw<suffix>/<id>/).

  uv run python scans/don_rpf_2026/run_scan.py --ids 0-100 --dispatch blade-b6,blade-b8,blade-b9 --procs 4 --workers 64
  SCAN_GRID=wide uv run python scans/don_rpf_2026/run_scan.py ...                  (results/raw-wide/)
  SCAN_GRID=wide SCAN_WINDOW=2025-26 uv run python scans/don_rpf_2026/run_scan.py ...  (results/raw-wide-2025-26/)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SPEC  # noqa: E402  (puts scans/lib on the path)
from runner import main  # noqa: E402

if __name__ == "__main__":
    main(SPEC, Path(__file__))
