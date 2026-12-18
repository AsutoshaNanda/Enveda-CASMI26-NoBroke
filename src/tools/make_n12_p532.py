"""Build notebooks/casmi-p532-n12 = public 0.532 notebook (cosmorin, notebooks/p532) + 1 new cell (src/tools/n12_cell.py).

The 0.532 fusion cell gets 3 small added lines that export its model scores. Nothing else in it changes.
  /opt/anaconda3/bin/python -I src/tools/make_n12_p532.py
"""
import glob, json, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
NAME = 'casmi-p532-n12'
src = glob.glob(os.path.join(ROOT, 'notebooks/p532/*.ipynb'))[0]
nb = json.load(open(src))
meta = json.load(open(os.path.join(ROOT, 'notebooks/p532/kernel-metadata.json')))
EDITS = [
    ('    new_preds: List[str] = []\n', '    _n12 = {}   # ours: score export for the N12 cell\n'),
    ('        sc = -np.log1p(ix) + w_log * sig\n',
     "        _n12[mid] = dict(top25=list(top25), valid=[bool(v) for v in valid], sig=[float(v) for v in sig],\n"
     "                         neon={nm: [float(v) for v in model_scores[nm][mid]] for nm in model_names})\n"),
    ('        reordered = [top25[i] for i in order]\n', None),
    ('    audit.update(\n        status="written",\n', "    globals()['_N12_STATE'] = _n12\n"),
]
cells = nb['cells']
hit = [i for i, c in enumerate(cells) if c['cell_type'] == 'code' and 'def run_neon17_e160_12arch_fdb_fusion(' in ''.join(c['source'])]
assert len(hit) == 1 and hit[0] == len(cells) - 2, hit
s = ''.join(cells[hit[0]]['source'])
for old, add in EDITS:
    assert s.count(old) == 1, (s.count(old), old)
    if add is None:
        s = s.replace(old, old + "        _n12[mid]['order'] = list(reordered)\n")
    else:
        s = s.replace(old, add + old)
cells[hit[0]]['source'] = s.splitlines(True)
cell = open(os.path.join(ROOT, 'src/tools/n12_cell.py')).read()
compile(s, 'neon', 'exec'); compile(cell, 'n12', 'exec')
new = dict(cells[hit[0]], source=cell.splitlines(True))
if 'id' in new:
    new['id'] = 'n12rank1vote'
cells.insert(len(cells) - 1, new)
for c in cells:
    if c['cell_type'] == 'code':
        c['outputs'], c['execution_count'] = [], None
out = os.path.join(ROOT, 'notebooks', NAME)
os.makedirs(out, exist_ok=True)
json.dump(nb, open(os.path.join(out, NAME + '.ipynb'), 'w'), ensure_ascii=False, separators=(',', ':'))
meta.pop('id_no', None)
meta.update(id='itsasup/' + NAME, title=NAME, code_file=NAME + '.ipynb', is_private=True)
json.dump(meta, open(os.path.join(out, 'kernel-metadata.json'), 'w'), indent=1)
print(NAME, len(cells), 'cells', os.path.getsize(os.path.join(out, NAME + '.ipynb')), 'bytes')
