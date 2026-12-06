"""Run a vol-fee grid on each path (scans/lib/runner.py: inputs, fxopt, results/raw<suffix>/<id>/), to 2026-12-05:

  SCAN_END=1205 .venv/bin/python scans/volfee_2026/run_scan.py --ids 0-500 --dispatch blade-a4,blade-a5 --procs 4 --workers 8
  SCAN_END=1205 SCAN_WINDOW=2025-26 ...   (results/raw-2025-26-to1205); SCAN_GRID=volfeen: results/raw-volfeen-...
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SPEC  # noqa: E402  (puts scans/lib on the path)
from runner import main  # noqa: E402

if __name__ == "__main__":
    main(SPEC, Path(__file__))
