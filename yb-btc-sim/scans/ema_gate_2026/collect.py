"""Collect the raw results into results/scan<suffix>.npz and results/paths<suffix>.npz (scans/lib/collector.py).

  uv run python scans/ema_gate_2026/collect.py                         # results/raw -> results/scan.npz
  SCAN_WINDOW=2025-26 uv run python scans/ema_gate_2026/collect.py     # -> results/scan-2025-26.npz
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import SPEC  # noqa: E402  (puts scans/lib on the path)
from collector import main  # noqa: E402

if __name__ == "__main__":
    main(SPEC)
