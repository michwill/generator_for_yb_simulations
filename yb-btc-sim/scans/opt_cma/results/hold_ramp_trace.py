"""Does the release ramp smooth price_scale on the real tape? (user question, 2026-12-17)

Traces g40c11 and g23c13 on the real 2026 Pyth tape (pps_trace.simulate, locally) under the binary hold and three
ramps after the rally limit (tanh over 2%, linear over 5%, quadratic over 5%; pool.hold_ramp), and measures the hourly
moves of ln price_scale: hours moving, the largest hourly move, hours moving more than 1% / 2%, the largest move over
any 6 h, plus pricePerShare at the end and the peak TRD. Writes results/hold-ramp/trace-summary.txt.

    cd yb-btc-sim && SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 SCAN_ORACLE=pyth uv run python scans/opt_cma/results/hold_ramp_trace.py
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib")]
OUT = HERE / "hold-ramp" / "traces"
PICKS = {"g40c11": "minhold-mix-y2026-v14-f25w-live", "g23c13": "minhold-w25-y2026-v14-f25w-live"}
VARIANTS = [("binary hold", 0.0, 0.0), ("tanh ramp 2%", 4.0, 0.02), ("linear ramp 5%", 1.0, 0.05),
            ("quadratic ramp 5%", 2.0, 0.05)]


def main() -> None:
    import pps_trace as T
    T.OUT = OUT.resolve()
    orig = T.candidates
    lines = [f"{'setting':28s} {'hours moving':>12s} {'max 1 h':>8s} {'h > 1%':>6s} {'h > 2%':>6s} {'max 6 h':>8s} "
             f"{'end pps':>8s} {'peak TRD':>8s}"]
    for who, run in PICKS.items():
        for lab, shape, ramp in VARIANTS:
            def cands(r, at="best", shape=shape, ramp=ramp):
                n, (c, lv) = orig(r, at)
                v = {**c, "pool.hold_shape": shape, "pool.hold_ramp": ramp}
                return n, [v, {**v}]  # the second column unused
            T.candidates = cands
            f = T.simulate(run, "real", 0, "chosen")
            z = np.load(f)
            s = np.log(z["c0_scale"])
            d = np.abs(np.diff(s))
            d6 = np.abs(s[6:] - s[:-6])
            trd = 1 - z["c0_redeem"] / z["c0_pps"]
            lines.append(f"{who + ' ' + lab:28s} {np.mean(d > 1e-6):12.0%} {d.max():8.2%} {np.sum(d > .01):6d} "
                         f"{np.sum(d > .02):6d} {d6.max():8.2%} {z['c0_pps'][-1]:8.4f} {trd.max():8.1%}")
            f.rename(f.with_name(f"{who}-{lab.replace(' ', '-').replace('%', 'pct')}.npz"))
            print(lines[-1], flush=True)
    (HERE / "hold-ramp" / "trace-summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
