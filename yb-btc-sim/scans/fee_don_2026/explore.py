"""Interactive view of the donation x base fee scan (scans/lib/explorer.py; its docs follow). The base fee is geometric
and drawn on a log scale; the star is the live 0.55% / 30 bp.

  uv run python scans/fee_don_2026/explore.py                 # results/scan.npz (2026); click a cell to inspect it
  uv run python scans/fee_don_2026/explore.py --stat worst --pct 10   # the mean of the worst 10% of F4 paths
  uv run python scans/fee_don_2026/explore.py --scan 2025-26  # results/scan-2025-26.npz, if run
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import main  # noqa: E402

if __name__ == "__main__":
    main(HERE / "results", default="scan.npz", usage=__doc__)
