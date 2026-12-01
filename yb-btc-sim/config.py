"""Machine-specific locations of the external checkouts this project reads, in one place.

  CURVE_FX_SIM     the curve-fx-sim workspace (twocrypto-cpp, curve-fx-arb-harness, curve-fx-optimization), as set up
                   by yb-research-scripts/yb-llamalend/setup.sh. Scripts and sim/*.toml reach it through the symlink
                   ./curve-fx-sim; `uv run python config.py` creates that symlink from this setting.
  YB_CORRELATIONS  the yb-correlations checkout: Binance BTCUSDT 1h parquet files (data/binance/BTCUSDT-1h) and
                   price_generator.py (the "calib" baseline generator in synth/gens.py).

Override any of them in local_config.py next to this file (gitignored; copy local_config.example.py) or with an
environment variable of the same name. Nothing here is secret: the split keeps one machine's paths out of the code.
"""

import importlib.util
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULTS = {
    "CURVE_FX_SIM": Path.home() / "Projects/yb-research-scripts/yb-llamalend/curve-fx-sim",
    "YB_CORRELATIONS": Path.home() / "Projects/yb-correlations",
}


def _local() -> dict:
    path = ROOT / "local_config.py"
    if not path.exists():
        return {}
    spec = importlib.util.spec_from_file_location("local_config", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return {k: getattr(mod, k) for k in DEFAULTS if hasattr(mod, k)}


_LOCAL = _local()


def _setting(name: str) -> Path:
    return Path(os.environ.get(name) or _LOCAL.get(name) or DEFAULTS[name]).expanduser()


CURVE_FX_SIM = _setting("CURVE_FX_SIM")
YB_CORRELATIONS = _setting("YB_CORRELATIONS")


def main() -> None:
    """Print the resolved locations and create the ./curve-fx-sim symlink if it is missing."""
    for name in DEFAULTS:
        p = _setting(name)
        print(f"{name:16} {p}  ({'found' if p.exists() else 'MISSING'})")
    link = ROOT / "curve-fx-sim"
    if link.is_symlink() or link.exists():
        print(f"curve-fx-sim     -> {link.resolve()}")
    elif CURVE_FX_SIM.exists():
        link.symlink_to(CURVE_FX_SIM)
        print(f"created curve-fx-sim -> {CURVE_FX_SIM}")


if __name__ == "__main__":
    main()
