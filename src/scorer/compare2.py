"""Second comparison (6 Dec, user requests): heavy molecules by mass, 1-spectrum molecules, test-time augmentation.

usage: /opt/anaconda3/envs/llms/bin/python src/scorer/compare2.py <run dir> [<run dir> ...]
Each run dir needs eval_groups.npz, test_scores.npz and fpnet_scores.npz (FPNet fold 0; the eval groups are the same
for all runs of the same data, so one FPNet file serves all). Protocol c25 (truth + up to 24 isomers).
Fusion = z(FPNet) + w * z(ours), z with ddof 1 inside the group (like gl_fuse). Weights are chosen on the val split of
the same kind (val for test, hval for htest) and reported on the other split. 95% intervals: 2,000 group bootstraps.
"""
import json, os, sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
W = [0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0]
MASS_BINS = [0, 500, 800, 1160, 1500, 10 ** 6]


def z(x):
    x = np.asarray(x, np.float64)
    if len(x) < 2:
        return np.zeros_like(x)
    sd = x.std(ddof=1)
    return (x - x.mean()) / sd if sd > 0 else np.zeros_like(x)


def rr(s):
    return 1.0 / (1 + (s > s[0]).sum())


def groups(E, O, Fp, split, tag=''):
    off, so = E[f'{split}_c25_off'], E[f'{split}_spec_off']
    cand = E[f'{split}_c25']
    o, f = O[f'{split}_c25{tag}_scores'], Fp[f'{split}_c25_scores']
    out = []
    for g in range(len(off) - 1):
        a, b = o[off[g]:off[g + 1]], f[off[g]:off[g + 1]]
        ok = np.isfinite(b)
        if not ok[0] or ok.sum() < 2:
            continue
        out.append(dict(a=a[ok], b=b[ok], truth=int(cand[off[g]]), n=int(so[g + 1] - so[g])))
    return out


def ci(d, seed=0):
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), (2000, len(d)))
    m = d[idx].mean(1)
    return [round(float(np.percentile(m, 2.5)), 4), round(float(np.percentile(m, 97.5)), 4)]


def fused(gs, w_of):
    return np.array([rr(z(g['b']) + w_of(g) * z(g['a'])) for g in gs])


def main(runs):
    mass = pd.read_parquet(os.path.join(ROOT, 'data', 'work', 'scorer', 'structs.parquet'), columns=['mass']).mass.to_numpy()
    rep = {}
    for run in runs:
        E = dict(np.load(f'{run}/eval_groups.npz'))
        O = dict(np.load(f'{run}/test_scores.npz'))
        Fp = dict(np.load(f'{run}/fpnet_scores.npz'))
        name = os.path.basename(run.rstrip('/'))
        R = rep[name] = {}
        has_tta = 'val_c25_tta_scores' in O
        for tag in [''] + (['_tta'] if has_tta else []):
            for pick, show in (('val', 'test'), ('hval', 'htest')):
                if f'{pick}_c25_off' not in E:
                    continue
                gp, gs = groups(E, O, Fp, pick, tag), groups(E, O, Fp, show, tag)
                w = max(W, key=lambda x: fused(gp, lambda g: x).mean())
                # spectrum-count-aware weight: w1 for 1-spectrum groups, wN for the rest (both chosen on the pick split)
                w1 = max(W, key=lambda x: fused([g for g in gp if g['n'] == 1], lambda g: x).mean())
                wn = max(W, key=lambda x: fused([g for g in gp if g['n'] > 1], lambda g: x).mean())
                for sp, gg in ((pick, gp), (show, gs)):
                    ours = np.array([rr(g['a']) for g in gg])
                    fp = np.array([rr(g['b']) for g in gg])
                    fu = fused(gg, lambda g: w)
                    fn = fused(gg, lambda g: w1 if g['n'] == 1 else wn)
                    one = np.array([g['n'] == 1 for g in gg])
                    m = np.array([mass[g['truth']] for g in gg])
                    row = dict(n=len(gg), ours=round(ours.mean(), 4), ours_top1=round((ours == 1).mean(), 4),
                               fpnet=round(fp.mean(), 4), fpnet_top1=round((fp == 1).mean(), 4), w=w,
                               fusion=round(fu.mean(), 4), fusion_minus_fpnet_ci=ci(fu - fp),
                               w1=w1, wn=wn, fusion_nspec=round(fn.mean(), 4),
                               one_spec=dict(n=int(one.sum()), ours=round(ours[one].mean(), 4) if one.any() else None,
                                             fpnet=round(fp[one].mean(), 4) if one.any() else None,
                                             fusion_w=round(fu[one].mean(), 4) if one.any() else None,
                                             fusion_w1=round(fn[one].mean(), 4) if one.any() else None))
                    bins = {}
                    for lo, hi in zip(MASS_BINS[:-1], MASS_BINS[1:]):
                        s = (m > lo) & (m <= hi)
                        if s.sum() >= 5:
                            bins[f'{lo}-{hi}'] = dict(n=int(s.sum()), ours=round(ours[s].mean(), 4),
                                                      fpnet=round(fp[s].mean(), 4), fusion=round(fu[s].mean(), 4),
                                                      gain=round((fu - fp)[s].mean(), 4), gain_ci=ci((fu - fp)[s]))
                    row['mass_bins'] = bins
                    R[f'{sp}{tag}'] = row
        for k, v in R.items():
            print(f"{name:7s} {k:10s} n {v['n']:5d} | ours {v['ours']:.4f} | FPNet {v['fpnet']:.4f} | fusion w{v['w']} "
                  f"{v['fusion']:.4f} {v['fusion_minus_fpnet_ci']} | n-aware w1 {v['w1']} wN {v['wn']} {v['fusion_nspec']:.4f}"
                  f" | 1-spec {v['one_spec']}")
            for b, x in v['mass_bins'].items():
                if k.startswith('h') or b != '0-500':
                    print(f"            mass {b:10s} {x}")
        json.dump(R, open(f'{run}/compare2.json', 'w'), indent=1)


if __name__ == '__main__':
    main(sys.argv[1:])
