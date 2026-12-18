"""Make OUR copy of the public 0.531 notebook (ozertuu, six-model isomer fusion + neural rank-1 swap) with our isomer
scorer as a 7th fusion member. The original stays unchanged in notebooks/p531.

  /opt/anaconda3/bin/python src/scorer/make_iso_p531.py --lam 0.5 --suffix iso05

Changes in the copy (nothing else):
  1. A new plain cell before the fusion cell (e160_0524_strat_k1_6p_h1n1): the ISO cell of make_iso_notebook.py
     (scores the first ISO_TOPN candidates of each molecule; any failure -> ISO_SCORES = {} -> the fusion runs as before).
     ISO_TOPN = 40, because the fusion cell re-orders the list (Spectral-FC, AN2 insert) before its top-25 fusion.
  2. The fusion cell (stored as zlib + base64): in step 6, when our score dict for the molecule is not empty, it is
     added as a 7th z-term with weight ISO_LAM (the 6 public weights stay; their sum is 1.00). Rank 1 stays locked,
     as in the public cell. The audit gets n_iso_fused.
  3. kernel-metadata.json: new id (main account, private), plus the dataset itsasup/casmi26-isomer-scorer-v2.
"""
import argparse, base64, json, os, re, zlib, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.insert(0, os.path.dirname(__file__))
from make_iso_notebook import ISO_CELL  # noqa: E402

SRC = 'notebooks/p531'
FUSION_TAG = 'e160_0524_strat_k1_6p_h1n1'
ANCHOR = "            # True-Benchmark Verified: FUSE_KEEP1 = True (lock Rank 1 unconditionally, fuse Ranks 2-25 with 6P!)\n"
ADD = """            # ours: our isomer scorer as a 7th z-term (weight ISO_LAM); no score dict -> the 6 public terms only
            _isod = globals().get('ISO_SCORES', {}).get(_mid, {})
            if isinstance(_isod, dict) and sum(1 for _s in _top25[1:] if _isod.get(_s) is not None) >= 2:
                _sdicts = list(_sdicts) + [_isod]
                _lams = list(_lams) + [float(globals().get('ISO_LAM_BY_MID', {}).get(_mid, globals().get('ISO_LAM', 0.0)))]
                _audit['n_iso_fused'] = _audit.get('n_iso_fused', 0) + 1
"""


def iso_cell(a):
    s = (ISO_CELL.replace('__LAM1__', repr(float(a.lam if a.lam1 is None else a.lam1))).replace('__LAM__', repr(float(a.lam)))
         .replace('__MAXMASS__', repr(float(a.max_mass))).replace('__TTA__', repr(int(a.tta))))
    old = "            _icands[str(_r.molecule_id)] = [s for s in _raw.split(_isep) if s][:25]\n"
    assert s.count(old) == 1
    s = s.replace(old, old.replace('[:25]', '[:ISO_TOPN]'))
    old2 = "        _ikw = dict(max_mass=ISO_MAX_MASS, tta=ISO_TTA) if ISO_TTA else dict(max_mass=ISO_MAX_MASS)\n"
    assert s.count(old2) == 1
    s = s.replace(old2, old2 + "        _ikw['top_n'] = ISO_TOPN\n")
    s = s.replace("ISO_TTA = ", "ISO_TOPN = 40         # candidates scored per molecule (the fusion cell re-orders before its top 25)\nISO_TTA = ", 1)
    s = s.replace('The next cell adds the score as a 4th z-term in rerank_multi\n# (weight ISO_LAM; ICE and GL keep 0.5 / 0.5).',
                  'The next cell adds the score as a 7th z-term in the six-model\n# isomer fusion (weight ISO_LAM; the 6 public weights stay).')
    compile(s, 'iso_cell', 'exec')
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--lam', type=float, required=True)
    ap.add_argument('--lam1', type=float, default=None)
    ap.add_argument('--max_mass', type=float, default=1160.0)
    ap.add_argument('--tta', type=int, default=8)
    ap.add_argument('--dataset', default='itsasup/casmi26-isomer-scorer-v2')
    ap.add_argument('--suffix', required=True)
    a = ap.parse_args()
    src = os.path.join(ROOT, SRC)
    meta = json.load(open(os.path.join(src, 'kernel-metadata.json')))
    nb = json.load(open(os.path.join(src, meta['code_file'])))
    cells = nb['cells']
    hits = [i for i, c in enumerate(cells) if c['cell_type'] == 'code' and FUSION_TAG in ''.join(c['source'])]
    assert len(hits) == 1, hits
    i = hits[0]
    s = ''.join(cells[i]['source'])
    blobs = re.findall(r"_E160_CELL35_Z = '([A-Za-z0-9+/=]+)'", s)
    assert len(blobs) == 1
    code = zlib.decompress(base64.b64decode(blobs[0])).decode('utf-8')
    assert code.count(ANCHOR) == 1, 'fusion cell text changed: check the patch'
    code = code.replace(ANCHOR, ADD + ANCHOR)
    compile(code, 'fusion_cell', 'exec')
    blob = base64.b64encode(zlib.compress(code.encode('utf-8'), 9)).decode('ascii')
    assert zlib.decompress(base64.b64decode(blob)).decode('utf-8') == code
    s = s.replace(blobs[0], blob)
    cells[i]['source'] = s.splitlines(keepends=True)
    cells[i]['outputs'], cells[i]['execution_count'] = [], None
    cells.insert(i, {'cell_type': 'code', 'metadata': {}, 'execution_count': None, 'outputs': [],
                     'source': iso_cell(a).splitlines(keepends=True)})
    name = f'casmi-p531-{a.suffix}'
    out = os.path.join(ROOT, 'notebooks', name)
    os.makedirs(out, exist_ok=True)
    meta = {k: v for k, v in meta.items() if k != 'id_no'}
    meta.update(id=f'itsasup/{name}', title=name, code_file=f'{name}.ipynb', is_private=True)
    if a.dataset not in meta['dataset_sources']:
        meta['dataset_sources'] = list(meta['dataset_sources']) + [a.dataset]
    json.dump(nb, open(os.path.join(out, meta['code_file']), 'w'), separators=(',', ':'))
    json.dump(meta, open(os.path.join(out, 'kernel-metadata.json'), 'w'), indent=1)
    print('wrote', os.path.relpath(out, ROOT), 'cells', len(cells), 'ISO cell at', i, 'lam', a.lam,
          'size', os.path.getsize(os.path.join(out, meta['code_file'])))


if __name__ == '__main__':
    main()
