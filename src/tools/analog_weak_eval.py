"""Offline check for the weak-group analog insert (12 Dec 2026).
Question: for a molecule that is in NO library, how often is the right structure among the top generated analogs?
Queries: the enveda-np-examples molecules (positive spectra only). Each query's own structure is removed from the library,
so the query acts as a new (class 3) molecule. The analog code is the public V66AG code (extracted from the 0.531 notebook).
FP features are off (NaN): the public FPNet A+B models trained on these structures, so they would leak.

  <venv>/python src/tools/analog_weak_eval.py <dir with analog_core.py> <out.parquet> [limit]
"""
import os, sys, time, pickle, multiprocessing as mp
import numpy as np, pandas as pd
src, out = sys.argv[1], sys.argv[2]
limit = int(sys.argv[3]) if len(sys.argv) > 3 else 0
sys.path.insert(0, src)
import analog_core as ac
import lightgbm as lgb
TRAIN = 'data/raw/train.parquet'
t0 = time.time()
cache = os.path.join(os.path.dirname(out), 'analog_lib.pkl')
if os.path.exists(cache):
    LIB = pickle.load(open(cache, 'rb'))
else:
    LIB = ac.library_from_parquet(TRAIN); pickle.dump(LIB, open(cache, 'wb'), protocol=4)
print(f'library {len(LIB.prec):,} spectra {len(LIB.structs):,} structures {time.time()-t0:.0f}s', flush=True)
q = pd.read_parquet(TRAIN, filters=[('ingest_lib', '==', 'enveda-np-examples')])
q = q.sort_values('base_peak_intensity', ascending=False)
SIDX = dict(zip(LIB.structs.ik14, range(len(LIB.structs))))
Q = {}
for r in q.itertuples(index=False):
    if r.ionization_mode != 'positive':
        continue
    m, i = ac.top_peaks(r.ms2_mzs, r.ms2_normalized_intensities, r.precursor_mz)
    if len(m) >= 3:
        Q.setdefault(r.inchikey14, []).append((r.adduct, float(r.precursor_mz), m, i))
MODE = q.groupby('inchikey14').ionization_mode.apply(lambda x: (x == 'positive').all()).to_dict()
print('query molecules', len(Q), flush=True)


def one(k):
    model = lgb.Booster(model_file=os.path.join(src, 'analog_ranker3.txt')); feats = model.feature_name()
    qs, ex = Q[k], SIDX.get(k, -1)
    dm, _ = ac.direct_match(LIB, qs, ex)
    nb = ac.neighbours(LIB, qs, ex)
    r = dict(key=k, pos_only=MODE[k], direct=dm, n_nb=len(nb), n_cands=0, rank=0, top_pred=np.nan, nb_best=nb[0][1] if nb else 0.0)
    if nb:
        c = ac.generate_candidates(LIB, nb)
        if len(c):
            f = ac.add_fp_features(ac.features(c, qs), None, None, None)
            f['pred'] = model.predict(f[feats], num_threads=1); f = f.sort_values('pred', ascending=False).drop_duplicates('ik14')
            ks = list(f.ik14); r.update(n_cands=len(ks), top_pred=float(f.pred.iloc[0]), rank=ks.index(k) + 1 if k in ks else 0)
    return r


if __name__ == '__main__':
    ks = list(Q)[:limit or None]
    with mp.get_context('fork').Pool(10) as p:
        R = []
        for j, r in enumerate(p.imap_unordered(one, ks)):
            R.append(r)
            if j % 25 == 0: print(j, f'{time.time()-t0:.0f}s', flush=True)
    d = pd.DataFrame(R); d.to_parquet(out)
    def rep(x, n):
        k = x['rank']
        print(f"{n:42s} n={len(x):3d} generated {(k>0).mean():.3f} top1 {(k==1).mean():.3f} top3 {((k>0)&(k<=3)).mean():.3f} top5 {((k>0)&(k<=5)).mean():.3f} top24 {((k>0)&(k<=24)).mean():.3f} "
              f"| value at ranks 2+ {np.where((k>0)&(k<=24),1/(k+1.0),0).mean():.4f} top5 only {np.where((k>0)&(k<=5),1/(k+1.0),0).mean():.4f}")
    rep(d, 'all'); w = d[d.direct < .80]; rep(w, 'no library match (<0.80)'); rep(w[w.pos_only], 'and positive spectra only')
    h = w[w.top_pred >= w.top_pred.median()]; rep(h, 'upper half by ranker score'); rep(w[w.top_pred < w.top_pred.median()], 'lower half')
