"""Make OUR copy of the champion notebook with the isomer scorer as the 4th re-rank term (the original stays unchanged).

  /opt/anaconda3/bin/python src/scorer/make_iso_notebook.py --lam 1.0 [--src notebooks/casmi-baseline-p521-q12b-m0v2]

Changes in the copy (nothing else):
  1. A new plain cell before the ICE+GL cell: ISO cell (scores the top-25 candidates with iso_infer.py of the dataset
     itsasup/casmi26-isomer-scorer; any failure -> ISO_SCORES = {} -> the ICE+GL cell runs exactly as before).
  2. The ICE+GL cell: rerank_multi gets a 3rd score dict ISO_SCORES[mid] with weight ISO_LAM, and the cell saves the
     ICE, GL and ISO scores of every molecule to /kaggle/working/icegl_scores.json (exact offline replay of any weight).
  3. kernel-metadata.json: new id, plus the dataset itsasup/casmi26-isomer-scorer.
"""
import argparse, json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))

ISO_CELL = '''# ===== Our isomer scorer (own model: DreaMS fine-tuned on the competition train data + fingerprint encoder) =====
# Scores the top-25 candidates of each molecule. The next cell adds the score as a 4th z-term in rerank_multi
# (weight ISO_LAM; ICE and GL keep 0.5 / 0.5). Candidates above ISO_MAX_MASS Da get no score (no check data there).
# Any failure -> ISO_SCORES = {} -> the next cell runs exactly as before.
ISO_LAM = __LAM__          # weight of molecules with 2 or more spectra
ISO_LAM_1 = __LAM1__        # weight of molecules with 1 spectrum (their spectra are weaker: fewer peaks)
ISO_MAX_MASS = __MAXMASS__
ISO_TTA = __TTA__           # test-time augmentation copies (0 = off)
ISO_SCORES, ISO_LAM_BY_MID, ISO_INFO = {}, {}, {'status': 'not run'}
import json as _ij, time as _it, sys as _isys
from pathlib import Path as _IP
_it0 = _it.time()
try:
    _ileft = (8.75 * 3600 - (_it.time() - float(NB_T0)) - 300.0) if isinstance(globals().get('NB_T0'), (int, float)) else float('inf')
    _ihits = sorted(_IP('/kaggle/input').rglob('iso_infer.py'), key=lambda p: len(str(p)))
    if not _ihits:
        ISO_INFO['status'] = 'isomer scorer dataset not attached'
    elif _ileft < 1800.0:
        ISO_INFO['status'] = f'skipped: session guard ({_ileft:.0f} s left)'
    else:
        import pandas as pd
        _idir = str(_ihits[0].parent)
        _isys.path.insert(0, _idir)
        import iso_infer as _iso
        _isub_path = (_IP(ROOT) / 'submission.csv') if 'ROOT' in globals() else _IP('/kaggle/working/submission.csv')
        _isub = pd.read_csv(_isub_path, dtype=str, keep_default_na=False)
        _icol = 'smiles' if 'smiles' in _isub.columns else 'predicted_smiles'
        _itest_hits = sorted([p for p in _IP('/kaggle/input').rglob('test.parquet') if 'sample_submission' not in str(p)], key=lambda p: len(str(p)))
        _itest = pd.read_parquet(_itest_hits[0])
        _icands = {}
        for _r in _isub.itertuples(index=False):
            _raw = str(getattr(_r, _icol))
            _isep = ';' if ';' in _raw else ' '
            _icands[str(_r.molecule_id)] = [s for s in _raw.split(_isep) if s][:25]
        _ikw = dict(max_mass=ISO_MAX_MASS, tta=ISO_TTA) if ISO_TTA else dict(max_mass=ISO_MAX_MASS)
        ISO_SCORES, _iinfo = _iso.score_lists(_itest, _icands, _idir, **_ikw)
        _ins = _iinfo.pop('n_spec', {})
        ISO_LAM_BY_MID = {m: (ISO_LAM_1 if k == 1 else ISO_LAM) for m, k in _ins.items()}
        ISO_INFO.update(_iinfo, status='ok', lam=ISO_LAM, lam_1=ISO_LAM_1, max_mass=ISO_MAX_MASS,
                        test_file=str(_itest_hits[0]))
        try:
            import torch as _itorch
            _itorch.cuda.empty_cache()
        except Exception:
            pass
except Exception as _e:
    ISO_SCORES = {}
    ISO_INFO['status'] = f'fallback, no 4th term: {type(_e).__name__}: {str(_e)[:200]}'
ISO_INFO['seconds'] = round(_it.time() - _it0, 1)
print('[iso]', _ij.dumps(ISO_INFO, default=str), flush=True)
'''

OLD_CALL = '''                                               [_ice_m if isinstance(_ice_m, dict) else {}, _gl_m if isinstance(_gl_m, dict) else {}],
                                               [0.5, 0.5], top_n=25, min_covered=2)'''
NEW_CALL = '''                                               [_ice_m if isinstance(_ice_m, dict) else {}, _gl_m if isinstance(_gl_m, dict) else {},
                                                globals().get('ISO_SCORES', {}).get(_mid, {})],
                                               [0.5, 0.5, float(globals().get('ISO_LAM_BY_MID', {}).get(_mid, globals().get('ISO_LAM', 0.0)))], top_n=25, min_covered=2)'''
OLD_DUMP_ANCHOR = '''            _new_df = _sub_orig.copy()'''
NEW_DUMP = '''            try:   # ISO: save the scores for an exact offline replay of other weights (no effect on the submission)
                with open('/kaggle/working/icegl_scores.json', 'w') as _f_iso:
                    json.dump(dict(ice=_ice_out, gl=_gl_out, iso=globals().get('ISO_SCORES', {}),
                                   iso_lam=globals().get('ISO_LAM'), iso_lam_by_mid=globals().get('ISO_LAM_BY_MID', {}),
                                   formulas=_formulas_by_mid,
                                   top25={k: v[:25] for k, v in _all_cands_by_mid.items()}), _f_iso, default=str)
            except Exception as _e_iso:
                print('[iso] score dump failed:', _e_iso)
            _new_df = _sub_orig.copy()'''


def fill(a):
    lam1 = a.lam if a.lam1 is None else a.lam1
    return (ISO_CELL.replace('__LAM1__', repr(float(lam1))).replace('__LAM__', repr(float(a.lam)))
            .replace('__MAXMASS__', repr(float(a.max_mass))).replace('__TTA__', repr(int(a.tta))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default='notebooks/casmi-baseline-p521-q12b-m0v2')
    ap.add_argument('--lam', type=float, required=True)
    ap.add_argument('--lam1', type=float, default=None, help='weight for 1-spectrum molecules (default = --lam)')
    ap.add_argument('--max_mass', type=float, default=500.0)
    ap.add_argument('--tta', type=int, default=0)
    ap.add_argument('--dataset', default='itsasup/casmi26-isomer-scorer')
    ap.add_argument('--suffix', default='iso')
    a = ap.parse_args()
    src = os.path.join(ROOT, a.src)
    meta = json.load(open(os.path.join(src, 'kernel-metadata.json')))
    nb = json.load(open(os.path.join(src, meta['code_file'])))
    cells = nb['cells']
    hits = [i for i, c in enumerate(cells) if 'Forward MS/MS Isomer Fusion v2' in ''.join(c['source'])]
    assert len(hits) == 1, hits
    i = hits[0]
    s = ''.join(cells[i]['source'])
    assert s.count(OLD_CALL) == 1 and s.count(OLD_DUMP_ANCHOR) == 1, 'cell text changed: check the patch'
    s = s.replace(OLD_CALL, NEW_CALL).replace(OLD_DUMP_ANCHOR, NEW_DUMP)
    cells[i]['source'] = s.splitlines(keepends=True)
    cells[i]['outputs'], cells[i]['execution_count'] = [], None
    iso = {'cell_type': 'code', 'metadata': {}, 'execution_count': None, 'outputs': [],
           'source': fill(a).splitlines(keepends=True)}
    cells.insert(i, iso)
    compile(fill(a), 'iso_cell', 'exec')
    DATASET = a.dataset
    compile(s, 'icegl_cell', 'exec')
    name = f"{os.path.basename(src.rstrip('/'))}-{a.suffix}"
    out = os.path.join(ROOT, 'notebooks', name)
    os.makedirs(out, exist_ok=True)
    meta = dict(meta, id=f"itsasup/{name}", title=name, code_file=f'{name}.ipynb')
    meta['dataset_sources'] = list(meta['dataset_sources']) + ([DATASET] if DATASET not in meta['dataset_sources'] else [])
    json.dump(nb, open(os.path.join(out, meta['code_file']), 'w'), separators=(',', ':'))
    json.dump(meta, open(os.path.join(out, 'kernel-metadata.json'), 'w'), indent=1)
    print('wrote', os.path.relpath(out, ROOT), 'cells', len(cells), 'ISO cell at', i, 'lam', a.lam,
          'size', os.path.getsize(os.path.join(out, meta['code_file'])))


if __name__ == '__main__':
    main()
