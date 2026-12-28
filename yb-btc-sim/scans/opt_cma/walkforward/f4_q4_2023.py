"""What F4 (the chain's frozen generator) expects for the rest of 2023, from the H2 2023 decision's cut (the vote,
2023-06-24): per continuation path (seed = path id, as the fits) the return to the year's end, the Q4 return, the
largest rise from a running low (draw-up) and the largest fall from a running high (drawdown); probabilities of moves
at least as big as the real ones; the real path from the klines."""
import sys
from pathlib import Path
import numpy as np
sys.path[:0] = [str(Path.cwd()), str(Path.cwd().parent), str(Path.cwd().parent.parent / "lib")]
import wf_paths as P
from windows import klines
CUT, T0 = 1687564800, 1688169600          # 2023-06-24 (the vote), 2023-07-01
GEN_END = T0 + 365 * 86400
OCT1, DEC31 = 1696118400, 1704067200 - 3600
N = int(sys.argv[1]); F4 = sys.argv[2]
def stats(logp, t):  # logp hourly from CUT
    i_oct, i_end = (OCT1 - CUT) // 3600, (DEC31 - CUT) // 3600
    x = logp[:i_end + 1]
    up = np.max(x - np.minimum.accumulate(x))
    dn = np.max(np.maximum.accumulate(x) - x)
    return np.expm1(x[-1] - x[0]), np.expm1(x[-1] - x[i_oct]), np.expm1(up), -np.expm1(-dn), np.expm1(x.max() - x[0])
close, e0, e1 = klines()
real_h = np.log(np.array([close[t - 1 - e0] for t in range(CUT, DEC31 + 1, 3600)]))
R = stats(real_h, None)
S = []
for i in range(1, N + 1):
    logp, _ = P.continuation(CUT, i, GEN_END, F4)
    S.append(stats(logp, None))
S = np.array(S)
names = ["Jun 24 -> Dec 31", "Q4 (Oct 1 -> Dec 31)", "largest rise from a low", "largest fall from a high", "high vs Jun 24"]
print(f"F4 {F4}, {N} continuation paths from 2023-06-24 (BTC {np.exp(real_h[0]):,.0f}); real values from the klines")
print(f"{'':26s} {'real':>8s} | {'F4 median':>9s} {'[16.7%':>8s} {'83.3%]':>8s} {'90th':>8s} {'95th':>8s} | P(F4 >= real)")
for k, n in enumerate(names):
    q = np.percentile(S[:, k], [100 / 6, 50, 500 / 6, 90, 95])
    p = np.mean(S[:, k] >= R[k]) if k != 3 else np.mean(S[:, k] <= R[k])
    print(f"{n:26s} {R[k]:+8.1%} | {q[1]:+9.1%} {q[0]:+8.1%} {q[2]:+8.1%} {q[3]:+8.1%} {q[4]:+8.1%} | {p:6.1%}" + ("  (P(fall at least as deep))" if k == 3 else ""))
for thr in (0.3, 0.5, 0.75, 1.0):
    print(f"P(a rise of {thr:.0%}+ from a running low by Dec 31) = {np.mean(S[:, 2] >= thr):.1%}")
