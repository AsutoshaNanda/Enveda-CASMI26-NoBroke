"""Score the fixed val/test groups of a scorer run with the public fold-safe FPNet model 0 (never trained on FPNet
fold-0 structures; our val/test structures are all fold-0). Same input path as FPNet's own eval_ckpt.py:
original peaks, merge_spectra over the group's spectra, prep_peaks, collate; score = candidate bits . logits.

usage: python fpnet_eval.py --run <scorer run dir> --data <scorer data dir> --code <dir with casmi/> \
         --ckpt fpnet_fold0.pt --pool_fp pool_fp.npy
Writes <run>/fpnet_scores.npz: {split}_{protocol}_scores aligned with eval_groups.npz (NaN = not in the pool).
"""
import argparse, json, os, sys

import numpy as np
import torch

ap = argparse.ArgumentParser()
for k in ('run', 'data', 'code', 'ckpt', 'pool_fp'):
    ap.add_argument('--' + k, required=True)
a = ap.parse_args()
sys.path.insert(0, a.code)
from casmi import chem, fpnet                       # noqa: E402
from casmi.spectra import merge_spectra             # noqa: E402

dev = 'cuda'
E = dict(np.load(os.path.join(a.run, 'eval_groups.npz')))
S = dict(np.load(os.path.join(a.data, 'spectra.npz')))
R = dict(np.load(os.path.join(a.data, 'eval_peaks.npz')))
pos_of = {int(j): i for i, j in enumerate(R['spec'])}
PFP = torch.as_tensor(np.load(a.pool_fp, mmap_mode='r')[:], device=dev)
n_pool = PFP.shape[0]
try:
    ck = torch.load(a.ckpt, map_location='cpu', weights_only=True)
    m = fpnet.FPNet(ck['nbits'], d=ck['d'], layers=ck['layers'], heads=ck.get('heads', 8))
    m.load_state_dict(ck['model'])
    model = m.to(dev).eval()
except Exception:
    model = fpnet.load_model(a.ckpt, dev)
adducts = [str(x) for x in S['adducts']]
dtype = fpnet.autocast_dtype(dev)
out, summary = {}, {}
for split in [x for x in ('val', 'test', 'hval', 'htest') if f'{x}_spec_off' in E]:
    soff, spec = E[f'{split}_spec_off'], E[f'{split}_spec']
    items = []
    for g in range(len(soff) - 1):
        idxs = [int(j) for j in spec[soff[g]:soff[g + 1]]]
        pairs = [(R['mz'][R['off'][pos_of[j]]:R['off'][pos_of[j] + 1]],
                  R['it'][R['off'][pos_of[j]]:R['off'][pos_of[j] + 1]]) for j in idxs]
        i = idxs[0]
        if len(idxs) == 1:
            mz, it = pairs[0]
        else:
            mz, it = merge_spectra(pairs)
        ces = S['ce'][idxs]
        ces = ces[np.isfinite(ces)]
        ce = float(ces.mean()) if len(ces) else float('nan')
        pm, pi = fpnet.prep_peaks(mz, it, float(S['prec'][i]))
        items.append(dict(mz=pm, it=pi, prec=float(S['prec'][i]),
                          adduct_ix=chem.adduct_index(adducts[int(S['add'][i])] if int(S['add'][i]) < len(adducts)
                                                      else '<unk>'),
                          ce=0.0 if np.isnan(ce) else ce, ce_known=0.0 if np.isnan(ce) else 1.0,
                          n_merged=min(len(idxs), 8), mode=1.0 if int(S['pos'][i]) == 1 else -1.0))
    Z = []
    with torch.no_grad():
        for s in range(0, len(items), 128):
            inp = fpnet.collate(items[s:s + 128], dev)
            with torch.autocast('cuda', dtype=dtype):
                Z.append(model(*inp)[0].float())
    Z = torch.cat(Z)
    for proto in ('c25', 'call'):
        cand, coff = E[f'{split}_{proto}'], E[f'{split}_{proto}_off']
        scores, ranks = [], []
        for g in range(len(coff) - 1):
            c = cand[coff[g]:coff[g + 1]]
            sc = np.full(len(c), np.nan, dtype=np.float32)
            ok = c < n_pool
            if ok.any():
                bits = fpnet.unpack_gpu(PFP[torch.as_tensor(c[ok], device=dev)], model.nbits)
                sc[ok] = (bits @ Z[g]).cpu().numpy()
            scores.append(sc)
            if np.isfinite(sc[0]):
                ranks.append(int((np.nan_to_num(sc, nan=-1e30) > sc[0]).sum()) + 1)
        out[f'{split}_{proto}_scores'] = np.concatenate(scores)
        r = np.array(ranks)
        summary[f'{split}_{proto}'] = dict(n=len(r), top1=float((r == 1).mean()), mrr=float((1 / r).mean()))
np.savez(os.path.join(a.run, 'fpnet_scores.npz'), **out)
json.dump(summary, open(os.path.join(a.run, 'fpnet_summary.json'), 'w'), indent=1)
print(json.dumps(summary, indent=1))
