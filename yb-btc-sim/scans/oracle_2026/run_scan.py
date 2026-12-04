"""Run the live policy on each path with a shifted oracle and/or mirrored (scans/lib/runner.py; results/raw<suffix>/<id>/).

  for m in 0 1; do for s in binance shift-6 shift-3 shift+3 shift+6; do
    SCAN_ORACLE=$s SCAN_MIRROR=$m .venv/bin/python scans/oracle_2026/run_scan.py --ids 0-100 --dispatch blade-b6,blade-b9 \
        --procs 16 --workers 16
  done; done
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SPEC  # noqa: E402  (puts scans/lib on the path)
from runner import main  # noqa: E402

if __name__ == "__main__":
    main(SPEC, Path(__file__))
