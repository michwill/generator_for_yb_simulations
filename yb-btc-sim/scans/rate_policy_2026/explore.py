"""Interactive view of the rate_lean scans (scans/lib/explorer.py; its docs follow). The star marks a reference cell
(no reserve, 1%/h), not the live policy: live report_lean nets 2.73% at the F4 median, -10.86% for the worst 10%.

  uv run python scans/rate_policy_2026/explore.py                  # reserve x speed cap (results/scan.npz)
  uv run python scans/rate_policy_2026/explore.py --scan static    # the reserve not refilled
  uv run python scans/rate_policy_2026/explore.py --scan smooth    # no reserve: speed cap x target smoothing
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import main  # noqa: E402

if __name__ == "__main__":
    main(HERE / "results", default="scan.npz", usage=__doc__)
