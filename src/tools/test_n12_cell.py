"""Offline tests of src/tools/n12_cell.py with the real c2a helpers. /opt/anaconda3/bin/python -I src/tools/test_n12_cell.py"""
import copy, csv, json, os, tempfile, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
nb = json.load(open(os.path.join(ROOT, 'notebooks/casmi-p532-n12/casmi-p532-n12.ipynb')))
code = [''.join(c['source']) for c in nb['cells'] if c['cell_type'] == 'code']
c2 = next(s for s in code if 'def _c2_neural(' in s); n12 = next(s for s in code if 'def _n12_picks(' in s)
g = {'__name__': 'c2_test', 'IS_RERUN': True, 'NB_T0': time.time()}
exec(compile(c2, 'c2', 'exec'), g); g['__name__'] = 'n12_test'; exec(compile(n12, 'n12', 'exec'), g)
# 5 isomers C9H10O3 + 1 other formula
iso = ['COc1cc(CC=O)ccc1O', 'CCOC(=O)c1ccc(O)cc1', 'O=C(O)CCc1ccc(O)cc1', 'COc1ccc(CC(=O)O)cc1', 'OC(Cc1ccccc1)C(=O)O']
other = 'CCCCCCCC(=O)O'
L = iso[:2] + [other] + iso[2:]
NE = ['em', 'cv', 'xa', 'iso', 'mg', 'apb', 'fd', 'fdb']; JN = ['_v10_out', '_v9_out', '_cp_out', '_v11_out']
def mk(win=1, neon_for=8, jn_for=4, ig=None, sig=(0.0, 2.0)):
    base = [0.1, 0.05, -1.0, 0.0, -0.1, -0.2]
    S = dict(top25=list(L), valid=[True] * 6, sig=[-.5] * 6, neon={}, order=list(L))
    S['sig'][0], S['sig'][win] = sig
    for k, n in enumerate(NE):
        v = list(base); v[win] = 2.0 if k < neon_for else -2.0; S['neon'][n] = v
    E = {}
    for k, n in enumerate(JN):
        v = list(base); v[win] = 2.0 if k < jn_for else -2.0; E[n] = {'m': dict(zip(L, v))}
    if ig is not None:
        v = list(base); v[win] = ig; E['_ice_out'] = {'m': dict(zip(L, v))}
    return {'m': S}, E
f, k = g['_c2_chem']()
def run(skip=(), final=None, **a):
    S, E = mk(**a); p, st = g['_n12_picks'](final or {'m': list(L)}, S, E, f, k, skip); return p, st
def fires(n, **a):
    p, st = run(**a); assert len(p) == n, (a, st); return p
p = fires(1); assert p[0]['chal'] == L[1] and p[0]['rank'] == 2 and p[0]['neon'] == 8 and p[0]['jn'] == 4
assert g['_n12_apply']({'m': list(L)}, p)['m'] == [L[1], L[0]] + L[2:]
fires(1, neon_for=7); fires(0, neon_for=6); fires(1, jn_for=3); fires(0, jn_for=2)
fires(0, ig=-2.0); fires(1, ig=2.0); fires(0, sig=(0.0, 0.9)); fires(0, win=2); fires(1, win=5); fires(0, skip={'m'})
fires(0, final={'m': [L[0], other]}); fires(0, final={'m': [L[0]]})
# cap: 30 lists, 20 fire, largest margin first
S0, E0 = mk(); S, E, F = {}, {n: {} for n in JN}, {}
for i in range(30):
    s = copy.deepcopy(S0['m']); s['sig'][1] = 1.5 + i / 10; S[f'q{i}'] = s; F[f'q{i}'] = list(L)
    for n in JN: E[n][f'q{i}'] = E0[n]['m']
p, st = g['_n12_picks'](F, S, E, f, k); assert len(p) == 20 and p[0]['mid'] == 'q29' and p[-1]['mid'] == 'q10', st
# file test, live mode: 20 rows change, the rest is equal; then missing state = error and no change
with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, 'submission.csv')
    rows = [(m, ';'.join(x)) for m, x in F.items()] + [('z', 'CCO;CCN')]
    w = csv.writer(open(path, 'w', newline='')); w.writerow(['molecule_id', 'smiles']); w.writerows(rows)
    w = None; import gc; gc.collect()
    json.dump({'written': 1, 'fired': [{'mid': 'q29'}]}, open(os.path.join(d, 'c2a_real_audit.json'), 'w'))
    g['_N12_STATE'], g['_C2_E160_STATE'] = S, E
    g['_n12_run'](d)
    new = {r['molecule_id']: r['smiles'] for r in csv.DictReader(open(path))}
    ch = [m for m, x in rows if new[m] != x]
    assert len(ch) == 20 and 'q29' not in ch and 'z' not in ch and list(new) == [m for m, _ in rows], ch
    before = open(path).read(); g['_N12_STATE'] = None
    try: g['_n12_run'](d); raise SystemExit('no error')
    except RuntimeError: pass
    assert open(path).read() == before
    g['_N12_STATE'], g['NB_T0'] = S, time.time() - 8.95 * 3600; g['_n12_run'](d); assert open(path).read() == before
    g['IS_RERUN'], g['NB_T0'] = False, time.time(); g['_n12_run'](d); assert open(path).read() == before
print('ALL TESTS PASSED')
