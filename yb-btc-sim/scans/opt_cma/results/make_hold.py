"""Searches with hold-and-release free (user request, 2026-12-16, after hold_check.py and hold_round2.py): the 13 settings
of the global scans plus hold_gap (0-2%) and hold_up (1-20%), minimising sqrt(the mean of the worst 35% x the mean of the
best 90%) of the weekly TRD at the 2% and 2.5% floors, F4 v14 alone. Each floor from live and from round 2's best pick
there (g44c9 at 2%, g47c2 at 2.5%), all starting with the hold at 0.1% / 5% (round 2's best region); live sigma0 0.2, the
picks 0.1. Writes minhold-mix-y2026-v14-f<20|25>w-<start>/{launch,validate-chain}.sh and results/night17-2026-12-16.sh.
With "floors" (user request, 2026-12-16, for consistency): the same at the 1.5% and 3% floors, each from live (hold at
0.1% / 5%) and from the nearest hold pick (the 2% run's pick for 1.5%, g40c11 for 3%; their own hold), into
minhold-mix-y2026-v14-f<15|30>w-<start> and results/night18-2026-12-16.sh.

With "tails" (user request, 2026-12-16, after metric_snr.py): the 2.5% floor with the objective the mean of the worst 25%
and, for comparison, of the worst 10% (the statistics that told the hold picks apart best), each from live (hold at 0.1%
/ 5%) and from g40c11, into minhold-w25|w10-y2026-v14-f25w-<start> and results/night19-2026-12-16.sh (it waits for
night18 to end).

With "tails2" (user request, 2026-12-16): the same with the worst 15% and the worst 20%, into results/night20-2026-12-16.sh
(it waits for night19 to end).

With "ramp" (user request, 2026-12-17, after the tails): ONE run with the linear ramps after both thresholds free
(hold_shape fixed at 5; hold_ramp, hold_ramp_down searched; 17 settings), minimising sqrt(worst 35% x best 90%) so the
run-up discount counts, at the 2.5% floor, from the highest-yield hold pick g49c15 (worst 10%, 28 bp) with an upward
ramp of 2% and none downward: minhold-ramp-mix-y2026-v14-f25w-g49c15 and results/night21-2026-12-17.sh.

With "v15" (user request, 2026-12-17, after the generator update): the hold searches on F4 v15 (SCAN_F4=v15), the mixed
metric at the 2.5% floor, from live (hold at 0.1% / 5%) and from g40c11, no ramp, 48 paths per blade in the search:
minhold-mix-y2026-v15-f25w-{live,g40c11} and results/night22-2026-12-17.sh.

With "enable" (user request, 2026-12-17): the v15 search from live again with the hold switch on (--fixed hold_enable=1,
patches/*-hold-enable.patch), so a release gap of 0 means release at once rather than the hold off (the cliff at the
optimum): minhold-en-mix-y2026-v15-f25w-live and results/night23-2026-12-17.sh.

With "floors15" (user request, 2026-12-17): the same search (hold switch on, mixed metric, from live) at score floors of
3, 3.5, 4 and 5%, to see the yields and TRDs at each: minhold-en-mix-y2026-v15-f<30|35|40|50>w-live and
results/night24-2026-12-17.sh.

With "floors15b" (user request, 2026-12-17): the same at 2% and 1.5%, minhold-en-mix-y2026-v15-f<20|15>w-live and
results/night25-2026-12-17.sh (it waits for night24 to end).

With "soft" (user idea, 2026-12-18): the smooth score floor (optimize.py --floor-soft): minimise the mixed metric x
(1 + 0.1 softplus((2% - score) / 0.25%)), which lands near a 2.5% score; the pick stage the same on 4000 fresh paths
(6001-10000); then the untouched test set (test_set.py) for the pick, g48c4, g43c15, g48c11 and g46c3:
minhold-soft-mix-y2026-v15-f25s-live and results/night27-2026-12-18.sh.

With "softscan" (user request, 2026-12-18): the smooth-floor search at targets 1.5, 2, 3, 3.5, 4 and 5% (centre 0.5%
below each), the pick stage saving its per-path data; then the 14 picks (smooth and hard floors) on the test set and the
picks' stability (floor_stability.py): minhold-soft-mix-y2026-v15-f<15|20|30|35|40|50>s-live, results/night28-2026-12-18.sh.

    python scans/opt_cma/results/make_hold.py [floors | tails | tails2 | ramp | v15 | enable | floors15 | floors15b | soft
                                               | softscan]
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib")]
TEMPLATES = {"f20w": "minbody-y2026-b90-v14-f4only-f20w", "f25w": "minbody-y2026-b90-v14-f4only-f25w"}
DIMS13 = "rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee"
DIMS15 = DIMS13 + ",hold_gap,hold_up"
MASK, WHAT = "--mask-q 65 --mask-stat geocvar", "sqrt(the mean of the worst 35% x the mean of the best 90%)"
STARTS = {"f20w": ("minbody-ms-y2026-b90-v14-f20w-s1", "g44c9"), "f25w": ("mintail35-ms-y2026-v14-f25w-s1", "g47c2")}
HOLD = (0.001, 0.05)


FLOORS = {"f15w": (0.015, "minhold-mix-y2026-v14-f20w-live", "h20pick"),
          "f30w": (0.03, "minhold-mix-y2026-v14-f25w-live", "g40c11")}


def main() -> None:
    if sys.argv[1:] == ["floors"]:
        return floors()
    if sys.argv[1:] == ["tails"]:
        return tails()
    if sys.argv[1:] == ["tails2"]:
        return tails(("w15", "w20"), "night20", "night19")
    if sys.argv[1:] == ["ramp"]:
        return ramp()
    if sys.argv[1:] == ["v15"]:
        return v15()
    if sys.argv[1:] == ["enable"]:
        return enable()
    if sys.argv[1:] == ["floors15"]:
        return floors15()
    if sys.argv[1:] == ["soft"]:
        return soft()
    if sys.argv[1:] == ["softscan"]:
        return softscan()
    if sys.argv[1:] == ["floors15b"]:
        return floors15((0.02, 0.015), "night25", "night24")
    import space
    space.use_bounds("rpf=0.1:0.6")
    hold_u = [space.PARAMS["hold_gap"].coord(HOLD[0]), space.PARAMS["hold_up"].coord(HOLD[1])]
    runs = []
    for tag, (pick_run, pick) in STARTS.items():
        TEMPLATE = TEMPLATES[tag]
        t = (HERE / TEMPLATE / "launch.sh").read_text()
        v = (HERE / TEMPLATE / "validate-chain.sh").read_text()
        floor = "2%" if tag == "f20w" else "2.5%"
        u = json.loads((HERE / pick_run / "chosen.json").read_text())
        assert json.loads((HERE / pick_run / "config.json").read_text())["dims"] == DIMS13
        live_u = [space.PARAMS[d].coord(space.PARAMS[d].live) for d in DIMS13.split(",")]
        for start, sigma, su in (("live", 0.2, live_u + hold_u), (pick, 0.1, list(u) + hold_u)):
            name = f"minhold-mix-y2026-v14-{tag}-{start}"
            d = HERE / name
            d.mkdir(exist_ok=True)
            s = t
            head = s[s.index("# " + TEMPLATE):s.index("cd ~/generator_for_yb_simulations")]
            s = s.replace(head, f"# {name} (user request, 2026-12-16): hold-and-release free (hold_gap, hold_up;\n"
                                f"# harness-yb-hold.patch). Minimise {WHAT} of the weekly TRD on F4 v14\n"
                                f"# alone, score >= {floor}, worst 25% within live's; from "
                                + ("live" if start == "live" else f"{pick} ({pick_run})")
                                + f" with the hold at {HOLD[0]:.1%} / {HOLD[1]:.0%}; sigma0 {sigma:g}, 50 generations.\n")
            for old, new in ((f"--run {TEMPLATE} ", f"--run {name} "), (DIMS13 + " \\", DIMS15 + " \\"),
                             ("--sigma0 0.2 ", f"--sigma0 {sigma:g} "), ("--generations 100 ", "--generations 50 "),
                             ("--mask-q 90 --mask-stat body ", MASK + " ")):
                assert s.count(old) == 1, old
                s = s.replace(old, new)
            s = s.rstrip("\n") + " \\\n  --start-u " + ",".join(f"{x:.6f}" for x in su) + "\n"
            (d / "launch.sh").write_text(s)
            vv = v.replace(TEMPLATE, name).replace("the lowest body ", f"the lowest {WHAT} ")
            (d / "validate-chain.sh").write_text(vv)
            runs.append(name)
    (HERE / "night17-2026-12-16.sh").write_text(f"""#!/usr/bin/env bash
# User request, 2026-12-16: hold-and-release free (hold_gap, hold_up), minimising {WHAT} at the 2%
# and 2.5% floors, each from live and from round 2's best pick there. Needs the evaluator built with harness-yb-hold.patch.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in {' '.join(runs)}; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || {{ echo "$(date -u +%H:%M) $RUN search failed"; continue; }}
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night17 done"
""")
    print("\n".join(runs))



def floors() -> None:
    import space
    space.use_bounds("rpf=0.1:0.6")
    hold_u = [space.PARAMS["hold_gap"].coord(HOLD[0]), space.PARAMS["hold_up"].coord(HOLD[1])]
    live_u = [space.PARAMS[d].coord(space.PARAMS[d].live) for d in DIMS13.split(",")] + hold_u
    TEMPLATE = TEMPLATES["f20w"]
    t = (HERE / TEMPLATE / "launch.sh").read_text()
    v = (HERE / TEMPLATE / "validate-chain.sh").read_text()
    runs = []
    for tag, (floor, pick_run, pick) in FLOORS.items():
        assert json.loads((HERE / pick_run / "config.json").read_text())["dims"] == DIMS15
        u = json.loads((HERE / pick_run / "chosen.json").read_text())
        for start, sigma, su in (("live", 0.2, live_u), (pick, 0.1, list(u))):
            name = f"minhold-mix-y2026-v14-{tag}-{start}"
            d = HERE / name
            d.mkdir(exist_ok=True)
            s = t
            head = s[s.index("# " + TEMPLATE):s.index("cd ~/generator_for_yb_simulations")]
            s = s.replace(head, f"# {name} (user request, 2026-12-16): hold-and-release free (hold_gap, hold_up;\n"
                                f"# harness-yb-hold.patch). Minimise {WHAT} of the weekly TRD on F4 v14\n"
                                f"# alone, score >= {floor:.1%}, worst 25% within live's; from "
                                + ("live with the hold at 0.1% / 5%" if start == "live" else f"{pick} ({pick_run}), its own hold")
                                + f"; sigma0 {sigma:g}, 50 generations.\n")
            for old, new in ((f"--run {TEMPLATE} ", f"--run {name} "), (DIMS13 + " \\", DIMS15 + " \\"),
                             ("--sigma0 0.2 ", f"--sigma0 {sigma:g} "), ("--generations 100 ", "--generations 50 "),
                             ("--mask-q 90 --mask-stat body ", MASK + " "), ("--floor 0.02 ", f"--floor {floor:g} ")):
                assert s.count(old) == 1, old
                s = s.replace(old, new)
            s = s.rstrip("\n") + " \\\n  --start-u " + ",".join(f"{x:.6f}" for x in su) + "\n"
            (d / "launch.sh").write_text(s)
            (d / "validate-chain.sh").write_text(v.replace(TEMPLATE, name).replace("the lowest body ", f"the lowest {WHAT} "))
            runs.append(name)
    (HERE / "night18-2026-12-16.sh").write_text(f"""#!/usr/bin/env bash
# User request, 2026-12-16: the hold-and-release searches at the 1.5% and 3% floors (for consistency with night17's 2%
# and 2.5%), minimising {WHAT}. Needs the evaluator built with harness-yb-hold.patch.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in {' '.join(runs)}; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || {{ echo "$(date -u +%H:%M) $RUN search failed"; continue; }}
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night18 done"
""")
    print("\n".join(runs))


TAILS = {"w25": ("--mask-q 75 --mask-stat cvar", "the mean of the worst 25%"),
         "w10": ("--mask-q 90 --mask-stat cvar", "the mean of the worst 10%"),
         "w15": ("--mask-q 85 --mask-stat cvar", "the mean of the worst 15%"),
         "w20": ("--mask-q 80 --mask-stat cvar", "the mean of the worst 20%")}


def tails(keys=("w25", "w10"), chain="night19", after="night18") -> None:
    import space
    space.use_bounds("rpf=0.1:0.6")
    hold_u = [space.PARAMS["hold_gap"].coord(HOLD[0]), space.PARAMS["hold_up"].coord(HOLD[1])]
    live_u = [space.PARAMS[d].coord(space.PARAMS[d].live) for d in DIMS13.split(",")] + hold_u
    pick_run, pick = "minhold-mix-y2026-v14-f25w-live", "g40c11"
    assert json.loads((HERE / pick_run / "config.json").read_text())["dims"] == DIMS15
    pick_u = json.loads((HERE / pick_run / "chosen.json").read_text())
    TEMPLATE = TEMPLATES["f25w"]
    t = (HERE / TEMPLATE / "launch.sh").read_text()
    v = (HERE / TEMPLATE / "validate-chain.sh").read_text()
    runs = []
    for key in keys:
        mask, what = TAILS[key]
        for start, sigma, su in (("live", 0.2, live_u), (pick, 0.1, list(pick_u))):
            name = f"minhold-{key}-y2026-v14-f25w-{start}"
            d = HERE / name
            d.mkdir(exist_ok=True)
            s = t
            head = s[s.index("# " + TEMPLATE):s.index("cd ~/generator_for_yb_simulations")]
            s = s.replace(head, f"# {name} (user request, 2026-12-16): hold-and-release free (hold_gap, hold_up;\n"
                                f"# harness-yb-hold.patch). Minimise {what} of the weekly TRD on F4 v14 alone,\n"
                                f"# score >= 2.5%, worst 25% within live's; from "
                                + ("live with the hold at 0.1% / 5%" if start == "live" else f"{pick} ({pick_run}), its own hold")
                                + f"; sigma0 {sigma:g}, 50 generations.\n")
            for old, new in ((f"--run {TEMPLATE} ", f"--run {name} "), (DIMS13 + " \\", DIMS15 + " \\"),
                             ("--sigma0 0.2 ", f"--sigma0 {sigma:g} "), ("--generations 100 ", "--generations 50 "),
                             ("--mask-q 90 --mask-stat body ", mask + " ")):
                assert s.count(old) == 1, old
                s = s.replace(old, new)
            s = s.rstrip("\n") + " \\\n  --start-u " + ",".join(f"{x:.6f}" for x in su) + "\n"
            (d / "launch.sh").write_text(s)
            (d / "validate-chain.sh").write_text(v.replace(TEMPLATE, name)
                                                 .replace("the lowest body ", f"the lowest {what.removeprefix('the ')} "))
            runs.append(name)
    whats = " and ".join(TAILS[k][1].replace("the mean of the ", "") for k in keys)
    (HERE / f"{chain}-2026-12-16.sh").write_text(f"""#!/usr/bin/env bash
# User request, 2026-12-16: the hold-and-release searches at the 2.5% floor minimising the mean of the {whats},
# each from live and from g40c11. Starts when {after} has ended.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
until grep -q "{after} done" {after}-2026-12-16.log; do sleep 60; done
for RUN in {' '.join(runs)}; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || {{ echo "$(date -u +%H:%M) $RUN search failed"; continue; }}
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) {chain} done"
""")
    print("\n".join(runs))


def ramp() -> None:
    import space
    space.use_bounds("rpf=0.1:0.6")
    pick_run, pick = "minhold-w10-y2026-v14-f25w-live", "g49c15"
    assert json.loads((HERE / pick_run / "config.json").read_text())["dims"] == DIMS15
    su = json.loads((HERE / pick_run / "chosen.json").read_text()) + [space.PARAMS["hold_ramp"].coord(0.02), 0.0]
    TEMPLATE = TEMPLATES["f25w"]
    t = (HERE / TEMPLATE / "launch.sh").read_text()
    v = (HERE / TEMPLATE / "validate-chain.sh").read_text()
    name = f"minhold-ramp-mix-y2026-v14-f25w-{pick}"
    d = HERE / name
    d.mkdir(exist_ok=True)
    s = t
    head = s[s.index("# " + TEMPLATE):s.index("cd ~/generator_for_yb_simulations")]
    s = s.replace(head, f"# {name} (user request, 2026-12-17): hold-and-release with linear ramps after both thresholds\n"
                        f"# (hold_shape 5 fixed; hold_ramp, hold_ramp_down searched; *-hold-ramp2.patch). Minimise {WHAT} of the\n"
                        f"# weekly TRD on F4 v14 alone, score >= 2.5%, worst 25% within live's; from {pick} ({pick_run}) with an\n"
                        f"# upward ramp of 2% and none downward; sigma0 0.1, 50 generations.\n")
    for old, new in ((f"--run {TEMPLATE} ", f"--run {name} "),
                     (DIMS13 + " \\", DIMS15 + ",hold_ramp,hold_ramp_down --fixed hold_shape=5 \\"),
                     ("--sigma0 0.2 ", "--sigma0 0.1 "), ("--generations 100 ", "--generations 50 "),
                     ("--mask-q 90 --mask-stat body ", MASK + " ")):
        assert s.count(old) == 1, old
        s = s.replace(old, new)
    s = s.rstrip("\n") + " \\\n  --start-u " + ",".join(f"{x:.6f}" for x in su) + "\n"
    (d / "launch.sh").write_text(s)
    (d / "validate-chain.sh").write_text(v.replace(TEMPLATE, name).replace("the lowest body ", f"the lowest {WHAT} "))
    (HERE / "night21-2026-12-17.sh").write_text(f"""#!/usr/bin/env bash
# User request, 2026-12-17: the one hold-and-release search with the linear ramps free (hold_shape 5), minimising
# {WHAT} at the 2.5% floor from g49c15. Needs the evaluator built with *-hold-ramp2.patch.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in {name}; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || {{ echo "$(date -u +%H:%M) $RUN search failed"; continue; }}
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night21 done"
""")
    print(name)


def v15() -> None:
    import space
    space.use_bounds("rpf=0.1:0.6")
    hold_u = [space.PARAMS["hold_gap"].coord(HOLD[0]), space.PARAMS["hold_up"].coord(HOLD[1])]
    live_u = [space.PARAMS[d].coord(space.PARAMS[d].live) for d in DIMS13.split(",")] + hold_u
    pick_run, pick = "minhold-mix-y2026-v14-f25w-live", "g40c11"
    assert json.loads((HERE / pick_run / "config.json").read_text())["dims"] == DIMS15
    pick_u = json.loads((HERE / pick_run / "chosen.json").read_text())
    TEMPLATE = TEMPLATES["f25w"]
    t = (HERE / TEMPLATE / "launch.sh").read_text()
    v = (HERE / TEMPLATE / "validate-chain.sh").read_text()
    runs = []
    for start, sigma, su in (("live", 0.2, live_u), (pick, 0.1, list(pick_u))):
        name = f"minhold-mix-y2026-v15-f25w-{start}"
        d = HERE / name
        d.mkdir(exist_ok=True)
        s = t
        head = s[s.index("# " + TEMPLATE):s.index("cd ~/generator_for_yb_simulations")]
        s = s.replace(head, f"# {name} (user request, 2026-12-17): hold-and-release free (hold_gap, hold_up) on the new generator\n"
                            f"# F4 v15. Minimise {WHAT} of the weekly TRD on F4 v15 alone, score >= 2.5%,\n"
                            f"# worst 25% within live's; from " + ("live with the hold at 0.1% / 5%" if start == "live" else
                                                                f"{pick} ({pick_run}, found on v14)")
                            + f"; sigma0 {sigma:g}, 50 generations; 48 paths per blade.\n")
        for old, new in ((f"--run {TEMPLATE} ", f"--run {name} "), (DIMS13 + " \\", DIMS15 + " \\"),
                         ("--sigma0 0.2 ", f"--sigma0 {sigma:g} "), ("--generations 100 ", "--generations 50 "),
                         ("--mask-q 90 --mask-stat body ", MASK + " "), ("SCAN_F4=v14 ", "SCAN_F4=v15 "),
                         ("--procs 16 --workers 112 --cache-inputs f4", "--procs 48 --workers 128 --cache-inputs f4")):
            assert s.count(old) == 1, old
            s = s.replace(old, new)
        s = s.rstrip("\n") + " \\\n  --start-u " + ",".join(f"{x:.6f}" for x in su) + "\n"
        (d / "launch.sh").write_text(s)
        vv = v.replace(TEMPLATE, name).replace("the lowest body ", f"the lowest {WHAT} ")
        assert vv.count("SCAN_F4=v14") >= 1
        vv = vv.replace("SCAN_F4=v14", "SCAN_F4=v15").replace("F4 v14 alone", "F4 v15 alone")
        (d / "validate-chain.sh").write_text(vv)
        runs.append(name)
    (HERE / "night22-2026-12-17.sh").write_text(f"""#!/usr/bin/env bash
# User request, 2026-12-17: the hold-and-release searches on F4 v15, minimising {WHAT} at the 2.5% floor,
# from live and from g40c11. Needs the generator's v15 (synth/f4_frozen/f4_v15.py) on the cluster.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in {' '.join(runs)}; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || {{ echo "$(date -u +%H:%M) $RUN search failed"; continue; }}
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) night22 done"
""")
    print("\n".join(runs))


def enable() -> None:
    src, name = "minhold-mix-y2026-v15-f25w-live", "minhold-en-mix-y2026-v15-f25w-live"
    d = HERE / name
    d.mkdir(exist_ok=True)
    s = (HERE / src / "launch.sh").read_text()
    for old, new in ((f"# {src} (user request, 2026-12-17): hold-and-release free (hold_gap, hold_up) on the new generator",
                      f"# {name} (user request, 2026-12-17): {src} again with the hold switch on (hold_enable 1:\n"
                      f"# a release gap of 0 = release at once, not the hold off); hold_gap, hold_up free on the new generator"),
                     (f"--run {src} ", f"--run {name} "), ("--bounds rpf=0.1:0.6 ", "--bounds rpf=0.1:0.6 --fixed hold_enable=1 ")):
        assert s.count(old) == 1, old
        s = s.replace(old, new)
    (d / "launch.sh").write_text(s)
    v = (HERE / src / "validate-chain.sh").read_text()
    assert v.count(src) >= 3
    (d / "validate-chain.sh").write_text(v.replace(src, name))
    (HERE / "night23-2026-12-17.sh").write_text(f"""#!/usr/bin/env bash
# User request, 2026-12-17: the v15 hold search from live again with hold_enable fixed at 1 (needs the evaluator with
# patches/*-hold-enable.patch on the cluster).
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
RUN={name}
echo "$(date -u +%H:%M) $RUN start"
bash $RUN/launch.sh > $RUN/driver.log 2>&1
grep -q "^done:" $RUN/driver.log || {{ echo "$(date -u +%H:%M) $RUN search failed"; exit 1; }}
bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
echo "$(date -u +%H:%M) night23 done"
""")
    print(name)


def floors15(floors=(0.03, 0.035, 0.04, 0.05), chain="night24", after="") -> None:
    src = "minhold-en-mix-y2026-v15-f25w-live"
    t = (HERE / src / "launch.sh").read_text()
    v = (HERE / src / "validate-chain.sh").read_text()
    runs = []
    for floor in floors:
        tag = f"f{round(floor * 1000):02d}w" if floor * 1000 % 10 else f"f{round(floor * 100) * 10:02d}w"
        name = f"minhold-en-mix-y2026-v15-{tag}-live"
        d = HERE / name
        d.mkdir(exist_ok=True)
        s = t
        head = s[s.index("# " + src):s.index("cd ~/generator_for_yb_simulations")]
        s = s.replace(head, f"# {name} (user request, 2026-12-17): {src} at a score floor of {floor:.1%} (hold switch on,\n"
                            f"# hold_gap and hold_up free); the mixed metric of the weekly TRD on F4 v15 alone, worst 25% within live's;\n"
                            f"# from live with the hold at 0.1% / 5%; sigma0 0.2, 50 generations; 48 paths per blade.\n")
        for old, new in ((f"--run {src} ", f"--run {name} "), ("--floor 0.025 ", f"--floor {floor:g} ")):
            assert s.count(old) == 1, old
            s = s.replace(old, new)
        (d / "launch.sh").write_text(s)
        vv = v.replace(src, name).replace("least 2.5% and", f"least {floor:.1%} and")
        (d / "validate-chain.sh").write_text(vv)
        runs.append(name)
    wait = (f'until grep -q "{after} done" {after}.log 2>/dev/null; do sleep 60; done\n'
            f'echo "$(date -u +%H:%M) {after} done, starting"\n') if after else ""
    (HERE / f"{chain}-2026-12-17.sh").write_text(f"""#!/usr/bin/env bash
# User request, 2026-12-17: the v15 hold search (hold_enable 1, mixed metric, from live) at score floors
# {', '.join(f'{f:.1%}' for f in floors)}{f' (after {after})' if after else ''}.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
{wait}for RUN in {' '.join(runs)}; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || {{ echo "$(date -u +%H:%M) $RUN search failed"; continue; }}
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) {chain} done"
""")
    print("\n".join(runs))


def soft() -> None:
    src, name = "minhold-en-mix-y2026-v15-f25w-live", "minhold-soft-mix-y2026-v15-f25s-live"
    d = HERE / name
    d.mkdir(exist_ok=True)
    s = (HERE / src / "launch.sh").read_text()
    head = s[s.index("# " + src):s.index("cd ~/generator_for_yb_simulations")]
    s = s.replace(head, f"# {name} (user idea, 2026-12-18): {src} with a smooth score floor: minimise the mixed metric x\n"
                        f"# (1 + 0.1 softplus((2% - score) / 0.25%)) (lands near a 2.5% score), the worst 25% within live's (hard);\n"
                        f"# hold switch on; from live with the hold at 0.1% / 5%; sigma0 0.2, 50 generations; 48 paths per blade.\n")
    for old, new in ((f"--run {src} ", f"--run {name} "),
                     ("--floor 0.025 ", "--floor 0.02 --floor-soft 0.0025 --floor-a 0.1 ")):
        assert s.count(old) == 1, old
        s = s.replace(old, new)
    (d / "launch.sh").write_text(s)
    v = (HERE / src / "validate-chain.sh").read_text().replace(src, name)
    old = f"finalists.py --run {name} --ids 6001-7000 --hosts $H \\\n  --procs 16 --workers 112"
    assert v.count(old) == 1, old
    v = v.replace(old, f"finalists.py --run {name} --ids 6001-10000 --hosts $H \\\n  --procs 48 --workers 128")
    v = v.replace("the lowest sqrt(", "the lowest (smooth floor) sqrt(").replace("(F4 6001-7000)", "(F4 6001-10000)")
    (d / "validate-chain.sh").write_text(v)
    specs = f"{name} minhold-mix-y2026-v15-f25w-live minhold-mix-y2026-v15-f25w-g40c11 " \
            "minhold-mix-y2026-v15-f25w-g40c11:g48c11 minhold-mix-y2026-v15-f25w-live:g46c3"
    (HERE / "night27-2026-12-18.sh").write_text(f"""#!/usr/bin/env bash
# User idea, 2026-12-18: the v15 hold search with a smooth score floor (near 2.5%), its checks, then the untouched test
# set for its pick against g48c4, g43c15, g48c11 and g46c3 (test_set.py).
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
RUN={name}
echo "$(date -u +%H:%M) $RUN start"
bash $RUN/launch.sh > $RUN/driver.log 2>&1
grep -q "^done:" $RUN/driver.log || {{ echo "$(date -u +%H:%M) $RUN search failed"; exit 1; }}
bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
export SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v15
T="nice -n 10 .venv/bin/python scans/opt_cma/results/test_set.py --name soft25 {specs}"
mkdir -p scans/opt_cma/results/test-set/soft25
$T --hosts $H > scans/opt_cma/results/test-set/soft25/run.log 2>&1 || echo "$(date -u +%H:%M) test set failed"
SCAN_ORACLE=pyth $T --pyth --hosts $H >> scans/opt_cma/results/test-set/soft25/run.log 2>&1 || echo "$(date -u +%H:%M) pyth failed"
$T --summary > scans/opt_cma/results/test-set/soft25/summary.log 2>&1 || echo "$(date -u +%H:%M) summary failed"
echo "$(date -u +%H:%M) night27 done"
""")
    print(name)


SOFT_TAGS = {0.015: "15", 0.02: "20", 0.025: "25", 0.03: "30", 0.035: "35", 0.04: "40", 0.05: "50"}
HARD_RUNS = {0.015: "minhold-en-mix-y2026-v15-f15w-live", 0.02: "minhold-en-mix-y2026-v15-f20w-live",
             0.025: "minhold-mix-y2026-v15-f25w-live", 0.03: "minhold-en-mix-y2026-v15-f30w-live",
             0.035: "minhold-en-mix-y2026-v15-f35w-live", 0.04: "minhold-en-mix-y2026-v15-f40w-live",
             0.05: "minhold-en-mix-y2026-v15-f50w-live"}


def softscan() -> None:
    src = "minhold-soft-mix-y2026-v15-f25s-live"
    t = (HERE / src / "launch.sh").read_text()
    v = (HERE / src / "validate-chain.sh").read_text()
    runs = []
    for target in (0.015, 0.02, 0.03, 0.035, 0.04, 0.05):
        name = f"minhold-soft-mix-y2026-v15-f{SOFT_TAGS[target]}s-live"
        centre = round(target - 0.005, 4)
        d = HERE / name
        d.mkdir(exist_ok=True)
        s = t
        head = s[s.index("# " + src):s.index("cd ~/generator_for_yb_simulations")]
        s = s.replace(head, f"# {name} (user request, 2026-12-18): {src} at a target score of {target:.1%}: minimise the mixed\n"
                            f"# metric x (1 + 0.1 softplus(({centre:.1%} - score) / 0.25%)), the worst 25% within live's (hard);\n"
                            f"# hold switch on; from live with the hold at 0.1% / 5%; sigma0 0.2, 50 generations; 48 paths per blade.\n")
        for old, new in ((f"--run {src} ", f"--run {name} "), ("--floor 0.02 --floor-soft", f"--floor {centre:g} --floor-soft")):
            assert s.count(old) == 1, old
            s = s.replace(old, new)
        (d / "launch.sh").write_text(s)
        (d / "validate-chain.sh").write_text(v.replace(src, name))
        runs.append(name)
    specs = " ".join(f"minhold-soft-mix-y2026-v15-f{SOFT_TAGS[f]}s-live" for f in SOFT_TAGS) + " " + " ".join(HARD_RUNS.values())
    (HERE / "night28-2026-12-18.sh").write_text(f"""#!/usr/bin/env bash
# User request, 2026-12-18: the smooth-floor search at targets 1.5-5% (with 2.5% from night27), then the 14 picks
# (smooth and hard floors) on the untouched test set and the picks' stability (floor_stability.py).
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in {' '.join(runs)}; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || {{ echo "$(date -u +%H:%M) $RUN search failed"; continue; }}
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
cd ~/generator_for_yb_simulations/yb-btc-sim
H=blade-a10,blade-a3,blade-a4,blade-a5,blade-a6,blade-a7,blade-a8,blade-b10,blade-b4,blade-b5,blade-b6,blade-b7,blade-b8,blade-b9
export SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_KLINES=$HOME/data/gena-native-ext SCAN_F4=v15
R=scans/opt_cma/results
# the 2.5% run's pick stage again, deterministic, for its per-path data (it ran before finalists.py saved it)
cp $R/{src}/finalists.txt $R/{src}/finalists-night27.txt; cp $R/{src}/chosen.json $R/{src}/chosen-night27.json
nice -n 10 .venv/bin/python scans/opt_cma/finalists.py --run {src} --ids 6001-10000 --hosts $H --procs 48 --workers 128 \
  > $R/{src}/finalists-again.log 2>&1 || echo "$(date -u +%H:%M) 2.5% pick stage again failed"
cmp -s $R/{src}/chosen.json $R/{src}/chosen-night27.json && echo "$(date -u +%H:%M) 2.5% pick reproduced" \
  || echo "$(date -u +%H:%M) 2.5% pick differs on the rerun"
T="nice -n 10 .venv/bin/python scans/opt_cma/results/test_set.py --name floors {specs}"
mkdir -p $R/test-set/floors
$T --hosts $H > $R/test-set/floors/run.log 2>&1 || echo "$(date -u +%H:%M) test set failed"
SCAN_ORACLE=pyth $T --pyth --hosts $H >> $R/test-set/floors/run.log 2>&1 || echo "$(date -u +%H:%M) pyth failed"
$T --summary > $R/test-set/floors/summary.log 2>&1 || echo "$(date -u +%H:%M) summary failed"
nice -n 10 .venv/bin/python scans/opt_cma/results/floor_stability.py > $R/floor-stability.log 2>&1 || echo "$(date -u +%H:%M) stability failed"
echo "$(date -u +%H:%M) night28 done"
""")
    print("\n".join(runs))


if __name__ == "__main__":
    main()
