"""Generator A (before-start donors) on 112-day windows from Mondays every 4 weeks, 2024-11-04 .. 2026-06-15: hourly BTC
log closes of 20 seeds per start, the real window (with its 30 prior days) and per-path lineage summaries."""
import multiprocessing as mp, os, sys, time
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../../generator_a"))
from calendar_blocks import generate
from calendar_blocks._source import default_source

DAY, H = 86400, 112 * 24
STARTS = [1730678400 + 28 * DAY * k for k in range(22)]
SEEDS = range(20)


def one(start):
    src = default_source()
    real = np.log(src.read(start - 720 * 3600, start + H * 3600 + 1, step=3600)[:, 0])
    gen, cont, week, drift = [], [], [], []
    for s in SEEDS:
        p = generate(start, 112, s, "before-start")
        gen.append(np.log(p.close[::3600, 0]))
        b = p.lineage["blocks"]
        cont.append(np.mean([x["continuation"] for x in b if x["continuation_eligible"]]))
        week.append(p.lineage["max_single_source_week_share"])
        drift.append(p.lineage["fitted_parameters"]["drift_per_second"][0])
        assert abs(gen[-1][0] - real[720]) < 1e-12
    return start, real, np.array(gen), np.array(cont), np.array(week), np.array(drift)


if __name__ == "__main__":
    t = time.time()
    with mp.get_context("fork").Pool(8) as pool:
        out = sorted(pool.map(one, STARTS), key=lambda r: r[0])
    np.savez(sys.argv[1], starts=np.array([r[0] for r in out]), real=np.array([r[1] for r in out]),
             gen=np.array([r[2] for r in out]), cont=np.array([r[3] for r in out]), week=np.array([r[4] for r in out]),
             drift=np.array([r[5] for r in out]))
    print(f"{len(out)} starts x {len(SEEDS)} seeds in {time.time() - t:.0f} s")
