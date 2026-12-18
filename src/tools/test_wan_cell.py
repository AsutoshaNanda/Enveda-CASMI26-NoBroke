"""Tests for the WAN cell (12 Dec 2026): 1. real code on the clean0 practice set (p521_base lists), 2. safety cases.
  <venv>/python src/tools/test_wan_cell.py <dir with analog_core.py> <dir with analog_lib.pkl>"""
import json, os, pickle, shutil, sys, tempfile, multiprocessing as mp
import numpy as np, pandas as pd
src, libdir = sys.argv[1], sys.argv[2]
sys.path.insert(0, src)
import analog_core as ac
import lightgbm as lgb
R = 'data/work/runs/p521_base/clean0'; P = 'data/work/practice/clean0'
LIB = pickle.load(open(os.path.join(libdir, 'analog_lib.pkl'), 'rb'))
te = pd.read_parquet(P + '/test.parquet').sort_values('base_peak_intensity', ascending=False)
Q = {}
for r in te.itertuples(index=False):
    m, i = ac.top_peaks(r.ms2_mzs, r.ms2_normalized_intensities, r.precursor_mz)
    if len(m) >= 3: Q.setdefault(r.molecule_id, []).append((r.adduct, float(r.precursor_mz), m, i))


def dump(k):                                           # the same steps as the notebook's analog cell (dump mode)
    model = lgb.Booster(model_file=os.path.join(src, 'analog_ranker3.txt')); q = Q[k]
    dm, _ = ac.direct_match(LIB, q); nb = ac.neighbours(LIB, q); c = ac.generate_candidates(LIB, nb) if nb else None
    if c is None or c.empty: return k, None
    f = ac.add_fp_features(ac.features(c, q), None, None, None); f['pred'] = model.predict(f[model.feature_name()], num_threads=1)
    top = f.sort_values('pred', ascending=False).drop_duplicates('ik14').head(200)
    return k, dict(direct=float(dm), cands={a: float(b) for a, b in zip(top.ik14, top.pred)}, smiles={a: b for a, b in zip(top.ik14.head(40), top.smiles.head(40))})


def load(work, comp, rerun):
    g = {'_WAN_TEST': True, 'COMP': comp, 'IS_RERUN': rerun, '__name__': 'nb'}
    nb = json.load(open('notebooks/casmi-p531-wan/casmi-p531-wan.ipynb')); cs = [''.join(c['source']) for c in nb['cells']]
    exec([s for s in cs if s.startswith('# ===== Ours: the weak group (helper)')][0], g)
    exec([s for s in cs if s.startswith('# ===== ours (12 Dec): WAN')][0], g)
    return g


if __name__ == '__main__':
    with mp.get_context('fork').Pool(10) as p: A = {k: v for k, v in p.imap_unordered(dump, list(Q)) if v}
    print('analog records', len(A), 'of', len(Q), '; direct < 0.8:', sum(v['direct'] < .8 for v in A.values()))
    w = tempfile.mkdtemp()
    def fresh():
        for f in os.listdir(w): os.remove(os.path.join(w, f))
        shutil.copy(R + '/submission.csv', w)
        for n in ('submission_pre_apex_extlib.csv', 'submission_pre_uniq.csv'): shutil.copy(f'{R}/stages/{n}', w)
        shutil.copy(R + '/submission.csv', w + '/submission_before_vt.csv')
        shutil.copy('data/work/runs/p512icegl/clean0_raw/diag/frozen_candidate_evidence.parquet', w)
        json.dump(A, open(w + '/analog_cands.json', 'w'))
    rd = lambda n: dict(pd.read_csv(f'{w}/{n}', dtype=str, keep_default_na=False).values)
    fresh(); g = load(w, P, True); base = rd('submission.csv'); au = g['_wan_run'](w, g); out = rd('submission.csv')
    assert au['status'] == 'written' and au['changed'] == sum(base[m] != out[m] for m in base) and os.path.exists(w + '/submission_pre_wan.csv')
    key = g['_wan_key_fn'](); t = pd.read_csv(P + '/truth.csv'); tk = dict(zip(t.molecule_id, t.metric_key))
    def rr(S, m):
        ks = []; [ks.append(x) for x in map(key, S[m].split(';')) if x not in ks]
        return 1 / (ks.index(tk[m]) + 1) if tk[m] in ks else 0.0
    ch = [m for m in base if base[m] != out[m]]; a = np.array([rr(base, m) for m in ch]); b = np.array([rr(out, m) for m in ch])
    print(f'clean0: changed {len(ch)} of {len(base)}; MRR of changed lists {a.mean():.4f} -> {b.mean():.4f}; up {(b > a).sum()} down {(b < a).sum()}; total effect {(b - a).sum() / len(base):+.4f}')
    for hold, k in ((1, 10), (1, 1), (5, 3), (5, 5), (5, 10), (5, 15), (10, 10)):
        c = np.array([rr({m: ';'.join(g['_wan_list'](base[m].split(';'), A[m], key, hold, k)[0])}, m) for m in ch]); print(f'   cost on clean0, insert {k:2d} at rank {hold + 1:2d}: {(c - a).sum() / len(base):+.4f}')
    print('rank-1 right in the weak lists', (a == 1).mean().round(3), '; answer at ranks 2-25', ((a > 0) & (a < 1)).mean().round(3), '; missing', (a == 0).mean().round(3))
    # safety cases
    fresh(); g = load(w, P, False); au = g['_wan_run'](w, g); assert au['status'] == 'commit dry run' and rd('submission.csv') == base and au['with_analogs'] > 0; print('commit dry run keeps the file: OK')
    assert all(base[m].split(';')[:5] == out[m].split(';')[:5] for m in base); print('ranks 1-5 never move: OK')
    fresh(); os.remove(w + '/analog_cands.json'); g = load(w, P, True)
    try: g['_wan_run'](w, g); raise SystemExit('no error')
    except FileNotFoundError: assert rd('submission.csv') == base; print('missing input keeps the file: OK')
    import time
    fresh(); g = load(w, P, True); g['NB_T0'] = time.time() - 8.95 * 3600; assert g['_wan_run'](w, g)['status'] == 'late' and rd('submission.csv') == base; print('late session keeps the file: OK')
    M, n = g['_wan_list'](['CCO', 'CCN'], dict(cands={'a': 3., 'b': 2., 'c': 1.}, smiles={'a': 'OCC', 'b': 'CCCl', 'c': 'CCBr'}), key, 1, 1); assert M == ['CCO', 'CCCl', 'CCN'] and n == 1; print('order and duplicate rule: OK')
    for rerun in (True, False):                       # short lists, as in the Kaggle commit run (v1 failed here)
        fresh(); short = {m: ';'.join(x.split(';')[:1 + i % 7]) for i, (m, x) in enumerate(base.items())}
        for n in ('submission.csv', 'submission_before_vt.csv'): pd.DataFrame(short.items(), columns=['molecule_id', 'smiles']).to_csv(f'{w}/{n}', index=False)
        g = load(w, P, rerun); au = g['_wan_run'](w, g); o = rd('submission.csv'); assert au['kept_error'] == 0 and au['changed'] > 0
        assert all(o[m].split(';')[:min(5, len(short[m].split(';')))] == short[m].split(';')[:5] for m in short) and (rerun or o == short)
    print('short lists (1 to 7 molecules), live and commit: OK')
    fresh(); g = load(w, P, True); f0 = g['_wan_list']; bad = ch[0]; Lb = base[bad].split(';')
    g['_wan_list'] = lambda L, *a: (_ for _ in ()).throw(ValueError('x')) if L == Lb else f0(L, *a)
    au = g['_wan_run'](w, g); o = rd('submission.csv'); assert au['kept_error'] == 1 and o[bad] == base[bad] and au['changed'] == len(ch) - 1; print('1 bad molecule keeps its list, the others change: OK')
    print('ALL TESTS PASSED')
