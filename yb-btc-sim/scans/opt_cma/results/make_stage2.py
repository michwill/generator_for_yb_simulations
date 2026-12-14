"""Stage 2 of the global scan (user request, 2026-12-14): one short CMA-ES search per start point of the stage-1 map
(mingeo-map-y2026-v14/starts-<floor>.json, map_basins.py), for each floor, as the single-start mingeo runs otherwise
(F4 v14 alone, sqrt(trd_50 x trd_90), worst 25% within live's), but from the basin's best point with --sigma0 0.1 and
50 generations. Writes mingeo-ms-y2026-v14-f<20|25>w-s<k>/{launch,validate-chain}.sh and the chain night10-*.sh, and
prints the run names for driver.py COMPARE_RUNS.

    python scans/opt_cma/results/make_stage2.py [--generations 50 --sigma0 0.1]
"""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAP = HERE / "mingeo-map-y2026-v14"
TEMPLATE = {0.02: "mingeo-y2026-v14-f4only-f20w", 0.025: "mingeo-y2026-v14-f4only-f25w"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--generations", type=int, default=50)
    ap.add_argument("--sigma0", type=float, default=0.1)
    a = ap.parse_args()
    runs = []
    for fl, tmpl in TEMPLATE.items():
        st = json.loads((MAP / f"starts-{fl:g}.json").read_text())
        tag = "f20w" if fl == 0.02 else "f25w"
        for k, (u, desc) in enumerate(zip(st["starts"], st["describe"]), 1):
            name = f"mingeo-ms-y2026-v14-{tag}-s{k}"
            d = HERE / name
            d.mkdir(exist_ok=True)
            s = (HERE / tmpl / "launch.sh").read_text()
            head = s[s.index("# " + tmpl):s.index("cd ~/generator_for_yb_simulations")]
            s = s.replace(head, f"# {name} (user request, 2026-12-14): stage 2 of the global scan, start {k} of "
                                f"{len(st['starts'])} at the {fl:.1%} floor: CMA-ES from\n# basin {k} of the "
                                f"stage-1 map (mingeo-map-y2026-v14, map_basins.py), its best point:\n#   {desc}\n"
                                f"# Otherwise as {tmpl}: sqrt(trd_50 x trd_90) on F4 v14 alone, worst 25% within "
                                f"live's; sigma0 {a.sigma0:g}, {a.generations} generations.\n")
            s = s.replace(f"--run {tmpl} ", f"--run {name} ")
            for old, new in (("--sigma0 0.2 ", f"--sigma0 {a.sigma0:g} "),
                             ("--generations 100 ", f"--generations {a.generations} ")):
                assert s.count(old) == 1, old
                s = s.replace(old, new)
            s = s.rstrip("\n") + f" \\\n  --start-u {u}\n"
            (d / "launch.sh").write_text(s)
            (d / "validate-chain.sh").write_text((HERE / tmpl / "validate-chain.sh").read_text().replace(tmpl, name))
            runs.append(name)
    chain = HERE / "night10-2026-12-14.sh"
    chain.write_text(f"""#!/usr/bin/env bash
# User request, 2026-12-14: stage 2 of the global scan for sqrt(trd_50 x trd_90) on F4 v14 alone: one short CMA-ES search
# per basin of the stage-1 map (mingeo-map-y2026-v14) at each floor, each followed by its validate-chain.sh.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in {' '.join(runs)}; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || {{ echo "$(date -u +%H:%M) $RUN search failed"; continue; }}
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night10 done"
""")
    print("\n".join(runs))


if __name__ == "__main__":
    main()
