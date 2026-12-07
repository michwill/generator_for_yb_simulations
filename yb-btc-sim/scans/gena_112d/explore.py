"""Interactive view of the Generator A scans (scans/lib/explorer.py; its docs follow): panel B over the Generator A
paths, panel A the mean over the 22 real windows.

RPF x base fee, one grid per donation APY: --donation picks it, in % (0, 0.25, 0.55, 1.1, 2.2, 5); default the live 0.55%.

  uv run python scans/gena_112d/explore.py --donation 0.25 --metric yb_apy --stat mean --tail-abs 0.294
  uv run python scans/gena_112d/explore.py --scan fee2 --stat worst --pct 10       (any other grid by name)

--tail-abs 0.294 caps the worst-10% cost at the live pool's on Generator A (29.4%/yr).
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import main  # noqa: E402

DONATIONS = {"0": "rfd0", "0.25": "rfd25", "0.55": "rfd55", "1.1": "rfd110", "2.2": "rfd220", "5": "rfd500"}

if __name__ == "__main__":
    if "--donation" in sys.argv:  # --donation X -> --scan rfd<X in bp>
        i = sys.argv.index("--donation")
        d = f"{float(sys.argv[i + 1]):g}"
        if d not in DONATIONS:
            raise SystemExit(f"--donation {sys.argv[i + 1]}: one of {', '.join(DONATIONS)} (%)")
        sys.argv[i:i + 2] = ["--scan", DONATIONS[d]]
    main(HERE / "results", default="scan-rfd55.npz", usage=__doc__)
