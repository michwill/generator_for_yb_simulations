"""Smoke test of the extended source: one same-year Generator A path per year, against that year's real BTC.

For each year Y (2018 .. 2026) the window starts on the Monday on or before 1 January and runs whole weeks to the end
of the year (2026: to the last whole week before the data end); donors come from year Y only. Prints the fit and path
times, then for the generated and the real year: annualised volatility of hourly returns, the deepest 72 h fall, the
deepest 30-day fall, and the eligible donor counts of the first blocks.

  usage (cluster): GENA_SOURCE=extended PYTHONPATH=<dir holding calendar_blocks> python try_years.py [--seeds 3]
"""
from __future__ import annotations

import argparse
import time
from datetime import datetime, timedelta, timezone

import numpy as np

from calendar_blocks import generate
from calendar_blocks import _constants as C
from calendar_blocks._source import default_source

assert C.EXTENDED, "set GENA_SOURCE=extended"
DAY = 86400


def window(year: int) -> tuple[int, int]:
    jan1 = datetime(year, 1, 1, tzinfo=timezone.utc)
    start = jan1 - timedelta(days=jan1.weekday())
    end = min(datetime(year + 1, 1, 1, tzinfo=timezone.utc), datetime.fromtimestamp(C.HISTORY_END - DAY, timezone.utc))
    weeks = (end - start).days // 7
    return int(start.timestamp()), min(weeks * 7, C.EXTENDED_MAX_DAYS)


def stats(close: np.ndarray) -> tuple[float, float, float]:
    """close: one price per second. Volatility of hourly log returns (annualised), deepest 72 h and 30-day falls."""
    h = np.log(close[::3600])
    vol = float(np.std(np.diff(h)) * np.sqrt(24 * 365))
    def deepest(n: int) -> float:
        # the deepest fall from a high within the last n hours
        worst = 0.0
        for i in range(n, len(h)):
            worst = min(worst, h[i] - h[i - n:i + 1].max())
        return float(np.expm1(worst))
    return vol, deepest(72), deepest(720)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=1)
    ap.add_argument("--years", default="2018-2026")
    args = ap.parse_args()
    y0, y1 = map(int, args.years.split("-"))
    src = default_source()
    print(f"source t0 {datetime.fromtimestamp(C.T0, timezone.utc)}, end {datetime.fromtimestamp(C.HISTORY_END, timezone.utc)}")
    print("year  days  fit s  path s | vol  72h-fall  30d-fall (generated, seed 0..)  | real")
    for year in range(y0, y1 + 1):
        origin, days = window(year)
        t = time.time()
        paths = []
        for s in range(args.seeds):
            paths.append(generate(origin, days, s, donors="same-year"))
            if s == 0:
                t_fit = time.time() - t
        t_path = (time.time() - t - t_fit) / max(1, args.seeds - 1) if args.seeds > 1 else float("nan")
        gen = [stats(p.close[:, 0]) for p in paths]
        real = stats(src.read(origin, origin + days * DAY + 1)[:, 0])
        donors = [b["eligible_donors"] for b in paths[0].lineage["blocks"][:4]]
        g = "  ".join(f"{v:.2f} {a:+.0%} {b:+.0%}" for v, a, b in gen)
        print(f"{year}  {days}  {t_fit:5.1f}  {t_path:5.1f} | {g} | {real[0]:.2f} {real[1]:+.0%} {real[2]:+.0%}  donors {donors}",
              flush=True)


if __name__ == "__main__":
    main()
