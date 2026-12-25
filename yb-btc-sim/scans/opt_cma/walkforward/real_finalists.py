"""The real tape for every candidate of each M-chain pick step (6 finalists + live), from M's own state at that
decision (the chain's wf-real settings), into walkforward-m189/fin-real-<lab>; one blade per half-year."""
import json, os, sys
from argparse import Namespace
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
R = Path.home() / "generator_for_yb_simulations/yb-btc-sim"
sys.path[:0] = [str(R / "scans/opt_cma"), str(R / "scans/lib"), str(R / "scans/opt_cma/walkforward")]
import walkforward as W
RES = R / "scans/opt_cma/results"
LABS = [f"{y}-{m}" for y in range(2020, 2027) for m in ("01", "07")]
HOSTS = "blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-a9,blade-a10,blade-b1,blade-b2,blade-b3,blade-b4,blade-b5,blade-b6".split(",")
def one(k):
    lab = LABS[k]
    cands = json.loads((RES / f"wf-m189-fit-{lab}/pick/gen.json").read_text())["candidates"]
    wf = {kk: v for kk, v in json.loads((W.OUT / f"wf-real-{lab}/gen.json").read_text())["wf"].items() if kk not in ("dump_ts", "dump_dir")}
    a = Namespace(hosts=HOSTS[k], procs=8, workers=16, local=False)
    out = W.evaluate(f"fin-real-{lab}", cands, wf, [0], a)
    return f"{lab}: {len(cands)} candidates -> {out}"
with ThreadPoolExecutor(len(LABS)) as ex:
    for r in ex.map(one, range(len(LABS))):
        print(r, flush=True)
