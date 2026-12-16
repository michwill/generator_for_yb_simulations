"""Searches with the storm donation rate free (user request, 2026-12-16): the calm and storm regimes each with their own
RPF and donation rate (donation and hot_donation both searched, 14 settings), at the 2% and 2.5% floors, F4 v14 alone,
each from live (sigma0 0.2) and from that objective's scan's best realistic-fee pick at that floor on held-out paths
(sigma0 0.1; its storm donation starting at its calm one).
- w35 (night15): the worst-35% mean, the user's first choice; stopped early for:
- mix (night16, user request 2026-12-16): sqrt(worst 35% x best 90%), whose realistic picks held the real Pyth December
  best (5 of 6). Starts: g28c0 at 2% (ties g18c14 on held-out paths, 16.5% against 16.4%, and is better there on the
  worst 35%, score and loss) and g41c7 (s2) at 2.5% (the only realistic pick other than the live start).
Writes mindon-<metric>-y2026-v14-f<20|25>w-<start>/{launch,validate-chain}.sh and the chain script.

    python scans/opt_cma/results/make_hotdon.py [w35|mix]
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "lib")]
TEMPLATES = {"f20w": "minbody-y2026-b90-v14-f4only-f20w", "f25w": "minbody-y2026-b90-v14-f4only-f25w"}  # launch, checks
DIMS13 = "rpf,hot_gap,hot_k,hot_hl,hot_long_hl,donation,fee,fast_hl,slow_ratio,trend_gate,step_cap,adj_step_max,relev_fee"
DIMS14 = DIMS13 + ",hot_donation"
METRICS = {
    "w35": ("--mask-q 65 --mask-stat cvar", "the mean of the worst 35%", "night15-2026-12-16",
            {"f20w": ("mintail35-ms-y2026-v14-f20w-s1", "g49c1"), "f25w": ("mintail35-ms-y2026-v14-f25w-s3", "g44c5")}),
    "mix": ("--mask-q 65 --mask-stat geocvar", "sqrt(the mean of the worst 35% x the mean of the best 90%)", "night16-2026-12-16",
            {"f20w": ("minmix-ms-y2026-v14-f20w-s2", "g28c0"), "f25w": ("minmix-ms-y2026-v14-f25w-s2", "g41c7")}),
}


def main() -> None:
    key = sys.argv[1] if len(sys.argv) > 1 else "w35"
    MASK, WHAT, CHAIN, STARTS = METRICS[key]
    runs = []
    for tag, (pick_run, pick) in STARTS.items():
        TEMPLATE = TEMPLATES[tag]
        t = (HERE / TEMPLATE / "launch.sh").read_text()
        v = (HERE / TEMPLATE / "validate-chain.sh").read_text()
        mask, what = MASK, WHAT
        floor = "2%" if tag == "f20w" else "2.5%"
        u = json.loads((HERE / pick_run / "chosen.json").read_text())
        dims = json.loads((HERE / pick_run / "config.json").read_text())["dims"].split(",")
        assert ",".join(dims) == DIMS13
        u14 = list(u) + [u[dims.index("donation")]]  # the storm donation starts at the calm one
        for start, sigma, su in (("live", 0.2, None), (pick, 0.1, u14)):
            name = f"mindon-{key}-y2026-v14-{tag}-{start}"
            d = HERE / name
            d.mkdir(exist_ok=True)
            s = t
            head = s[s.index("# " + TEMPLATE):s.index("cd ~/generator_for_yb_simulations")]
            s = s.replace(head, f"# {name} (user request, 2026-12-16): the calm and storm regimes each with their own RPF and "
                                f"donation rate\n# (hot_donation searched, harness-yb-hot-donation.patch). Minimise {what} of "
                                f"the weekly TRD on F4 v14 alone,\n# score >= {floor}, worst 25% within live's; from "
                                + ("live" if su is None else f"{pick} ({pick_run}), its storm donation at its calm one")
                                + f"; sigma0 {sigma:g}, 50 generations.\n")
            for old, new in ((f"--run {TEMPLATE} ", f"--run {name} "), (DIMS13 + " \\", DIMS14 + " \\"),
                             ("--sigma0 0.2 ", f"--sigma0 {sigma:g} "), ("--generations 100 ", "--generations 50 "),
                             ("--mask-q 90 --mask-stat body ", mask + " ")):
                assert s.count(old) == 1, old
                s = s.replace(old, new)
            if su is not None:
                s = s.rstrip("\n") + " \\\n  --start-u " + ",".join(f"{x:.6f}" for x in su) + "\n"
            (d / "launch.sh").write_text(s)
            vv = v.replace(TEMPLATE, name)
            vv = vv.replace("the lowest body ", f"the lowest {what.removeprefix('the ')} ")
            (d / "validate-chain.sh").write_text(vv)
            runs.append(name)
    (HERE / f"{CHAIN}.sh").write_text(f"""#!/usr/bin/env bash
# User request, 2026-12-16: the storm donation rate free (hot_donation), minimising {what} at the 2% and
# 2.5% floors, each from live and from that scan's best realistic pick. Needs the evaluator built with
# harness-yb-hot-donation.patch.
cd ~/generator_for_yb_simulations/yb-btc-sim/scans/opt_cma/results
for RUN in {' '.join(runs)}; do
  echo "$(date -u +%H:%M) $RUN start"
  bash $RUN/launch.sh > $RUN/driver.log 2>&1
  grep -q "^done:" $RUN/driver.log || {{ echo "$(date -u +%H:%M) $RUN search failed"; continue; }}
  bash $RUN/validate-chain.sh > $RUN/validate-chain.log 2>&1
  echo "$(date -u +%H:%M) $RUN checks: $(tail -n 1 $RUN/validate-chain.log)"
done
echo "$(date -u +%H:%M) {CHAIN.split('-')[0]} done"
""")
    print("\n".join(runs))


if __name__ == "__main__":
    main()
