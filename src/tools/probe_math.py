"""Read the 2 leaderboard probes (12 Dec 2026): limits on re-ranking gain. Unknowns: Pk = share of molecules with the answer at rank k.
  M     = P1 + P2/2 + P3/3 + ...          (0.531, the full stack)
  top1  = P1                              (0.488)
  drop1 = P2 + P3/2 + P4/3 + ...          (0.078)
Each score is rounded to 3 decimals, so each equation has a tolerance. A linear program gives the min and max of each quantity."""
import numpy as np
from scipy.optimize import linprog
M, T, D, h = 0.531, 0.488, 0.078, 0.0005
K = np.arange(1, 26); n = len(K)
full = 1 / K; drop = np.where(K > 1, 1 / np.maximum(K - 1, 1), 0.0); one = (K == 1).astype(float)
A = np.vstack([full, -full, one, -one, drop, -drop, np.ones(n)])
b = [M + h, -(M - h), T + h, -(T - h), D + h, -(D - h), 1.0]
def rng(c, name, off=0.0):
    r = [linprog(s * np.array(c, float), A_ub=A, b_ub=b, bounds=[(0, 1)] * n) for s in (1, -1)]
    assert all(x.status == 0 for x in r), [x.message for x in r]
    print(f"{name:58s} min {r[0].fun + off:.3f}  max {-r[1].fun + off:.3f}")
rng(K == 2, 'P2: answer at rank 2')
rng((K >= 2) & (K <= 5), 'answer at ranks 2-5')
rng(K >= 2, 'answer at ranks 2-25')
rng(K >= 1, 'answer anywhere in the list (= score of a perfect order)')
rng(np.where(K == 2, 0.5, 0.0), 'gain if every rank-2 answer moves to rank 1')
rng(np.where(K > 1, 1 - 1 / K, 0.0), 'gain of a perfect order of all lists')
# public size: which n give k/n = 0.488 after rounding, near 31% of 400
print('public sizes that fit 0.488:', [(k, m) for m in range(110, 146) for k in range(m) if abs(round(k / m, 3) - T) < 1e-9])
