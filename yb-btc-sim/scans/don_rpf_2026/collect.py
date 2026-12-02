"""Collect results/raw/<id>/ into results/scan.npz: every metric as an array [path, donation, rpf] (path 0 is the
real 2026 tape, 1..N the F4 seeds), with the axes and ids; the hourly paths into results/paths.npz.

usage: uv run python scans/don_rpf_2026/collect.py                  # results/raw -> results/scan.npz
       SCAN_GRID=wide uv run python scans/don_rpf_2026/collect.py   # results/raw-wide -> results/scan-wide.npz
       SCAN_GRID=wide SCAN_WINDOW=2025-26 uv run python ...         # -> results/scan-wide-2025-26.npz, paths-wide-2025-26.npz
"""

import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DONATION, HERE, METRICS, RAW, RPF, ROOT, SUFFIX, H, T0  # noqa: E402

sys.path.insert(0, str(ROOT / "synth"))
from show import load_run  # noqa: E402


def main() -> None:
    dirs = sorted(d for d in RAW.iterdir() if d.is_dir() and (d / "results.npz").exists() and not d.name.startswith("."))
    ids = [int(d.name) for d in dirs]
    nd, nr = len(DONATION), len(RPF)
    out = {m: np.full((len(ids), nd, nr), np.nan) for m in METRICS}
    status = np.zeros((len(ids), nd, nr), dtype=np.int64)
    logp = []
    for k, d in enumerate(dirs):
        run = json.loads((d / "run.json").read_text())
        axes = run.get("axes") or run.get("candidate", {}).get("axes")
        if axes is not None:
            assert list(axes) == ["pool.donation_apy", "pool.reserved_profit_fraction"], list(axes)
            assert np.allclose(axes["pool.donation_apy"], DONATION) and np.allclose(axes["pool.reserved_profit_fraction"], RPF)
        m = load_run(d)
        assert len(m["status"]) == nd * nr, (d, len(m["status"]))
        for name in METRICS:
            if name in m:  # metrics added later are missing from older runs: left NaN
                out[name][k] = np.asarray(m[name], dtype=float).reshape(nd, nr)  # ordinal = i_don * n_rpf + i_rpf
        status[k] = np.asarray(m["status"]).reshape(nd, nr)
        logp.append(np.load(d / "hourly.npz")["logp"])
    # the donation axis is the slow one: donated APY must rise along it
    don = np.nanmedian(out["donated_apy"], axis=(0, 2))
    assert np.all(np.diff(don) > 0), "axis order check failed"
    np.savez_compressed(HERE / f"results/scan{SUFFIX}.npz", ids=np.array(ids), donation=np.array(DONATION),
                        rpf=np.array(RPF), status=status, t0=np.int64(T0), hours=np.int64(H), **out)
    base = HERE / "results/paths.npz"
    if SUFFIX and base.exists() and np.array_equal(np.load(base)["ids"], ids) and \
            np.array_equal(np.load(base)["logp"], np.array(logp)):
        print(f"hourly paths identical to {base.name}: not written again")
    else:
        np.savez_compressed(HERE / f"results/paths{SUFFIX}.npz", ids=np.array(ids), logp=np.array(logp))
    bad = int((status != 0).sum())
    print(f"collected {len(ids)} paths (real: {0 in ids}), grid {nd} x {nr}, failed cells {bad}, "
          f"median eval {np.nanmedian(out['elapsed_ms']):.0f} ms -> {HERE / f'results/scan{SUFFIX}.npz'}")


if __name__ == "__main__":
    main()
