"""The walk-forward table of the per-year runs: results/years/driver-years-{f4,gena,real}-y<year>.npz (validate-chain.sh)
-> results/years/walk-forward.txt.

Rows: the parameters (each year's best point, f4-drv's best, live), each at its own base fee (fixed, not solved; live at
30 bp). Columns: the held-out paths of each year: F4 (seeds 4001-5000), same-year Generator A (seeds 2001-2500) and
the real tape. Per cell the score (median gm60 less the peg expense), gm60 median and mean APY at fundamental value
(yb_apy), and the weekly tail (the mean of the worst 10% of each path's worst-week mean TRD) as x live on the same
paths. Then the walk-forward reading: in each year, the previous year's parameters against that year's own (in-sample)
and against the fixed f4-drv best.

  uv run python scans/opt_cma/years_table.py
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DIR = HERE / "results" / "years"
YEARS = (2024, 2025, 2026)
SOURCES = (("f4", "F4"), ("gena", "Gen A"), ("real", "real"))
OBJ_KEY = {"gm60_adj": "gm60_adj_med", "gm60": "gm60_med", "trd_adj": "apr"}


def at_fee(v, fees, f):
    return float(np.interp(np.log(f), np.log(fees), v))


def read(src: str, year: int) -> dict | None:
    f = DIR / f"driver-years-{src}-y{year}.npz"
    if not f.exists():
        return None
    z = np.load(f, allow_pickle=False)
    fees, own, obj = list(map(float, z["fees"])), z["own_fee"], OBJ_KEY[str(z["objective"])]
    live_q = float(z["cap"]) / float(z["mask_rel"])
    out = {}
    for i, name in enumerate(str(s) for s in z["names"]):
        run = re.search(r"\((\S+)\)$", name).group(1)
        a = lambda k: at_fee(z[f"cell_{k}"][i], fees, own[i])  # noqa: E731
        out[run] = {"score": a(obj), "gm60": a("gm60_med"), "apy": a("apy"), "tail": a("q") / live_q,
                    "fee": float(own[i]), "name": name}
    out["live"] = {"score": float(z[f"live_{obj}"]), "gm60": float(z["live_gm60_med"]), "apy": float(z["live_apy"]),
                   "tail": 1.0, "fee": 0.003, "name": "live"}
    return out


def main() -> None:
    R = {(s, y): read(s, y) for s, _ in SOURCES for y in YEARS}
    rows = [r for r in ("y2024", "y2025", "y2026", "f4-drv", "live") if any(d and r in d for d in R.values())]
    names = {}
    for d in R.values():
        for r in rows:
            if d and r in d:
                names.setdefault(r, d[r]["name"])
    lines = ["Per-year runs, walk-forward: each parameter set at its own fixed fee (live 30 bp) on each year's held-out "
             "paths", ""]
    for r in rows:
        lines.append(f"  {r:7s} {names[r]}" + (f", {next(d[r]['fee'] for d in R.values() if d and r in d) * 1e4:.1f} bp"
                                                if r != "live" else ", 30 bp"))
    for key, label, f in (("score", "score (median gm60 less the peg expense), %", "{:6.2f}"),
                          ("gm60", "gm60 median, %", "{:6.2f}"), ("apy", "mean APY at fundamental value, %", "{:6.2f}"),
                          ("tail", "weekly tail, x live", "{:6.2f}")):
        lines += ["", label, f"{'':8s}" + "".join(f"{f'{n} {y}':>12s}" for y in YEARS for _, n in SOURCES)]
        for r in rows:
            cells = []
            for y in YEARS:
                for s, _ in SOURCES:
                    d = R[(s, y)]
                    v = d[r][key] * (1 if key == "tail" else 100) if d and r in d else np.nan
                    cells.append(f"{f.format(v):>12s}")
            lines.append(f"{r:8s}" + "".join(cells))
    lines += ["", "walk-forward: score in year Y of the previous year's parameters, against year Y's own (in-sample) "
              "and the fixed f4-drv best, %"]
    for y in YEARS[1:]:
        for s, n in SOURCES:
            d = R[(s, y)]
            if not d or f"y{y - 1}" not in d or f"y{y}" not in d:
                continue
            prev, own, fixed = d[f"y{y - 1}"]["score"], d[f"y{y}"]["score"], d.get("f4-drv", {}).get("score", np.nan)
            lines.append(f"  {y} {n:6s} previous year's {prev * 100:6.2f}   own {own * 100:6.2f}   fixed f4-drv "
                         f"{fixed * 100:6.2f}   live {d['live']['score'] * 100:6.2f}   previous - fixed "
                         f"{(prev - fixed) * 100:+.2f}")
    out = DIR / "walk-forward.txt"
    out.write_text("\n".join(lines) + "\n")
    print(out.read_text())


if __name__ == "__main__":
    main()
