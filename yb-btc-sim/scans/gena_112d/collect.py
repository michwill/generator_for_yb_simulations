"""Collect a grid's results/raw-<grid>/<id>/ into results/scan-<grid>.npz: every metric as an array [path, x, y] with
the axes and their fxopt names, the path ids and per path its start (T0, UTC s), start index and seed (-1: the real
tape); t0 / hours give the window length (112 days) for annualising. The hourly paths (the same for every grid) go to
results/paths.npz.

  uv run python scans/gena_112d/collect.py                 # every grid with raw results
  uv run python scans/gena_112d/collect.py refill fee2
  SCAN_LEAN=1 uv run python scans/gena_112d/collect.py rfd55   # lean: gridscan.LEAN_METRICS as float32 (large grids)

explorer.py reads these files, but takes only id 0 as the real tape (the first start's); summary.py reads them per start.
"""

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from common import DEFAULT_GRIDS, GRIDS, H, STARTS, split  # noqa: E402
from gridscan import LEAN, METRICS, ROOT, lean_metrics  # noqa: E402

sys.path.insert(0, str(ROOT / "synth"))
from show import load_run  # noqa: E402


def collect(grid: str) -> None:
    g, raw, results = GRIDS[grid], HERE / "results" / f"raw-{grid}", HERE / "results"
    dirs = sorted(d for d in raw.iterdir() if d.is_dir() and (d / "results.npz").exists() and not d.name.startswith("."))
    ids = np.array([int(d.name) for d in dirs])
    nd, nr = len(g.x), len(g.y)
    out = {m: np.full((len(ids), nd, nr), np.nan) for m in METRICS}
    status = np.zeros((len(ids), nd, nr), dtype=np.int64)
    # fxopt orders the axes by name (the first one slow) and keeps each axis' values in the given order
    swap = sorted([g.x_key, g.y_key])[0] != g.x_key
    as_grid = lambda a: (np.asarray(a).reshape(nr, nd).T if swap else np.asarray(a).reshape(nd, nr))  # noqa: E731
    logp, lineage = [], {k: np.full(len(ids), np.nan) for k in ("continuation", "max_week_share", "drift_per_s")}
    for n, d in enumerate(dirs):
        run = json.loads((d / "run.json").read_text())
        axes = run.get("axes") or run.get("candidate", {}).get("axes")
        if axes is not None:
            assert list(axes) == [g.x_key, g.y_key], list(axes)
        m = load_run(d)
        assert len(m["status"]) == nd * nr, (d, len(m["status"]))
        for name in METRICS:
            if name in m:
                out[name][n] = as_grid(np.asarray(m[name], dtype=float))
        status[n] = as_grid(m["status"])
        logp.append(np.load(d / "hourly.npz")["logp"])
        info = json.loads((d / "path.json").read_text())
        assert info["T0"] == STARTS[split(ids[n])[0]]
        for k in lineage:
            lineage[k][n] = info.get(k, np.nan)
    k, s = np.divmod(ids, 100)
    np.savez_compressed(results / f"scan-{grid}.npz", ids=ids, start_index=k, seed=s - 1,
                        starts=np.array(STARTS)[k], t0=np.int64(STARTS[0]), hours=np.int64(H), status=status,
                        x=np.array(g.x), y=np.array(g.y), x_name=np.array(g.x_key), y_name=np.array(g.y_key),
                        lean=np.bool_(LEAN), **lean_metrics(out))
    paths = results / "paths.npz"
    logp = np.array(logp)
    if paths.exists() and np.array_equal(np.load(paths)["ids"], ids) and np.array_equal(np.load(paths)["logp"], logp):
        note = "hourly paths unchanged"
    else:
        np.savez_compressed(paths, ids=ids, logp=logp, **{f"lineage_{k}": v for k, v in lineage.items()})
        note = f"hourly paths -> {paths.name}"
    bad = int((status != 0).sum())
    print(f"{grid}: {len(ids)} paths over {len(set(k))} starts ({int((s == 0).sum())} real), grid {nd} x {nr}, "
          f"failed cells {bad} -> {results / f'scan-{grid}.npz'}; {note}")


if __name__ == "__main__":
    for grid in sys.argv[1:] or [g for g in DEFAULT_GRIDS if (HERE / "results" / f"raw-{g}").exists()]:
        collect(grid)
