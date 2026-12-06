"""YB-WETH 2026 pool (0x6563..b9f3: coin 0 crvUSD, coin 1 WETH) swaps from the TokenExchange logs: fee rates, trade
sizes, fee revenue, who trades, and what a higher base fee would have done to the fee income, per hour of the window."""
import json, sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
import numpy as np
TOPIC = "0x143f1f8e861fbdeddd5b46e844b7d3ac7b86a122f36e8c463859ee6811b1f29c"  # TokenExchange(address,uint256 x6)
D = json.load(open(sys.argv[1]))
rows, POKES = [], []
for l in D["logs"]:
    if l["topics"][0] != TOPIC:
        continue
    w = [int(l["data"][2 + 64 * k: 2 + 64 * (k + 1)], 16) for k in range(6)]
    sold, dx, bought, dy, fee, ps = w
    t = int(l["blockTimestamp"], 16)
    gross = dy + fee
    if gross == 0 or dx < 10 ** 12:  # a dust swap (1 wei in, nothing out): a poke that makes the pool update
        POKES.append(t); continue
    if sold == 0:   # crvUSD in, WETH out
        px = dx / gross; usd = dx / 1e18; fee_usd = fee / 1e18 * px
    else:           # WETH in, crvUSD out
        px = gross / dx; usd = gross / 1e18; fee_usd = fee / 1e18
    rows.append(dict(t=t, blk=int(l["blockNumber"], 16), li=int(l["logIndex"], 16), buyer="0x" + l["topics"][1][-40:], sold=sold,
                     rate=fee / gross, px=px, usd=usd, fee_usd=fee_usd, ps=ps / 1e18, tx=l["transactionHash"]))
rows.sort(key=lambda r: (r["blk"], r["li"]))
print(f"{len(rows)} swaps, {datetime.fromtimestamp(rows[0]['t'], timezone.utc):%Y-%m-%d %H:%M} .. {datetime.fromtimestamp(rows[-1]['t'], timezone.utc):%Y-%m-%d %H:%M} UTC; "
      f"other events: {Counter(l['topics'][0][:10] for l in D['logs'] if l['topics'][0] != TOPIC).most_common(6)}")
rate = np.array([r["rate"] for r in rows]); usd = np.array([r["usd"] for r in rows]); fee_usd = np.array([r["fee_usd"] for r in rows])
print(f"dust pokes (1 wei swaps): {len(POKES)}")
print(f"volume ${usd.sum():,.0f}, fee revenue ${fee_usd.sum():,.0f} (volume-weighted fee {fee_usd.sum() / usd.sum() * 1e4:.1f} bp)")
print("fee rate, bp: quantiles 0/5/25/50/75/95/100:", np.round(np.quantile(rate * 1e4, [0, .05, .25, .5, .75, .95, 1]), 1))
edges = [0, 25, 30, 31, 35, 40, 50, 60, 80, 100, 150, 199, 201, 1e9]
h, _ = np.histogram(rate * 1e4, edges)
vh, _ = np.histogram(rate * 1e4, edges, weights=usd); fh, _ = np.histogram(rate * 1e4, edges, weights=fee_usd)
print("fee rate bin (bp): swaps / volume share / fee share")
for a, b, n, v, f in zip(edges[:-1], edges[1:], h, vh, fh):
    if n: print(f"  [{a:>4g}, {b:>4g}): {n:5d}  {v / usd.sum():6.1%}  {f / fee_usd.sum():6.1%}")
bc = Counter(r["buyer"] for r in rows); top = bc.most_common(8)
print("top buyers (swaps, volume share, fee share, median fee bp):")
for a, n in top:
    m = np.array([r["buyer"] == a for r in rows])
    print(f"  {a}: {n:5d}  {usd[m].sum() / usd.sum():6.1%}  {fee_usd[m].sum() / fee_usd.sum():6.1%}  {np.median(rate[m]) * 1e4:6.1f}")
# per hour: price range, swaps, fee revenue, share of fee from trades charged near the base
json.dump(rows, open("swaps.json", "w"))
