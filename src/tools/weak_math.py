"""Check of the public claim 'in the weak group ranks 2-25 hold about 0.001' (12 Dec 2026).
ishankarnick's probe: the weak group gives 0.127; with its lists reversed it gives 0.006. A rank-r answer moves to rank 26-r.
A rank-2 answer moves to rank 24 and gives only 1/24, so the reverse probe is almost blind to ranks 2-5. This LP gives the true limits."""
import numpy as np
from scipy.optimize import linprog
K = np.arange(1, 26); h = 0.0005; n = len(K)
A = np.vstack([1 / K, -1 / K, 1 / (26 - K), -1 / (26 - K), np.ones(n)])
b = [0.127 + h, -(0.127 - h), 0.006 + h, -(0.006 - h), 1]
def rng(c, name):
    r = [linprog(s * np.asarray(c, float), A_ub=A, b_ub=b, bounds=[(0, 1)] * n) for s in (1, -1)]
    assert all(x.status == 0 for x in r); lo, hi = r[0].fun, -r[1].fun
    print(f'{name:60s} {lo:.4f} to {hi:.4f}  ({lo*125:.1f} to {hi*125:.1f} of 125)')
rng(K == 1, 'share with the answer at rank 1'); rng(K == 2, 'share at rank 2'); rng((K >= 2) & (K <= 5), 'share at ranks 2-5'); rng(K >= 6, 'share at ranks 6-25')
rng(np.where(K > 1, 1 / K, 0), 'score that ranks 2-25 hold (claim: 0.001)'); rng(np.where(K > 5, 1 / K, 0), 'score that ranks 6-25 hold')
for k, at in ((10, 2), (1, 2), (3, 6), (5, 6), (10, 6)):
    c = np.where(K >= at, 1 / K - np.where(K + k <= 25, 1 / (K + k), 0), 0); rng(c, f'cost: insert {k} at rank {at}')
