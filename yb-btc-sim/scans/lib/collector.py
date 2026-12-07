"""Collect a scan's results/raw<suffix>/<id>/ into results/scan<suffix>.npz: every metric as an array [path, x, y]
(x, y: the grid's axes; path 0 is the real tape, 1..N the F4 seeds), with the axes, their fxopt names, ids and
window; the hourly paths into results/paths<suffix>.npz (not written again when identical to the default grid's of the
same window and variant, e.g. results/paths-2025-26.npz).
Called by each scan's collect.py:

  uv run python scans/<scan>/collect.py                        # the default grid over 2026
  SCAN_GRID=<grid> SCAN_WINDOW=2025-26 uv run python scans/<scan>/collect.py
  SCAN_LEAN=1 ...                    # lean: only gridscan.LEAN_METRICS, as float32 (the large grids)
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gridscan import DON_KEY, LEAN, METRICS, ROOT, H, T0, ScanSpec, lean_metrics  # noqa: E402

sys.path.insert(0, str(ROOT / "synth"))
from show import load_run  # noqa: E402


def main(spec: ScanSpec) -> None:
    X_KEY, X, Y_KEY, Y, raw, suffix, results = spec.x_key, spec.x, spec.y_key, spec.y, spec.raw, spec.suffix, spec.results
    dirs = sorted(d for d in raw.iterdir() if d.is_dir() and (d / "results.npz").exists() and not d.name.startswith("."))
    ids = [int(d.name) for d in dirs]
    nd, nr = len(X), len(Y)
    out = {m: np.full((len(ids), nd, nr), np.nan) for m in METRICS}
    # fxopt orders the axes by name (the first one slow) and keeps each axis' values in the given order
    swap = sorted([X_KEY, Y_KEY])[0] != X_KEY
    as_grid = lambda a: (np.asarray(a).reshape(nr, nd).T if swap else np.asarray(a).reshape(nd, nr))  # noqa: E731
    status = np.zeros((len(ids), nd, nr), dtype=np.int64)
    logp = []
    for k, d in enumerate(dirs):
        run = json.loads((d / "run.json").read_text())
        axes = run.get("axes") or run.get("candidate", {}).get("axes")
        if axes is not None:
            assert list(axes) == [X_KEY, Y_KEY], list(axes)
            assert np.allclose(axes[X_KEY], X) and np.allclose(axes[Y_KEY], Y)
        m = load_run(d)
        assert len(m["status"]) == nd * nr, (d, len(m["status"]))
        for name in METRICS:
            if name in m:  # metrics added later are missing from older runs: left NaN
                out[name][k] = as_grid(np.asarray(m[name], dtype=float))
        status[k] = as_grid(m["status"])
        logp.append(np.load(d / "hourly.npz")["logp"])
    if X_KEY == DON_KEY:  # the donation axis is the slow one: donated APY must rise along it
        don = np.nanmedian(out["donated_apy"], axis=(0, 2))
        assert np.all(np.diff(don) > 0), "axis order check failed"
    # x / y and their fxopt names for every grid; donation / rpf as well for the donation x RPF grids (older readers)
    axes = {"x": np.array(X), "y": np.array(Y), "x_name": np.array(X_KEY), "y_name": np.array(Y_KEY)}
    if X_KEY == DON_KEY:
        axes |= {"donation": np.array(X), "rpf": np.array(Y)}
    eval_ms = np.nanmedian(out["elapsed_ms"])
    np.savez_compressed(results / f"scan{suffix}.npz", ids=np.array(ids), status=status, t0=np.int64(T0),
                        hours=np.int64(H), lean=np.bool_(LEAN), **axes, **lean_metrics(out))
    # the window's (and variant's) default-grid paths: another grid on the same paths does not write them again
    base_suffix = suffix[len("" if spec.grid == spec.default else f"-{spec.grid}"):]
    base = results / f"paths{base_suffix}.npz"
    if suffix != base_suffix and base.exists() and np.array_equal(np.load(base)["ids"], ids) and \
            np.array_equal(np.load(base)["logp"], np.array(logp)):
        print(f"hourly paths identical to {base.name}: not written again")
    else:
        np.savez_compressed(results / f"paths{suffix}.npz", ids=np.array(ids), logp=np.array(logp))
    bad = int((status != 0).sum())
    print(f"collected {len(ids)} paths (real: {0 in ids}), grid {nd} x {nr}, failed cells {bad}, "
          f"median eval {eval_ms:.0f} ms{', lean' if LEAN else ''} -> {results / f'scan{suffix}.npz'}")
