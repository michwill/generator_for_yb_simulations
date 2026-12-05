"""Run a grid on each path (scans/lib/runner.py: inputs, fxopt, results/raw<suffix>/<id>/).

  uv run python scans/chop_2026/run_scan.py --ids 0-100 --dispatch blade-b6,blade-b8,blade-b9 --procs 4 --workers 64
  SCAN_GRID=quiet uv run python scans/chop_2026/run_scan.py ...   (results/raw-quiet/; the others likewise)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SPEC  # noqa: E402  (puts scans/lib on the path)
from runner import main  # noqa: E402

if __name__ == "__main__":
    main(SPEC, Path(__file__))
