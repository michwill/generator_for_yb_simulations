"""Run a rate_lean grid on each path (scans/lib/runner.py, with the rate_lean evaluator).

  uv run python scans/rate_policy_2026/run_scan.py --ids 0-100 --dispatch blade-b6,blade-b8,blade-b9 --procs 4 --workers 64
  SCAN_GRID=static uv run python scans/rate_policy_2026/run_scan.py ...   (results/raw-static/; smooth: results/raw-smooth/)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SPEC  # noqa: E402  (puts scans/lib on the path)
from runner import main  # noqa: E402

if __name__ == "__main__":
    main(SPEC, Path(__file__))
