"""
Head-to-Head Benchmark: Strict SYNONT Discrete Corridor vs. Phenomenological F4 v17 vs. Real BTCUSDT
====================================================================================================
Runs on the `synont-discrete-corridor` branch to test how the zero-ODE, zero-S2F,
zero-GARCH/IG, zero-bolted-cascade SYNONT prototype compares to real BTCUSDT
(2017-2026) and F4 v17 across microstructure, volatility clustering, fast moves,
yearly crash depth, macro cycle timing, and the Aug 22 -> Dec 20, 2026 hindcast.
"""
import time
from datetime import datetime, timezone
from multiprocessing import Pool

import numpy as np
from scipy.stats import kurtosis

from f4_oscillator_generator import F4StepOscillatorGenerator
from synont_corridor_generator import SynontCorridorGenerator, HALVING2_UTC
from future_btc_shadow import load_real_btc_up_to_now


def compute_metrics(p: np.ndarray) -> dict:
    lp = np.log(np.maximum(p, 1e-12))
    r1 = np.diff(lp)
    out = {}
    out["ann_vol"] = float(np.std(r1) * np.sqrt(8766.0) * 100.0)
    out["kurt_1h"] = float(kurtosis(r1))
    r6 = lp[6:] - lp[:-6]
    r24 = lp[24:] - lp[:-24]
    r72 = lp[72:] - lp[:-72]
    r168 = lp[168:] - lp[:-168]
    r720 = lp[720:] - lp[:-720]
    out["kurt_24h"] = float(kurtosis(r24[::24]))
    out["kurt_1w"] = float(kurtosis(r168[::168]))
    v1 = float(np.var(r1))
    for k, arr in [(6, r6), (24, r24), (72, r72), (168, r168), (720, r720)]:
        out[f"vr_{k}"] = float(np.var(arr) / (k * v1))
    a = np.abs(r1) - np.mean(np.abs(r1))
    den = float(np.dot(a, a))
    out["acf24"] = float(np.dot(a[:-24], a[24:]) / den)
    out["acf168"] = float(np.dot(a[:-168], a[168:]) / den)

    yrs = len(r1) / 8766.0

    def count_events(arr, thr, sep_h=336):
        idxs = np.where(arr >= thr)[0]
        cnt, last = 0, -10**9
        for ix in idxs:
            if ix - last >= sep_h:
                cnt += 1
                last = ix
        return cnt / yrs

    out["up6_5"] = count_events(np.exp(r6) - 1.0, 0.05, 336)
    out["dn6_5"] = count_events(1.0 - np.exp(r6), 0.05, 336)
    out["up72_20"] = count_events(np.exp(r72) - 1.0, 0.20, 336)
    out["dn72_20"] = count_events(1.0 - np.exp(r72), 0.20, 336)
    # Deepest 30d drawdown across entire 9-year tape & average per-year deepest 30d dd
    n_yrs = int(len(p) // 8766)
    dd30_yrs = []
    vol_yrs = []
    for y in range(n_yrs):
        seg = p[y * 8766 : (y + 1) * 8766]
        # 30d rolling max drawdown inside year
        hi30 = np.array([seg[max(0, j - 720) : j + 1].max() for j in range(0, len(seg), 6)])
        px6 = seg[::6]
        dd30_yrs.append(float(np.max(1.0 - px6 / hi30)) * 100.0)
        vol_yrs.append(float(np.std(np.diff(np.log(seg))) * np.sqrt(8766.0) * 100.0))
    out["dd30_yr_med"] = float(np.median(dd30_yrs))
    out["dd30_yr_max"] = float(np.max(dd30_yrs))
    out["dd30_yr_min"] = float(np.min(dd30_yrs))
    out["dd30_spread"] = out["dd30_yr_max"] - out["dd30_yr_min"]
    out["vol_y0"] = vol_yrs[0] if vol_yrs else 0.0
    out["vol_y_last"] = vol_yrs[-1] if vol_yrs else 0.0
    return out


_I0 = 0
_I1 = 0
_NFULL = 0


def _init_w(i0, i1, nfull):
    global _I0, _I1, _NFULL
    _I0, _I1, _NFULL = i0, i1, nfull


def _run_synont(seed):
    g = SynontCorridorGenerator()
    p = g.generate(n_steps=_NFULL, seed=seed)["prices"]
    s = compute_metrics(p[_I0 : _I1 + 1])
    H3, H4 = 33650, 68215
    for ep, (a, b) in enumerate([(0, H3), (H3, H4), (H4, _I1)]):
        sl = p[a:b]
        ipk = int(np.argmax(sl))
        itr = int(ipk + np.argmin(sl[ipk:]))
        s[f"ep{ep}_pk_m"] = ipk / 730.5
        s[f"ep{ep}_pk_x"] = sl[ipk] / sl[0]
        s[f"ep{ep}_dd"] = 1.0 - sl[itr] / sl[ipk]
        s[f"ep{ep}_tr_m"] = itr / 730.5
        s[f"ep{ep}_end"] = sl[-1]
    return s


def _run_v17(seed):
    g = F4StepOscillatorGenerator()
    p = g.generate(n_steps=_NFULL, seed=seed)["prices"]
    s = compute_metrics(p[_I0 : _I1 + 1])
    H3, H4 = 33650, 68215
    for ep, (a, b) in enumerate([(0, H3), (H3, H4), (H4, _I1)]):
        sl = p[a:b]
        ipk = int(np.argmax(sl))
        itr = int(ipk + np.argmin(sl[ipk:]))
        s[f"ep{ep}_pk_m"] = ipk / 730.5
        s[f"ep{ep}_pk_x"] = sl[ipk] / sl[0]
        s[f"ep{ep}_dd"] = 1.0 - sl[itr] / sl[ipk]
        s[f"ep{ep}_tr_m"] = itr / 730.5
        s[f"ep{ep}_end"] = sl[-1]
    return s


_P_PRE_AUG = None


def _init_aug(p_pre):
    global _P_PRE_AUG
    _P_PRE_AUG = p_pre


def _run_aug_synont(seed):
    g = SynontCorridorGenerator()
    st = g.infer_state_from_history(_P_PRE_AUG, history_end_utc="2026-08-22T00:00:00Z", seed=seed)
    return g.generate(
        n_steps=120 * 24,
        initial_price=st["initial_price"],
        seed=seed + 5000,
        hours_into_cycle=st["start_hours_into_cycle"],
        initial_state=st,
    )["prices"]


def main():
    t0 = time.time()
    g0 = SynontCorridorGenerator()
    o0 = g0.generate(n_steps=91600, seed=42)
    print(f"SYNONT Corridor single 10.5-yr path runtime: {time.time() - t0:.2f}s (start ${o0['prices'][0]:,.0f} -> end ${o0['prices'][-1]:,.0f})")

    t_real, p_real = load_real_btc_up_to_now(fetch_live=False)
    i0 = int(round((t_real[0] - HALVING2_UTC.timestamp()) / 3600.0))
    i1 = int(round((t_real[-1] - HALVING2_UTC.timestamp()) / 3600.0))
    n_full = i1 + 10

    real_s = compute_metrics(p_real)

    N_PATHS = 48
    with Pool(8, initializer=_init_w, initargs=(i0, i1, n_full)) as pool:
        syn_rows = pool.map(_run_synont, range(100, 100 + N_PATHS))
        v17_rows = pool.map(_run_v17, range(100, 100 + N_PATHS))

    print(f"\n=== HEAD-TO-HEAD BENCHMARK (N={N_PATHS} paths, 2017-08-17 -> 2026-12-09) ===")
    keys = [
        "ann_vol", "vol_y0", "vol_y_last",
        "kurt_1h", "kurt_24h", "kurt_1w",
        "vr_6", "vr_24", "vr_72", "vr_168", "vr_720",
        "acf24", "acf168",
        "up6_5", "dn6_5", "up72_20", "dn72_20",
        "dd30_yr_min", "dd30_yr_med", "dd30_yr_max", "dd30_spread",
    ]
    print(f"{'Metric':12s} | {'Real BTC':>9s} | {'SYNONT':>10s} {'[p10 - p90]':>17s} | {'F4 v17':>9s}")
    print("-" * 72)
    for k in keys:
        sv = np.array([r[k] for r in syn_rows])
        fv = np.array([r[k] for r in v17_rows])
        print(
            f"{k:12s} | {real_s[k]:9.3f} | {np.median(sv):10.3f} [{np.percentile(sv,10):6.2f} - {np.percentile(sv,90):6.2f}] | {np.median(fv):9.3f}"
        )

    print("\n=== MACRO EPOCH TRAJECTORIES (SYNONT Corridor vs F4 v17 vs Real BTC) ===")
    real_ep = [
        ("Ep0 H2->H3 (2016-20)", "pk@17.3m (30.5x) | DD -84% @29.2m | end $ 8,700"),
        ("Ep1 H3->H4 (2020-24)", "pk@18.0m ( 7.9x) | DD -77% @30.3m | end $64,000"),
        ("Ep2 H4->now(2024-26)", "pk@17.6m ( 2.0x) | DD -67% @31.5m | end $46,400"),
    ]
    for ep, (lbl, rtxt) in enumerate(real_ep):
        spkm = np.median([r[f"ep{ep}_pk_m"] for r in syn_rows])
        spkx = np.median([r[f"ep{ep}_pk_x"] for r in syn_rows])
        sdd = np.median([r[f"ep{ep}_dd"] for r in syn_rows]) * 100
        strm = np.median([r[f"ep{ep}_tr_m"] for r in syn_rows])
        send = np.median([r[f"ep{ep}_end"] for r in syn_rows])
        fpkm = np.median([r[f"ep{ep}_pk_m"] for r in v17_rows])
        fpkx = np.median([r[f"ep{ep}_pk_x"] for r in v17_rows])
        fdd = np.median([r[f"ep{ep}_dd"] for r in v17_rows]) * 100
        ftrm = np.median([r[f"ep{ep}_tr_m"] for r in v17_rows])
        fend = np.median([r[f"ep{ep}_end"] for r in v17_rows])
        print(f"{lbl}:")
        print(f"  Real   : {rtxt}")
        print(f"  SYNONT : pk@{spkm:4.1f}m ({spkx:4.1f}x) | DD -{sdd:2.0f}% @{strm:4.1f}m | end ${send:6,.0f}")
        print(f"  F4 v17 : pk@{fpkm:4.1f}m ({fpkx:4.1f}x) | DD -{fdd:2.0f}% @{ftrm:4.1f}m | end ${fend:6,.0f}")

    # Aug 22 -> Dec 20, 2026 causal hindcast (200 paths)
    t_cut = int(datetime(2026, 8, 22, tzinfo=timezone.utc).timestamp())
    p_pre = p_real[t_real <= t_cut]
    with Pool(8, initializer=_init_aug, initargs=(p_pre,)) as pool:
        P_aug = np.array(pool.map(_run_aug_synont, range(500, 700)))
    mins = P_aug.min(axis=1)
    ends = P_aug[:, -1]
    print(f"\n=== AUG 22 -> DEC 20, 2026 CAUSAL HINDCAST (SYNONT Corridor, N=200 from ${p_pre[-1]:,.0f}) ===")
    print(f"4m-min med ${np.median(mins):,.0f} [p05 ${np.percentile(mins,5):,.0f}, p10 ${np.percentile(mins,10):,.0f}] | P(min <= $41,320) = {100*np.mean(mins<=41320):.1f}%  (v17: 2.8-4.0%)")
    print(f"4m-end med ${np.median(ends):,.0f} [p05 ${np.percentile(ends,5):,.0f}, p10 ${np.percentile(ends,10):,.0f}] | P(end <= $46,399) = {100*np.mean(ends<=46399):.1f}%  (v17: 0.4-0.6%)")


if __name__ == "__main__":
    main()
