# ── VALIDATION HARNESS (added in front of the public notebook; see guides/09-q01-harness.md) ──────────────
# It runs the unchanged pipeline on 1 practice suite, without a leak of the practice answers:
#  1. It builds a redirect input folder FARM. FARM links every attached dataset, EXCEPT the competition data
#     and the practice pack. The rest of this notebook reads FARM in place of /kaggle/input (path rewrite).
#  2. In FARM, the competition folder holds: train.parquet WITHOUT the excluded rows of the suite,
#     test.parquet = the timsTOF practice spectra, sample_submission.csv = their molecule ids.
#  3. It scans the outside libraries (read-only) and lists the held-out structures that they hold
#     (external_presence.csv). The local scorer leaves those class 2 and 3 molecules out (a known leak).
import glob as _h_glob, hashlib as _h_hashlib, json as _h_json, os as _h_os, sys as _h_sys, time as _h_time
from pathlib import Path as _H_Path
import numpy as _h_np, pandas as _h_pd, pyarrow as _h_pa, pyarrow.parquet as _h_pq

SUITE = '__SUITE__'
_H_T0 = _h_time.time()
_H_REAL = _H_Path('/kaggle/input')
_H_FARM = _H_Path('__FARM__')
_H_SLUG = 'enveda-CASMI26-molecule-id-mass-spectra'
_H_OUT = _H_Path('/kaggle/working/harness'); _H_OUT.mkdir(parents=True, exist_ok=True)

_h_comp = next((p for p in (_H_REAL / 'competitions' / _H_SLUG, _H_REAL / _H_SLUG, _H_REAL / _H_SLUG.lower())
                if (p / 'train.parquet').is_file()), None)
assert _h_comp is not None, 'harness: attach the competition data'
_h_hits = sorted(_h_glob.glob(str(_H_REAL / '**' / 'holdout_inchikey14.csv'), recursive=True), key=len)
assert _h_hits, 'harness: attach the private dataset casmi-valid-pack'
_h_pack = _H_Path(_h_hits[0]).parent
# Kaggle unzips the suite folders of the pack; find the suite at any depth (shortest path first)
_h_st = sorted(_h_pack.rglob('suite_test.parquet'), key=lambda q: len(str(q)))
_h_st = [q for q in _h_st if q.parent.name == SUITE]
assert _h_st, f'harness: suite {SUITE} is not in the pack'
_h_suite = _h_st[0].parent
assert (_h_suite / 'library_exclude_rows.npy').is_file(), f'harness: no exclusion list for {SUITE}'
# Hidden folders, by the path as written AND by the resolved target (mounts can be links). Lesson L14.
_h_hidden_paths = {str(_h_comp), str(_h_pack)}
_h_hidden_real = {_h_comp.resolve(), _h_pack.resolve()}


def _h_mirror(src, dst, depth=0, seen=None):
    """Copy the folder TREE of src as real folders, and link only the FILES (lesson L20).
    A Python 3.13 Path.rglob does not go into a linked folder; with real folders, every search works."""
    seen = set() if seen is None else seen
    real = src.resolve()
    if real in seen or depth > 20:
        return
    seen.add(real)
    dst.mkdir(parents=True, exist_ok=True)
    for e in sorted(src.iterdir()):
        r = e.resolve()
        if str(e) in _h_hidden_paths or r in _h_hidden_real:
            continue
        if e.is_dir():
            _h_mirror(e, dst / e.name, depth + 1, seen)
        elif not (dst / e.name).exists():
            (dst / e.name).symlink_to(r)


if _H_FARM.exists():
    import shutil as _h_shutil
    _h_shutil.rmtree(_H_FARM)
_h_mirror(_H_REAL, _H_FARM)
_h_fcomp = _H_FARM / 'competitions' / _H_SLUG
_h_fcomp.mkdir(parents=True, exist_ok=True)
# guard: no file of the real competition data or of the pack can be reached through FARM
for _h_p in _H_FARM.rglob('*'):
    _h_rp = str(_h_p.resolve())
    assert not any(_h_rp == str(h) or _h_rp.startswith(str(h) + _h_os.sep) for h in _h_hidden_real), \
        f'harness: hidden data visible in FARM at {_h_p}'
    assert _h_p.name not in ('holdout_inchikey14.csv', 'suite_test.parquet', 'library_exclude_rows.npy'), \
        f'harness: pack file visible in FARM at {_h_p}'

# ── class 3 block (lessons L30, L33). Only for a class 3 suite: _H_C3 is None for other suites.
# It removes the practice answers from the database candidate stores IN FARM (real copies; the datasets stay
# unchanged). First it proves that the inputs are the ones that the probe scanned (row counts, sha256 of the hit
# rows), then it blocks, then it checks each hit row again. class3_candidates_left must be 0, or the run stops here.
_H_C3 = __C3__
_h_c3_report = None
if _H_C3:
    import types as _h_types, lzma as _h_lzma, base64 as _h_b64
    _H_C3 = _h_json.loads(_h_lzma.decompress(_h_b64.b85decode(_H_C3)))
    _h_c3m = _h_types.ModuleType('c3_block'); exec(compile(_H_C3['block_src'], 'c3_block', 'exec'), _h_c3m.__dict__)
    _h_c3_report = _h_c3m.run(str(_H_FARM), _H_C3)
    _H_C3 = None   # the pipeline cells must not see the block data
    _h_c3_report['seconds'] = round(_h_time.time() - _H_T0, 1)
    (_H_OUT / 'c3_block_report.json').write_text(_h_json.dumps(_h_c3_report, indent=1))
    print('harness: class 3 block', _h_json.dumps(_h_c3_report)[:1500])
    assert _h_c3_report['class3_candidates_left'] == 0, 'harness: class 3 answers are still in a database store'

# train.parquet without the excluded rows (query spectra; all spectra of class 2 and 3 truths)
_h_ex = _h_np.sort(_h_np.load(_h_suite / 'library_exclude_rows.npy'))
_h_pf = _h_pq.ParquetFile(_h_comp / 'train.parquet')
_h_w = _h_pq.ParquetWriter(_h_fcomp / 'train.parquet', _h_pf.schema_arrow)
_h_off, _h_kept = 0, 0
for _h_g in range(_h_pf.num_row_groups):
    _h_t = _h_pf.read_row_group(_h_g)
    _h_idx = _h_np.arange(_h_off, _h_off + _h_t.num_rows)
    _h_keep = ~_h_np.isin(_h_idx, _h_ex)
    _h_t = _h_t.filter(_h_pa.array(_h_keep))
    _h_w.write_table(_h_t)
    _h_off += len(_h_idx); _h_kept += _h_t.num_rows
_h_w.close()
assert _h_off - _h_kept == len(_h_ex), f'harness: removed {_h_off - _h_kept} rows, expected {len(_h_ex)}'
del _h_t, _h_idx, _h_keep

_h_all = _h_pd.read_parquet(_h_suite / 'suite_test.parquet')
# The hidden test is timsTOF only. The public pipeline stops when a molecule gets no Engine 2 list, and that
# happens for non-timsTOF spectra (2 QqQ molecules in slow0, lesson L25). So it gets only timsTOF spectra,
# and the molecules without one (group C) are listed in harness_dropped.csv and left out of the score.
if 'instrument_type' in _h_all.columns:
    _h_test = _h_all[_h_all['instrument_type'].astype(str) == 'timsTOF'].reset_index(drop=True)
else:
    _h_test = _h_all
_h_dropped = sorted(set(_h_all['molecule_id'].astype(str)) - set(_h_test['molecule_id'].astype(str)))
_h_pd.DataFrame({'molecule_id': _h_dropped, 'reason': 'no timsTOF spectrum (the hidden test is timsTOF only)'}).to_csv(
    _H_OUT / 'harness_dropped.csv', index=False)
_h_test.to_parquet(_h_fcomp / 'test.parquet', index=False)
_h_ids = sorted(_h_test['molecule_id'].astype(str).unique())
_h_pd.DataFrame({'molecule_id': _h_ids, 'smiles': ';'.join(['CCO'] * 25)}).to_csv(
    _h_fcomp / 'sample_submission.csv', index=False)

# read-only scan: which held-out structures have SPECTRA in an outside file (a leak for class 2 and 3).
# Only files that hold spectra or spectrum embeddings count. Structure lists (pools, splits) do not count:
# for them, class 3 is "class 2-like" (lesson L16). Lesson L21.
_h_hold = _h_pd.read_csv(_h_pack / 'holdout_inchikey14.csv')
_h_k14 = dict(zip(_h_hold['inchikey14'], _h_hold['metric_key']))
# The same rule as src/kaggle_harness/leak_rule.py (lesson L26): peaks or embeddings, or an index of them.
# A file name such as "spectra_folds" or a precursor m/z column alone does not make a spectral file.
_H_SPEC_COLS = {'mzs', 'ms2_mzs', 'intensities', 'ms2_normalized_intensities', 'peaks', 'ms2_peaks',
                'mz_array', 'intensity_array', 'embedding', 'embeddings'}
_H_SPEC_NAME = ('dreams', 'ext_meta', 'spec_meta', 'external_delta')
_h_rows, _h_files = [], []
for _h_f in sorted(_h_glob.glob(str(_H_FARM / '**' / '*.parquet'), recursive=True)):
    if '/competitions/' in _h_f:
        continue
    try:
        _h_sch = _h_pq.ParquetFile(_h_f).schema_arrow
        _h_cols = [c for c in _h_sch.names if 'inchikey' in c.lower()]
        if not _h_cols:
            continue
        _h_low = {c.lower() for c in _h_sch.names}
        _h_kind = 'spectral' if (_h_low & _H_SPEC_COLS or any(n in _h_os.path.basename(_h_f).lower()
                                                               for n in _H_SPEC_NAME)) else 'structures'
        _h_v = _h_pq.read_table(_h_f, columns=_h_cols[:1]).column(0).to_pylist()
        _h_found = {_h_k14[str(x)[:14]] for x in _h_v if x is not None and str(x)[:14] in _h_k14}
        _h_rel = _h_f.replace(str(_H_FARM), '')
        _h_files.append({'file': _h_rel, 'kind': _h_kind, 'held_out_found': len(_h_found),
                         'columns': sorted(_h_sch.names)})
        _h_rows += [{'metric_key': k, 'file': _h_rel, 'kind': _h_kind} for k in _h_found]
    except Exception as _h_e:
        print('harness: scan skipped', _h_f, type(_h_e).__name__)
_h_pres = _h_pd.DataFrame(_h_rows, columns=['metric_key', 'file', 'kind'])
_h_pres.to_csv(_H_OUT / 'external_presence.csv', index=False)
_h_spec = _h_pres[_h_pres['kind'] == 'spectral']

_h_manifest = {'suite': SUITE, 'farm': str(_H_FARM), 'train_rows_kept': int(_h_kept),
               'train_rows_removed': int(_h_off - _h_kept), 'test_spectra': int(len(_h_test)),
               'test_molecules': len(_h_ids), 'dropped_molecules': len(_h_dropped), 'test_filter': 'timsTOF only',
               'held_out_with_outside_spectra': int(_h_spec['metric_key'].nunique()),
               'class3_candidates_left': (_h_c3_report or {}).get('class3_candidates_left'),
               'class3_block': _h_c3_report,
               'scanned_files': _h_files,
               'python': _h_sys.version.split()[0],
               'test_sha256': _h_hashlib.sha256((_h_fcomp / 'test.parquet').read_bytes()).hexdigest(),
               'setup_seconds': round(_h_time.time() - _H_T0, 1)}
(_H_OUT / 'harness_manifest.json').write_text(_h_json.dumps(_h_manifest, indent=1))
print('harness ready:', _h_json.dumps(_h_manifest)[:600])
