"""Rebuild the BTC simulator inputs of the 2026-11-13 finalist runs (cbBTC and WBTC pools in crvUSD), offline.

The BTC part of curve-fx-optimization/scripts/data/rebuild_finalist_inputs.py, as yb-llamalend/build_weth_inputs.py is
its WETH part: the same packing, each output checked against data/market/finalist-inputs.json.

Sources (git lfs pull), under curve-fx-sim/curve-fx-optimization/data/market:
  pyth/btcusd-20261109/reports-20250324-20261109.npz    Pyth Pro Crypto.BTC/USD, integer seconds (used as it is)
  primitives-d25-20250324-20261109/btc-usdc.npz         BTC in USDC per 12 s slot (Binance BTC/USDT x USDC/USDT)
  primitives-d25-20250324-20261109/crvusd.npz           crvUSD in USDC per slot and the crvUSD aggregator
  primitives-d25-20250324-20261109/wbtc-factor.npz      Binance WBTC/BTC factor per slot
  curve-wrapper-oracles-20261112/cbbtc_wbtc_839d.npz    Curve cbBTC/WBTC pool 0x839d snapshots (+ seed.json)
Outputs:
  binance/spot/blocks-20250324-d25-20261109/btc-d22-blocks-20250324-20261109.npz    cbBTC (and tBTC) block tape
  binance/spot/blocks-20250324-d25-20261109/wbtc-d22-blocks-20250324-20261109.npz   WBTC block tape
  pyth/derived-wbtc-20261113/curve-exact-full/c839d/reports.npz                     BTC reports + the WBTC/cbBTC rate

The WBTC feed's rate uses np.exp; the manifest hashes were made on macOS arm64. If this platform rounds differently,
the file is still written (the rate differs in the last ulp) and the mismatch is reported.

usage: uv run --project <curve-fx-optimization> --no-sync python scripts/build_btc_inputs.py
"""

import importlib.util
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import CURVE_FX_SIM  # noqa: E402

OPT = Path(os.environ.get("FXOPT", CURVE_FX_SIM / "curve-fx-optimization"))

spec = importlib.util.spec_from_file_location("rebuild", OPT / "scripts" / "data" / "rebuild_finalist_inputs.py")
rb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rb)


def main() -> int:
    manifest = json.loads(rb.MANIFEST.read_text())
    rel = lambda path: str(path.relative_to(rb.ROOT))  # noqa: E731
    btc_usdc, crvusd_p, factor_p = rb.PRIM / "btc-usdc.npz", rb.PRIM / "crvusd.npz", rb.PRIM / "wbtc-factor.npz"
    snaps, seed = rb.CURVE / "cbbtc_wbtc_839d.npz", rb.CURVE / "seed.json"
    for path in (rb.BTC, btc_usdc, crvusd_p, factor_p, snaps, seed):
        if not path.exists() or (path.suffix == ".npz" and path.stat().st_size < 1000):
            raise SystemExit(f"missing source {rel(path)}: run git lfs pull")
        if rb.sha256(path) != manifest["sources"][rel(path)]["sha256"]:
            raise SystemExit(f"source {rel(path)} differs from the manifest")

    usdc, crvusd, factor = rb.load(btc_usdc), rb.load(crvusd_p), rb.load(factor_p)["factor"]
    assert len(usdc["price"]) == len(crvusd["q"]) == len(factor) and int(usdc["t0"]) == int(crvusd["t0"])
    outputs = {
        rb.TAPES / "btc-d22-blocks-20250324-20261109.npz": (rb.tape(usdc, crvusd, None), "d22-block-tapes"),
        rb.TAPES / "wbtc-d22-blocks-20250324-20261109.npz": (rb.tape(usdc, crvusd, factor), "d22-block-tapes"),
        rb.MARKET / "pyth/derived-wbtc-20261113/curve-exact-full/c839d/reports.npz": (
            rb.curve_rate(rb.load(rb.BTC), rb.load(snaps), json.loads(seed.read_text())),
            "pyth-btc-curve-oracle-cbbtc_wbtc_839d"),
    }
    mismatched = []
    for path, (arrays, dataset_id) in outputs.items():
        want = manifest["outputs"][rel(path)]["sha256"]
        if path.exists() and rb.sha256(path) == want:
            print("up to date", rel(path))
            continue
        if rb.write(path, arrays, dataset_id, want) != want:
            rb.write(path, arrays, dataset_id, None)
            mismatched.append(rel(path))
    if mismatched:
        print("written, but SHA-256 differs from the manifest (platform rounding?):", ", ".join(mismatched))
    else:
        print("BTC inputs match", rel(rb.MANIFEST))
    return 0


if __name__ == "__main__":
    sys.exit(main())
