"""Sparse molecule features (feats.mol_feats) for every structure in a used formula group -> data/work/scorer/fps.npz
(CSR: off[sid]..off[sid+1] into idx/val; structures outside the groups get an empty row).
Run: /opt/anaconda3/envs/casmi/bin/python src/scorer/build_fps.py
"""
import os, sys, time
from multiprocessing import Pool

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import feats  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'work', 'scorer')


def work(smis):
    return [feats.mol_feats(s) for s in smis]


def main():
    s = pd.read_parquet(os.path.join(OUT, 'structs.parquet'), columns=['sid', 'smiles'])
    g = np.load(os.path.join(OUT, 'groups.npz'))
    need = np.unique(np.concatenate([g['tr_sid'], g['ev_sid']]))
    smi = s.smiles.to_numpy()
    chunks = [smi[need[i:i + 2000]] for i in range(0, len(need), 2000)]
    t = time.time()
    with Pool(10) as p:
        res = [r for part in p.imap(work, chunks) for r in part]
    print('features', len(res), 'bad', sum(r is None for r in res), f'{time.time() - t:.0f}s', flush=True)
    n = len(s)
    lens = np.zeros(n, dtype=np.int64)
    for sid, r in zip(need, res):
        lens[sid] = 0 if r is None else len(r[0])
    off = np.concatenate([[0], np.cumsum(lens)])
    idx = np.zeros(off[-1], dtype=np.int16)
    val = np.zeros(off[-1], dtype=np.uint8)
    for sid, r in zip(need, res):
        if r is not None:
            idx[off[sid]:off[sid + 1]], val[off[sid]:off[sid + 1]] = r
    ok = np.zeros(n, dtype=bool)
    ok[need] = [r is not None for r in res]
    np.savez(os.path.join(OUT, 'fps.npz'), off=off, idx=idx, val=val, ok=ok, n_feat=feats.N_FEAT)
    print('nnz', off[-1], 'mean per molecule', round(off[-1] / max(1, ok.sum()), 1), flush=True)


if __name__ == '__main__':
    main()
