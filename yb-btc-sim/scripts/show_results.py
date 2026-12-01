"""Print the metrics of fxopt runs (run.json + results.npz), one column per run.

usage: uv run --project curve-fx-sim/curve-fx-optimization --no-sync python scripts/show_results.py runs/A runs/B ...
"""

import json
import sys
from pathlib import Path

import numpy as np


def load(run: Path) -> dict[str, np.ndarray]:
    names = json.loads((run / "run.json").read_text())["metric_names"]
    with np.load(run / "results.npz") as z:
        out = {}
        for i, name in enumerate(names):
            parts = sorted(k for k in z.files if k.startswith(f"metric_{i:04d}_"))
            out[name] = np.concatenate([z[k] for k in parts])
        idx = sorted(k for k in z.files if k.startswith("index_"))
        index = np.concatenate([z[k] for k in idx])
    order = np.argsort(index["ordinal"])
    out = {k: v[order] for k, v in out.items()}
    out["status"] = index["status"][order]
    return out


def main(runs: list[str]) -> None:
    res = {r: load(Path(r)) for r in runs}
    names = list(next(iter(res.values())).keys())
    print(f"{'metric':32}" + "".join(f"{Path(r).name[:22]:>24}" for r in runs))
    for n in names:
        cells = []
        for r in runs:
            v = res[r][n]
            cells.append(f"{v[0]:24.6g}" if len(v) == 1 else f"{f'{np.median(v):.4g} [{v.min():.3g},{v.max():.3g}]':>24}")
        print(f"{n:32}" + "".join(cells))


if __name__ == "__main__":
    main(sys.argv[1:])
