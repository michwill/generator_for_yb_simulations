#!/usr/bin/env bash
# Every pick of the five global scans on F4 v14 alone (sqrt(best50 x best90), best 90%, worst 35%, best 85%,
# sqrt(worst35 x best90); 2% and
# 2.5% floors), plus the single-start picks and the storm-donation searches ("don", 2026-12-16), side by side at their exact fees (user request, 2026-12-15). No
# simulation: reads the runs' validate-chain outputs. Writes all-picks-y2026-v14-compare.txt, .json and .png.
# Run from yb-btc-sim/:  bash scans/opt_cma/results/all-picks-y2026-v14.sh
set -e
picks() {
  R="mingeo-ms-y2026-v14-f20w-s1 mingeo-ms-y2026-v14-f20w-s2 mingeo-ms-y2026-v14-f20w-s3 mingeo-y2026-v14-f4only-f20w mingeo-ms-y2026-v14-f25w-s1 mingeo-ms-y2026-v14-f25w-s2 mingeo-ms-y2026-v14-f25w-s3"
  L="geo 2% s1 g24c0,geo 2% s2 g49c3,geo 2% s3 g26c7,geo 2% live g72c8,geo 2.5% s1 g36c13,geo 2.5% s2 g48c3,geo 2.5% s3 g39c6"
  R="$R minbody-y2026-b90-v14-f4only-f20w minbody-ms-y2026-b90-v14-f20w-s1 minbody-ms-y2026-b90-v14-f20w-s2 minbody-ms-y2026-b90-v14-f20w-s3 minbody-y2026-b90-v14-f4only-f25w minbody-ms-y2026-b90-v14-f25w-s1 minbody-ms-y2026-b90-v14-f25w-s2 minbody-ms-y2026-b90-v14-f25w-s3"
  L="$L,b90 2% live g75c14,b90 2% s1 g44c9,b90 2% s2 g3c3,b90 2% s3 g47c2,b90 2.5% live g95c11,b90 2.5% s1 g48c13,b90 2.5% s2 g31c14,b90 2.5% s3 g29c13"
  R="$R mintail35-ms-y2026-v14-f20w-s0 mintail35-ms-y2026-v14-f20w-s1 mintail35-ms-y2026-v14-f20w-s2 mintail35-ms-y2026-v14-f20w-s3 mintail35-ms-y2026-v14-f25w-s0 mintail35-ms-y2026-v14-f25w-s1 mintail35-ms-y2026-v14-f25w-s2 mintail35-ms-y2026-v14-f25w-s3"
  L="$L,w35 2% live g49c1,w35 2% s1 g49c1,w35 2% s2 g33c12,w35 2% s3 g23c5,w35 2.5% live g37c1,w35 2.5% s1 g47c2,w35 2.5% s2 g36c15,w35 2.5% s3 g44c5"
  R="$R minbody-y2026-b85-v14-f4only-f20w minbody-ms-y2026-b85-v14-f20w-s0 minbody-ms-y2026-b85-v14-f20w-s1 minbody-ms-y2026-b85-v14-f20w-s2 minbody-ms-y2026-b85-v14-f20w-s3 minbody-ms-y2026-b85-v14-f25w-s0 minbody-ms-y2026-b85-v14-f25w-s1 minbody-ms-y2026-b85-v14-f25w-s2"
  L="$L,b85 2% old g82c9,b85 2% live g33c13,b85 2% s1 g43c11,b85 2% s2 g3c3,b85 2% s3 g44c2,b85 2.5% live g48c3,b85 2.5% s1 g47c14,b85 2.5% s2 g40c11"
  if [ "$1" = 1 ]; then R="$R minbody-ms-y2026-b85-v14-f25w-s3"; L="$L,b85 2.5% s3 g41c12"; fi
  R="$R minmix-ms-y2026-v14-f20w-s0 minmix-ms-y2026-v14-f20w-s1 minmix-ms-y2026-v14-f20w-s2 minmix-ms-y2026-v14-f20w-s3 minmix-ms-y2026-v14-f25w-s0 minmix-ms-y2026-v14-f25w-s1 minmix-ms-y2026-v14-f25w-s2 minmix-ms-y2026-v14-f25w-s3"
  L="$L,mix 2% live g38c11,mix 2% s1 g18c14,mix 2% s2 g28c0,mix 2% s3 g41c11,mix 2.5% live g37c5,mix 2.5% s1 g41c7,mix 2.5% s2 g41c7,mix 2.5% s3 g37c5"
  R="$R mindon-mix-y2026-v14-f20w-live mindon-mix-y2026-v14-f20w-g28c0 mindon-mix-y2026-v14-f25w-live mindon-mix-y2026-v14-f25w-g41c7"
  L="$L,don 2% live g45c2,don 2% g28c0 g46c12,don 2.5% live g44c11,don 2.5% g41c7 g49c8"
  echo "$(echo $R | tr ' ' ',')|$L"
}
X=$(picks 1)
O=scans/opt_cma/results/all-picks-y2026-v14
SCAN_WINDOW=y2026 SCAN_END=1205 SCAN_F4=v14 uv run python scans/opt_cma/compare_picks.py --worst 35 \
  --runs "${X%%|*}" --labels "${X##*|}" --json $O.json --out $O-compare.txt
uv run python scans/opt_cma/picks_plot.py $O.json $O.png
