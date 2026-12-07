"""Interactive view of the donation / RPF / base fee scans (scans/lib/explorer.py; its docs follow).

RPF x base fee, one grid per donation APY (the default family): --donation picks it, in % (0, 0.25, 0.55, 1.1, 2.2, 5);
the default is the live 0.55%, whose RPF 0.45 / 30 bp cell (the star) is the live pool.

  uv run python scans/donfee_rpf_2026/explore.py --donation 0.25 --metric yb_apy --stat mean --tail-abs 0.258
  uv run python scans/donfee_rpf_2026/explore.py --donation 1.1 --metric yb_apy --stat mean --trd 25 --share 0.9
  uv run python scans/donfee_rpf_2026/explore.py --scan rfd220-to1205 ...      (the same, by scan name)

--tail-abs 0.258 caps the worst-10% cost at the live pool's on F4 (25.8%/yr), the same cap on every grid. The coarse
donation x base fee grids at fixed RPF: --scan dfr30-to1205 / dfr45-to1205 / dfr60-to1205 / dfr75-to1205 (there the star
is 0.55% / 30 bp at that RPF, the live pool only at RPF 0.45).
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from explorer import main  # noqa: E402

DONATIONS = {"0": "rfd0", "0.25": "rfd25", "0.55": "rfd55", "1.1": "rfd110", "2.2": "rfd220", "5": "rfd500"}

if __name__ == "__main__":
    if "--donation" in sys.argv:  # --donation X -> --scan rfd<X in bp>-to1205
        i = sys.argv.index("--donation")
        d = f"{float(sys.argv[i + 1]):g}"
        if d not in DONATIONS:
            raise SystemExit(f"--donation {sys.argv[i + 1]}: one of {', '.join(DONATIONS)} (%)")
        sys.argv[i:i + 2] = ["--scan", f"{DONATIONS[d]}-to1205"]
    main(HERE / "results", default="scan-rfd55-to1205.npz", named={"dfr45-to1205": HERE / "results/scan-to1205.npz"},
         usage=__doc__)
