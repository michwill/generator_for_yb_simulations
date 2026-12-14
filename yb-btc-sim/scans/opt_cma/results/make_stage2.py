"""Stage 2 of a global scan: one short CMA-ES search per start point of a stage-1 map (<map>/starts-<floor>.json,
map_basins.py), for each floor, as the floor's single-start template run otherwise, but from the basin's best point with
--sigma0 0.1 and 50 generations. Writes <prefix>-f<20|25>w-s<k>/{launch,validate-chain}.sh and the chain, and prints
the run names for driver.py COMPARE_RUNS.

    # the sqrt(trd_50 x trd_90) scan (user request, 2026-12-14; the defaults):
    python scans/opt_cma/results/make_stage2.py
    # the best-90% scan (user request, 2026-12-14):
    python scans/opt_cma/results/make_stage2.py --map minbody-map-y2026-v14-b90 --prefix minbody-ms-y2026-b90-v14 \
        --template-f20 minbody-y2026-b90-v14-f4only-f20w --template-f25 minbody-y2026-b90-v14-f4only-f25w \
        --chain night11-2026-12-14.sh
    # the worst-35% scan (user request, 2026-12-14): the best-90% templates with the objective replaced, plus a start
    # from live (s0, sigma0 0.2):
    python scans/opt_cma/results/make_stage2.py --map mintail35-map-y2026-v14 --prefix mintail35-ms-y2026-v14 \
        --template-f20 minbody-y2026-b90-v14-f4only-f20w --template-f25 minbody-y2026-b90-v14-f4only-f25w \
        --mask-stat cvar --mask-q 65 --with-live --chain night12-2026-12-14.sh
    # the best-85% scan (user request, 2026-12-14), queued after night12, installing the staged driver.py first:
    python scans/opt_cma/results/make_stage2.py --map minbody-map-y2026-v14-b85 --prefix minbody-ms-y2026-b85-v14 \
        --template-f20 minbody-y2026-b90-v14-f4only-f20w --template-f25 minbody-y2026-b90-v14-f4only-f25w \
        --mask-stat body --mask-q 85 --with-live --chain night13-2026-12-15.sh \
        --after "night12-2026-12-14.log:night12 done" --install-staged staged-night13
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib")]


def main() -> None:
    from space import mask_label
    ap = argparse.ArgumentParser()
    ap.add_argument("--map", default="mingeo-map-y2026-v14")
    ap.add_argument("--prefix", default="mingeo-ms-y2026-v14")
    ap.add_argument("--template-f20", default="mingeo-y2026-v14-f4only-f20w")
    ap.add_argument("--template-f25", default="mingeo-y2026-v14-f4only-f25w")
    ap.add_argument("--chain", default="night10-2026-12-14.sh")
    ap.add_argument("--generations", type=int, default=50)
    ap.add_argument("--sigma0", type=float, default=0.1)
    ap.add_argument("--mask-stat", default="", help="replace the template's objective (with --mask-q)")
    ap.add_argument("--mask-q", type=float, default=0.0)
    ap.add_argument("--with-live", action="store_true", help="also a run from live (s0), at --live-sigma0")
    ap.add_argument("--live-sigma0", type=float, default=0.2)
    ap.add_argument("--after", default="", help="LOG:TEXT -- the chain first waits until results/LOG contains TEXT")
    ap.add_argument("--install-staged", default="",
                    help="then copies this directory (under ~/generator_for_yb_simulations) over scans/opt_cma/")
    a = ap.parse_args()
    mp = HERE / a.map
    cfg = json.loads((mp / "config.json").read_text())
    what = mask_label(cfg["mask_q"], cfg["mask_stat"])
    if a.mask_stat and (a.mask_stat, a.mask_q) != (cfg["mask_stat"], cfg["mask_q"]):
        raise SystemExit(f"--mask-stat/--mask-q {a.mask_stat} {a.mask_q:g} differ from the map's {cfg['mask_stat']} "
                         f"{cfg['mask_q']:g}")
    cfg0 = json.loads((HERE / a.template_f20 / "config.json").read_text())  # the templates' own objective
    runs = []
    for fl, tmpl in ((0.02, a.template_f20), (0.025, a.template_f25)):
        st = json.loads((mp / f"starts-{fl:g}.json").read_text())
        tag = "f20w" if fl == 0.02 else "f25w"
        starts = list(enumerate(zip(st["starts"], st["describe"]), 1))
        if a.with_live:
            starts = [(0, (None, "live"))] + starts
        for k, (u, desc) in starts:
            name = f"{a.prefix}-{tag}-s{k}"
            d = HERE / name
            d.mkdir(exist_ok=True)
            s = (HERE / tmpl / "launch.sh").read_text()
            head = s[s.index("# " + tmpl):s.index("cd ~/generator_for_yb_simulations")]
            sig = a.live_sigma0 if u is None else a.sigma0
            where = ("live (the single-start for comparison)" if u is None else
                     f"basin {k} of the\n# stage-1 map ({a.map}, map_basins.py), its best point:\n#   {desc}")
            s = s.replace(head, f"# {name} (user request, 2026-12-14): stage 2 of the global scan, start {k} "
                                f"at the {fl:.1%} floor: CMA-ES from {where}\n"
                                f"# Otherwise as {tmpl}: minimise {what} on F4 v14 alone,\n# worst 25% within "
                                f"live's; sigma0 {sig:g}, {a.generations} generations.\n")
            s = s.replace(f"--run {tmpl} ", f"--run {name} ")
            reps = [("--sigma0 0.2 ", f"--sigma0 {sig:g} "), ("--generations 100 ", f"--generations {a.generations} ")]
            if a.mask_stat:
                reps.append((f"--mask-q {cfg0['mask_q']:g} --mask-stat {cfg0['mask_stat']} ",
                             f"--mask-q {a.mask_q:g} --mask-stat {a.mask_stat} "))
            for old, new in reps:
                assert s.count(old) == 1, old
                s = s.replace(old, new)
            if u is not None:
                s = s.rstrip("\n") + f" \\\n  --start-u {u}\n"
            (d / "launch.sh").write_text(s)
            v = (HERE / tmpl / "validate-chain.sh").read_text().replace(tmpl, name)
            if a.mask_stat:
                v = v.replace(f"the lowest {cfg0['mask_stat']} ", f"the lowest {what.removeprefix('the ')} ")
            (d / "validate-chain.sh").write_text(v)
            runs.append(name)
    tag = a.chain.split("-")[0]
    wait = ""
    if a.after:
        log, text = a.after.split(":", 1)
        wait = (f'until grep -q "{text}" {log} 2>/dev/null; do sleep 300; done\n'
                f'echo "$(date -u +%H:%M) {log}: {text}"\n')
    if a.install_staged:
        wait += (f"cp -v ~/generator_for_yb_simulations/{a.install_staged}/* ../ && "
                 f'echo "$(date -u +%H:%M) installed {a.install_staged}"\n')
    (HERE / a.chain).write_text(f"""#!/usr/bin/env bash
# User request, 2026-12-14: stage 2 of the global scan for {what} on F4 v14 alone:
# one short CMA-ES search per basin of the stage-1 map ({a.map}) at each floor, each followed by its validate-chain.sh.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
{wait}for RUN in {' '.join(runs)}; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || {{ echo "$(date -u +%H:%M) $RUN search failed"; continue; }}
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) {tag} done"
""")
    print("\n".join(runs))


if __name__ == "__main__":
    main()
