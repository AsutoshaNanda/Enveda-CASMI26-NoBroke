"""Build notebooks/casmi-p531-wan: the public 0.531 notebook + the WAN cell (src/tools/wan_cell.py). 12 Dec 2026.
2 changes only: (1) the analog dump keeps 40 SMILES per molecule (was 5); (2) the WAN cell runs before "Final checks".
  python src/tools/make_wan_p531.py"""
import copy, json, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SRC = os.path.join(ROOT, 'notebooks', 'p531'); NB = 'casmi26-public-lb-0-531-neural-rank-1-swap-on.ipynb'
NAME = 'casmi-p531-wan'
OLD = 'smiles={k: s for k, s in zip(top.ik14.head(5), top.smiles.head(5))})'
NEW = 'smiles={k: s for k, s in zip(top.ik14.head(40), top.smiles.head(40))})'
nb0 = json.load(open(os.path.join(SRC, NB))); nb = copy.deepcopy(nb0)
hit = [i for i, c in enumerate(nb['cells']) if c['cell_type'] == 'code' and OLD in ''.join(c['source'])]
assert len(hit) == 1, hit
s = ''.join(nb['cells'][hit[0]]['source']); assert s.count(OLD) == 1
nb['cells'][hit[0]]['source'] = s.replace(OLD, NEW).splitlines(keepends=True)
last = [i for i, c in enumerate(nb['cells']) if ''.join(c['source']).startswith('# Final checks: the analog channel finished')]
assert len(last) == 1
cell = open(os.path.join(ROOT, 'src', 'tools', 'wan_cell.py')).read()
nb['cells'].insert(last[0], {'cell_type': 'code', 'execution_count': None, 'metadata': {}, 'outputs': [], 'source': cell.splitlines(keepends=True)})
for c in nb['cells']:
    if c['cell_type'] == 'code': c['outputs'] = []; c['execution_count'] = None
a = [''.join(c['source']) for c in nb0['cells']]; b = [''.join(c['source']) for c in nb['cells']]
b2 = b[:last[0]] + b[last[0] + 1:]
diff = [i for i, (x, y) in enumerate(zip(a, b2)) if x != y]; assert len(a) == len(b2) and diff == hit, diff
out = os.path.join(ROOT, 'notebooks', NAME); os.makedirs(out, exist_ok=True)
json.dump(nb, open(os.path.join(out, NAME + '.ipynb'), 'w'), indent=1)
meta = dict(json.load(open(os.path.join(SRC, 'kernel-metadata.json'))), id=f'itsasup/{NAME}', title=NAME, code_file=NAME + '.ipynb', is_private=True)
meta.pop('id_no', None); json.dump(meta, open(os.path.join(out, 'kernel-metadata.json'), 'w'), indent=1)
print('built', out, len(nb['cells']), 'cells; changed cell', hit, '; new cell at', last[0], '; bytes', os.path.getsize(os.path.join(out, NAME + '.ipynb')))
