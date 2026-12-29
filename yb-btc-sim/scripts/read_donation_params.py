"""Read the donation parameters of the live YB pools from the node (eth_call, latest block)."""
import json, urllib.request
NODE = "http://192.168.81.2:8545"
def rpc(method, params):
    req = urllib.request.Request(NODE, json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
                                 {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=20))
def sel(sig):
    return rpc("web3_sha3", ["0x" + sig.encode().hex()])["result"][:10]
def call(to, sig):
    r = rpc("eth_call", [{"to": to, "data": sel(sig)}, "latest"])
    return int(r["result"], 16) if r.get("result") not in (None, "0x") else r
blk = int(rpc("eth_blockNumber", [])["result"], 16)
print(f"block {blk}")
for name, p in (("cbBTC", "0x862CB4E988FB66E72f128d1183829f8c05B6c6A0"), ("tBTC", "0x4F52C3a81E33521e5a9A47FD9D3BE475D2279c2e"),
                ("WBTC", "0x313698667d7FDD6789a9BC70821309ff891E729A")):
    out = {}
    for sig in ("donation_shares_max_ratio()", "donation_duration()", "donation_shares()", "totalSupply()",
                "donation_protection_period()", "donation_protection_lp_threshold()"):
        out[sig] = call(p, sig)
    r, d, sh, ts = (out[k] for k in ("donation_shares_max_ratio()", "donation_duration()", "donation_shares()", "totalSupply()"))
    line = f"{name:6s} {p}: donation_shares_max_ratio {r}"
    if isinstance(r, int):
        line += f" ({r / 1e18:.2%} of supply)"
    if isinstance(d, int):
        line += f"; donation_duration {d} s ({d / 86400:.1f} days)"
    if isinstance(sh, int) and isinstance(ts, int) and ts:
        line += f"; unvested donation shares now {sh / ts:.3%} of supply"
    pp, pt = out["donation_protection_period()"], out["donation_protection_lp_threshold()"]
    if isinstance(pp, int):
        line += f"; protection period {pp} s, LP threshold {pt / 1e18 if isinstance(pt, int) else pt}"
    print(line)
