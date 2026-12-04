"""Collect results/raw<suffix> into results/scan<suffix>.npz (scans/lib/collector.py); SCAN_ORACLE / SCAN_MIRROR as for
run_scan.py."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SPEC  # noqa: E402  (puts scans/lib on the path)
from collector import main  # noqa: E402

if __name__ == "__main__":
    main(SPEC)
