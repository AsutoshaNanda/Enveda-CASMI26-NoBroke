"""Our scorer against FPNet fold 0 on the same groups and candidates (stop check 1, part 1).

usage: /opt/anaconda3/envs/llms/bin/python src/scorer/compare.py <local run dir>
Reads eval_groups.npz, test_scores.npz, fpnet_scores.npz. A group counts only if both models score its truth.
Fusion: z(FPNet) + w * z(ours) inside the group (z = (x - mean) / sample std, like gl_fuse); w chosen on val,
reported on test. 95% intervals: 2,000 bootstrap draws of the groups.
"""
import json, sys

import numpy as np

run = sys.argv[1]
E = dict(np.load(f'{run}/eval_groups.npz'))
O = dict(np.load(f'{run}/test_scores.npz'))
Fp = dict(np.load(f'{run}/fpnet_scores.npz'))


def z(x):
    x = np.asarray(x, np.float64)
    if len(x) < 2 or not np.std(x, ddof=1) > 0:
        return np.zeros_like(x)
    return (x - x.mean()) / x.std(ddof=1)


def per_group(split, proto):
    off = E[f'{split}_{proto}_off']
    o, f = O[f'{split}_{proto}_scores'], Fp[f'{split}_{proto}_scores']
    out = []
    for g in range(len(off) - 1):
        a, b = o[off[g]:off[g + 1]], f[off[g]:off[g + 1]]
        ok = np.isfinite(b)
        if not ok[0] or ok.sum() < 2:
            continue
        out.append((a[ok], b[ok]))
    return out


def rr(s):
    return 1.0 / (1 + (s > s[0]).sum())


def stats(groups, w=None):
    ours = np.array([rr(a) for a, b in groups])
    fp = np.array([rr(b) for a, b in groups])
    res = dict(n=len(groups), ours_mrr=ours.mean(), ours_top1=(ours == 1).mean(), fpnet_mrr=fp.mean(),
               fpnet_top1=(fp == 1).mean())
    if w is not None:
        fu = np.array([rr(z(b) + w * z(a)) for a, b in groups])
        res.update(fusion_w=w, fusion_mrr=fu.mean(), fusion_top1=(fu == 1).mean())
        rng = np.random.default_rng(0)
        idx = rng.integers(0, len(groups), (2000, len(groups)))
        d1 = (ours - fp)[idx].mean(1)
        d2 = (fu - fp)[idx].mean(1)
        res.update(ours_minus_fpnet_ci=[np.percentile(d1, 2.5), np.percentile(d1, 97.5)],
                   fusion_minus_fpnet_ci=[np.percentile(d2, 2.5), np.percentile(d2, 97.5)])
    return {k: (round(float(v), 4) if np.isscalar(v) else [round(float(x), 4) for x in v]) for k, v in res.items()}


report = {}
for proto in ('c25', 'call'):
    vg, tg = per_group('val', proto), per_group('test', proto)
    grid = [0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0]
    best_w = max(grid, key=lambda w: np.mean([rr(z(b) + w * z(a)) for a, b in vg]))
    report[proto] = dict(val=stats(vg, best_w), test=stats(tg, best_w))
json.dump(report, open(f'{run}/compare.json', 'w'), indent=1)
print(json.dumps(report, indent=1))
