"""Original peak lists (no top-100 cut) of the val/test timsTOF test-adduct spectra, for the FPNet comparison.
-> data/work/scorer/eval_peaks.npz (spec = index into spectra.npz; CSR off/mz/it).
Run after build_data.py: /opt/anaconda3/envs/casmi/bin/python src/scorer/build_eval_peaks.py
"""
import os

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = os.path.join(ROOT, 'data', 'work', 'scorer')
S = np.load(os.path.join(OUT, 'spectra.npz'))
st = pd.read_parquet(os.path.join(OUT, 'structs.parquet'), columns=['metric_key'])
sp = pd.read_csv(os.path.join(OUT, 'split.csv'))
split_of = dict(zip(sp.metric_key, sp.split))
key = st.metric_key.to_numpy()[S['sid']]
sp_of = np.array([split_of.get(k, '') for k in key])
# val / test: timsTOF test-adduct spectra; hval / htest (heavy, 6 Dec): any instrument, test adducts
want = ((np.isin(sp_of, ['val', 'test']) & (S['tims'] == 1)) | np.isin(sp_of, ['hval', 'htest'])) & (S['add'] < 10)
spec = np.where(want)[0]
rows = S['row'][spec]
t = pq.read_table(os.path.join(ROOT, 'data', 'raw', 'train.parquet'),
                  columns=['ms2_mzs', 'ms2_normalized_intensities'])
mzs = t.column('ms2_mzs').take(rows).to_pylist()
its = t.column('ms2_normalized_intensities').take(rows).to_pylist()
off = np.concatenate([[0], np.cumsum([len(x) for x in mzs])]).astype(np.int64)
np.savez(os.path.join(OUT, 'eval_peaks.npz'), spec=spec, off=off,
         mz=np.concatenate(mzs).astype(np.float64), it=np.concatenate(its).astype(np.float64))
print('eval spectra', len(spec), 'peaks', off[-1])
