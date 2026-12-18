"""Make 2 leaderboard PROBE copies of the public 0.531 notebook (notebooks/p531). Nothing in the pipeline changes.
A probe adds 1 cell at the end that rewrites submission.csv. It measures where the 0.531 comes from on the hidden test.

  /opt/anaconda3/bin/python src/tools/make_probe_p531.py

  top1   keep only rank 1 of each list                 -> public score = Hit@1 (share of molecules right at rank 1)
  drop1  remove rank 1, ranks 2-25 move up by 1         -> public score = P2 + P3/2 + P4/3 + ... (Pk = share with the answer at rank k)

With the base score M = Hit@1 + P2/2 + P3/3 + ...:
  tail       = M - top1               (what ranks 2-25 give now)
  P2 approx  = 2 * (drop1 - tail) - (small terms P3/3 + P4/6 + ...)   (molecules 1 swap away from rank 1)
These 2 numbers give the ceiling of any re-ranking of the current lists (the user's question of 10 Dec).
The probes do NOT raise the score. Push and submit only with the user's OK (shared team slots).
"""
import copy, json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SRC = os.path.join(ROOT, 'notebooks', 'p531')
NB = 'casmi26-public-lb-0-531-neural-rank-1-swap-on.ipynb'

PROBE_CELL = '''# ===== ours (10 Dec): LEADERBOARD PROBE "{mode}" (measurement only; the pipeline above is unchanged) =====
# top1 : keep only rank 1 of each list.  drop1 : remove rank 1, ranks 2-25 move up by 1.
import csv as _pr_csv
from pathlib import Path as _pr_path
_pr_mode = '{mode}'
_pr_file = _pr_path('/kaggle/working/submission.csv')
with _pr_file.open(encoding='utf8', newline='') as _f:
    _pr_rows = list(_pr_csv.DictReader(_f))
_pr_n = {{'lists': 0, 'empty_after': 0}}
for _r in _pr_rows:
    _L = [s for s in _r['smiles'].split(';') if s]
    _pr_n['lists'] += 1
    _L = _L[:1] if _pr_mode == 'top1' else _L[1:]
    if not _L:                       # an empty list could break the scorer: methane scores 0 for every test molecule
        _pr_n['empty_after'] += 1
        _L = ['C']
    _r['smiles'] = ';'.join(_L)
with _pr_file.open('w', encoding='utf8', newline='') as _f:
    _w = _pr_csv.DictWriter(_f, fieldnames=['molecule_id', 'smiles'])
    _w.writeheader()
    for _r in _pr_rows:
        _w.writerow({{'molecule_id': _r['molecule_id'], 'smiles': _r['smiles']}})
print(f'probe {{_pr_mode}}: {{_pr_n}}')
'''


def main():
    nb0 = json.load(open(os.path.join(SRC, NB)))
    meta0 = json.load(open(os.path.join(SRC, 'kernel-metadata.json')))
    for mode in ('top1', 'drop1'):
        nb = copy.deepcopy(nb0)
        cell = {'cell_type': 'code', 'execution_count': None, 'metadata': {}, 'outputs': [],
                'source': PROBE_CELL.format(mode=mode).splitlines(keepends=True)}
        nb['cells'].insert(len(nb['cells']) - 1, cell)          # after "Final checks", before "Credits"
        for c in nb['cells']:                                    # clear outputs (commit-stuck tip, thread 766361)
            if c['cell_type'] == 'code':
                c['outputs'] = []; c['execution_count'] = None
        name = f'casmi-p531-probe-{mode}'
        out = os.path.join(ROOT, 'notebooks', name)
        os.makedirs(out, exist_ok=True)
        json.dump(nb, open(os.path.join(out, name + '.ipynb'), 'w'), indent=1)
        meta = dict(meta0, id=f'itsasup/{name}', title=name, code_file=name + '.ipynb', is_private=True)
        meta.pop('id_no', None)
        json.dump(meta, open(os.path.join(out, 'kernel-metadata.json'), 'w'), indent=1)
        print('built', out, len(nb['cells']), 'cells')


if __name__ == '__main__':
    main()
