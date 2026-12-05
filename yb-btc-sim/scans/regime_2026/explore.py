"""Interactive view of the regime-gate scans (scans/lib/explorer.py; its docs follow). On `hot`, reserve 0 is the live
pool and the star marks it; on the other grids the star marks the 1% reserve with no gate.

  uv run python scans/regime_2026/explore.py                  # reserve x the variance ratio that closes the gate
  uv run python scans/regime_2026/explore.py --scan trend     # that ratio x the trend override, 1% reserve
  uv run python scans/regime_2026/explore.py --scan hl        # the short half-life x the ratio, 1% reserve
  uv run python scans/regime_2026/explore.py --scan rate      # rate_lean's speed cap x the ratio, 1% reserve
  uv run python scans/regime_2026/explore.py --metric pool_regime_closed_share   # how often the gate is closed
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import main  # noqa: E402

if __name__ == "__main__":
    main(HERE / "results", default="scan.npz", usage=__doc__)
