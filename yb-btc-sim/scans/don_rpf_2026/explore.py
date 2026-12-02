"""Interactive view of the donation x RPF scans (scans/lib/explorer.py; its docs follow).

  uv run python scans/don_rpf_2026/explore.py                  # the wide grid, RPF 0.20 .. 1.00, donation 0 .. 2%
  uv run python scans/don_rpf_2026/explore.py --scan base      # the first grid, RPF 0.20 .. 0.60 in 0.01 steps
  uv run python scans/don_rpf_2026/explore.py --scan wide-2025-26   # the wide grid from 2025-01-01 (698 days)
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import main  # noqa: E402

if __name__ == "__main__":
    main(HERE / "results", default="wide" if (HERE / "results/scan-wide.npz").exists() else "base",
         named={"base": HERE / "results/scan.npz"}, usage=__doc__)
