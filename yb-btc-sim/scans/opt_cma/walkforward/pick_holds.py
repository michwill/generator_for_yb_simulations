import json, sys
sys.path[:0] = ["."]
from space import run_candidate, use_bounds
print(f"{'decision':24s} {'hold_gap':>8s} {'hold_up':>8s} {'fast_hl':>8s} {'slow_hl':>8s} {'trend_gate':>10s} {'hot_k':>6s} | A, RPF calm/storm")
for r in sys.argv[1:]:
    cfg = json.load(open(f"results/{r}/config.json")); use_bounds(cfg.get("bounds", ""))
    p = run_candidate(cfg, json.load(open(f"results/{r}/chosen.json")))
    g = lambda k: p.get(k, float("nan"))
    print(f"{r[7:]:24s} {g('pool.hold_gap'):8.3f} {g('pool.hold_up'):8.3f} {g('policy_params.4') / 3600:7.2f}h {g('policy_params.5') / 3600:7.2f}h "
          f"{g('policy_params.6'):10.4f} {g('pool.regime_hot'):6.2f} | {g('pool.A'):6.0f} {g('pool.reserved_profit_fraction'):.2f}/{g('pool.hot_rpf'):.2f}")
