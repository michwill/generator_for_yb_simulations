"""All logs of the pool over [b0, b1) from dRPC (free plan: 100-block ranges), one request at a time, each chunk cached
in chunks/ so a run can resume."""
import json, os, sys, time, urllib.request, urllib.error
RPC, POOL = "https://eth.drpc.org", "0x656341Ef90b622c6634e0573772FfB7f3669b9f3"
def get(b, e):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_getLogs", "params": [{"address": POOL, "fromBlock": hex(b), "toBlock": hex(e)}]}).encode()
    for k in range(12):
        try:
            req = urllib.request.Request(RPC, data=body, headers={"Content-Type": "application/json", "User-Agent": "research-script"})
            r = json.loads(urllib.request.urlopen(req, timeout=60).read())
            if "error" in r: raise RuntimeError(r["error"])
            return r["result"]
        except Exception as ex:
            if k == 11: raise
            time.sleep(min(60, 3 * (k + 1)))
b0, b1, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
os.makedirs("chunks", exist_ok=True)
logs = []
for b in range(b0, b1, 100):
    f = f"chunks/{b}.json"
    if not os.path.exists(f):
        json.dump(get(b, min(b + 99, b1 - 1)), open(f, "w")); time.sleep(0.6)
    logs += json.load(open(f))
json.dump({"b0": b0, "b1": b1, "logs": logs}, open(out, "w"))
print(f"{len(logs)} logs", file=sys.stderr)
