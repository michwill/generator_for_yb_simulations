"""Read an fxopt run's metrics (run.json + results.npz), concatenated over shards and ordered by candidate ordinal."""

import json
from pathlib import Path

import numpy as np


def load_run(run: Path) -> dict[str, np.ndarray]:
    names = json.loads((run / "run.json").read_text())["metric_names"]
    with np.load(run / "results.npz") as z:
        out = {}
        for i, name in enumerate(names):
            parts = sorted(k for k in z.files if k.startswith(f"metric_{i:04d}_"))
            out[name] = np.concatenate([z[k] for k in parts])
        index = np.concatenate([z[k] for k in sorted(k for k in z.files if k.startswith("index_"))])
    order = np.argsort(index["ordinal"])
    out = {k: v[order] for k, v in out.items()}
    out["status"] = index["status"][order]
    return out
