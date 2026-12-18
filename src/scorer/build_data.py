"""Build the training data of our own isomer scorer (hidden card, 6 Dec 2026).

Output folder: data/work/scorer/
  excluded_keys.csv   every structure that must not enter training, early stop or the negatives (practice and sealed
                      suites), with the reason
  split.csv           metric_key -> train / val / test / np_panel (val + test = FPNet fold-0 timsTOF structures)
  structs.parquet     one row per candidate structure: sid, metric_key, smiles, formula, src, np_likeness
  spectra.npz         peak arrays (top 100 peaks after the pipeline peak filter) + metadata per spectrum
  groups.npz          per formula: the candidate sids for training (no E, no val/test) and for evaluation (no E)
  leak_check.json     the checks that the training set holds no excluded structure

Data lessons applied: 3 (group by metric key), 4 (same peak filter as the test: mz <= precursor + 2.2 Da, height > 0;
then the card rule: no peak above precursor + 0.05 Da),
5 (missing collision energy is NOT a model input; the trainer fills it at random).
Run: /opt/anaconda3/envs/casmi/bin/python src/scorer/build_data.py [--frac 0.01]
"""
import argparse, glob, json, os, sys, time

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DATA = os.path.join(ROOT, 'data')
OUT = os.path.join(DATA, 'work', 'scorer')
DL = os.environ.get('SCORER_DL', '/private/tmp/claude-501/s/935544391147/scratchpad/dl')
PEAK_LIMIT_DA = 2.2
# Card rule "Remove peaks above the precursor" (added 6 Dec, after the pipeline filter above): keep peaks up to the
# precursor m/z + 0.05 Da. The precursor peak stays (0.05 Da = 43 ppm at 1,159 Da); its isotope peaks (+1.003 Da) and
# all higher peaks go. Isotope peaks carry no isomer information. The Kaggle step MUST apply the same cut.
ABOVE_PREC_TOL_DA = 0.05
NPEAK = 100
SEED = 20261206
N_VAL, N_TEST = 3000, 3000
# Heavy held-out sets (added 6 Dec, user request): no timsTOF train molecule is above 500 Da, but the hidden test reaches
# 1,159 Da. hval / htest = FPNet fold-0 structures in these mass bins (any instrument, test adducts), half each; the
# cap keeps most heavy molecules in training. Own RNG (SEED + 1): val / test stay exactly as before.
HEAVY_BINS = [((500, 800), 1200), ((800, 1160), 800), ((1160, 1500), 10 ** 9), ((1500, 10 ** 6), 10 ** 9)]
TEST_ADDUCTS = ['[M+H]+', '[M+NH4]+', '[M+Na]+', '[M+K]+', '[M-H2O+H]+', '[M-2H2O+H]+', '[M-H]-', '[M-H2O-H]-',
                '[M+CH2O2-H]-', '[M+Cl]-']
OTHER_ADDUCTS = ['[2M+Na]+', '[2M+H]+', '[2M-H]-', '[M]+', '[M+C2H4O2-H]-', '[2M+CH2O2-H]-', '[M+2H]2+']
ADDUCTS = TEST_ADDUCTS + OTHER_ADDUCTS          # id len(ADDUCTS) = any other adduct


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def excluded_keys():
    """Practice and sealed structures (metric keys). Pool key == metric key (checked 6 Dec, 274,188 of 274,188)."""
    rows = []
    h = pd.read_csv(os.path.join(DATA, 'work', 'holdout_keys.csv'))
    rows += [(k, 'holdout_keys') for k in h.metric_key]
    v = pd.read_csv(os.path.join(DATA, 'work', 'export', 'casmi-valid-pack', 'holdout_inchikey14.csv'))
    rows += [(k, 'valid_pack_holdout') for k in v.metric_key] + [(k, 'valid_pack_holdout_ik14') for k in v.inchikey14]
    for f in sorted(glob.glob(os.path.join(DATA, 'work', 'practice', '*', 'truth.csv'))):
        suite = os.path.basename(os.path.dirname(f))
        rows += [(k, 'practice_' + suite) for k in pd.read_csv(f).metric_key]
    e = pd.DataFrame(rows, columns=['metric_key', 'reason']).dropna()
    return e.groupby('metric_key').reason.apply(lambda x: ';'.join(sorted(set(x)))).reset_index()


def peaks(mz, it, prec):
    """Pipeline peak filter, base-peak normalisation, then the 100 highest peaks in m/z order (DreaMS input)."""
    mz = np.asarray(mz, dtype=np.float64)
    it = np.asarray(it, dtype=np.float64)
    keep = (mz <= prec + PEAK_LIMIT_DA) & (it > 0) & np.isfinite(mz) & np.isfinite(it)   # pipeline filter
    keep &= mz <= prec + ABOVE_PREC_TOL_DA                                                 # card: no peak above prec
    mz, it = mz[keep], it[keep]
    if len(mz) == 0:
        return None
    if len(mz) > NPEAK:
        idx = np.sort(np.argsort(it, kind='stable')[-NPEAK:])
        mz, it = mz[idx], it[idx]
    o = np.argsort(mz, kind='stable')
    mz, it = mz[o], it[o]
    it = it / it.max()
    return mz, it


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--frac', type=float, default=1.0, help='share of training structures to keep (smoke run)')
    ap.add_argument('--out', default=OUT)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rng = np.random.default_rng(SEED)

    # ---------------------------------------------------------------- structures and the exclusion set E
    E = excluded_keys()
    E.to_csv(os.path.join(a.out, 'excluded_keys.csv'), index=False)
    Eset = set(E.metric_key)
    log('excluded keys', len(Eset))

    keys = pd.read_parquet(os.path.join(DATA, 'work', 'metric_keys.parquet'),
                           columns=['normalized_smiles', 'metric_key'])
    meta = pq.read_table(os.path.join(DATA, 'raw', 'train.parquet'),
                         columns=['normalized_smiles', 'molecular_formula', 'instrument_type', 'adduct']).to_pandas()
    meta['row'] = np.arange(len(meta))
    meta = meta.merge(keys, on='normalized_smiles', how='left')
    assert meta.metric_key.notna().all(), 'train rows without a metric key'
    meta = meta.sort_values('row').reset_index(drop=True)
    log('train rows', len(meta), 'structures', meta.metric_key.nunique())

    # ---------------------------------------------------------------- held-out structures (FPNet fold 0, timsTOF)
    fp_split = pd.read_parquet(os.path.join(DL, 'fpnet', 'split.parquet'))
    fold0 = set(fp_split.loc[fp_split.fold == 'hold', 'key'])
    tims_test_add = meta[(meta.instrument_type == 'timsTOF') & meta.adduct.isin(TEST_ADDUCTS)]
    cand_h = sorted((set(tims_test_add.metric_key) & fold0) - Eset)
    rng.shuffle(cand_h)
    val_keys, test_keys = set(cand_h[:N_VAL]), set(cand_h[N_VAL:N_VAL + N_TEST])
    all_keys = set(meta.metric_key)
    panel = (set(fp_split.loc[fp_split.fold == 'np', 'key']) & all_keys) - Eset   # NP test set (FPNet never saw it)
    pmass = pd.read_parquet(os.path.join(DL, 'pool', 'pool_meta.parquet'), columns=['key', 'mass'])
    pmass = dict(zip(pmass.key, pmass.mass))
    hrng = np.random.default_rng(SEED + 1)
    test_add_keys = set(meta.loc[meta.adduct.isin(TEST_ADDUCTS), 'metric_key'])
    hval_keys, htest_keys = set(), set()
    for (lo, hi), cap in HEAVY_BINS:
        c = sorted(k for k in (test_add_keys & fold0) - Eset - val_keys - test_keys
                   if lo < pmass.get(k, float('nan')) <= hi)
        hrng.shuffle(c)
        c = c[:cap]
        hval_keys |= set(c[0::2])
        htest_keys |= set(c[1::2])
        log(f'heavy {lo}-{hi} Da: held out {len(c)}')
    held = val_keys | test_keys | panel | hval_keys | htest_keys
    log('fold-0 timsTOF candidates', len(cand_h), 'val', len(val_keys), 'test', len(test_keys),
        'hval', len(hval_keys), 'htest', len(htest_keys))

    train_keys = sorted(all_keys - Eset - held)
    if a.frac < 1.0:
        train_keys = sorted(rng.choice(train_keys, size=int(len(train_keys) * a.frac), replace=False).tolist())
    train_set = set(train_keys)
    split = pd.DataFrame({'metric_key': sorted(all_keys)})
    split['split'] = 'unused'
    split.loc[split.metric_key.isin(train_set), 'split'] = 'train'
    split.loc[split.metric_key.isin(val_keys), 'split'] = 'val'
    split.loc[split.metric_key.isin(test_keys), 'split'] = 'test'
    split.loc[split.metric_key.isin(hval_keys), 'split'] = 'hval'
    split.loc[split.metric_key.isin(htest_keys), 'split'] = 'htest'
    split.loc[split.metric_key.isin(panel), 'split'] = 'np_panel'
    split.loc[split.metric_key.isin(Eset), 'split'] = 'excluded'
    split.to_csv(os.path.join(a.out, 'split.csv'), index=False)
    log(split.split.value_counts().to_dict())

    # ---------------------------------------------------------------- candidate structures (pool + train)
    pool = pd.read_parquet(os.path.join(DL, 'pool', 'pool_meta.parquet'),
                           columns=['key', 'smiles', 'formula', 'mass', 'src', 'np_likeness'])
    pool = pool.rename(columns={'key': 'metric_key'})
    tr = meta.drop_duplicates('metric_key')[['metric_key', 'normalized_smiles', 'molecular_formula']]
    miss = tr[~tr.metric_key.isin(set(pool.metric_key))]
    log('train structures not in the pool', len(miss))
    from rdkit import Chem, RDLogger
    from rdkit.Chem import rdMolDescriptors as D
    RDLogger.DisableLog('rdApp.*')

    def formula(s):
        m = Chem.MolFromSmiles(s)
        return D.CalcMolFormula(m) if m is not None else None
    add = pd.DataFrame({'metric_key': miss.metric_key, 'smiles': miss.normalized_smiles,
                        'formula': [formula(s) for s in miss.normalized_smiles], 'mass': np.nan, 'src': 9,
                        'np_likeness': np.nan})
    add = add.dropna(subset=['formula'])
    structs = pd.concat([pool, add], ignore_index=True).drop_duplicates('metric_key').reset_index(drop=True)
    # the formula of a train structure: RDKit formula of its smiles (pool formulas are RDKit formulas)
    structs['sid'] = np.arange(len(structs), dtype=np.int32)
    key2sid = dict(zip(structs.metric_key, structs.sid))
    structs.to_parquet(os.path.join(a.out, 'structs.parquet'), index=False)
    log('candidate structures', len(structs), 'formulas', structs.formula.nunique())

    # ---------------------------------------------------------------- formula groups
    s_form = structs.formula.to_numpy()
    s_key = structs.metric_key.to_numpy()
    bad_train = np.array([k in Eset or k in held for k in s_key])
    bad_eval = np.array([k in Eset for k in s_key])
    used_forms = set(structs.loc[structs.metric_key.isin(train_set | held),
                                 'formula'])
    g = structs[structs.formula.isin(used_forms)].groupby('formula').sid.apply(np.array)
    forms = sorted(g.index)
    form_id = {f: i for i, f in enumerate(forms)}
    tr_lists, ev_lists = [], []
    for f in forms:
        sids = g[f]
        tr_lists.append(sids[~bad_train[sids]])
        ev_lists.append(sids[~bad_eval[sids]])
    tr_off = np.concatenate([[0], np.cumsum([len(x) for x in tr_lists])]).astype(np.int64)
    ev_off = np.concatenate([[0], np.cumsum([len(x) for x in ev_lists])]).astype(np.int64)
    np.savez(os.path.join(a.out, 'groups.npz'), forms=np.array(forms), tr_sid=np.concatenate(tr_lists).astype(np.int32),
             tr_off=tr_off, ev_sid=np.concatenate(ev_lists).astype(np.int32), ev_off=ev_off,
             struct_form=np.array([form_id.get(f, -1) for f in s_form], dtype=np.int32))
    log('formula groups', len(forms))

    # ---------------------------------------------------------------- spectra
    keep_keys = train_set | held
    want = meta.metric_key.isin(keep_keys).to_numpy()
    pf = pq.ParquetFile(os.path.join(DATA, 'raw', 'train.parquet'))
    cols = ['precursor_mz', 'ms2_mzs', 'ms2_normalized_intensities', 'collision_energy_ev', 'ionization_mode',
            'instrument_type', 'adduct', 'ingest_lib']
    n_keep = int(want.sum())
    MZ = np.zeros((n_keep, NPEAK), dtype=np.float32)
    IT = np.zeros((n_keep, NPEAK), dtype=np.float16)
    NP_ = np.zeros(n_keep, dtype=np.int16)
    PREC = np.zeros(n_keep, dtype=np.float32)
    CE = np.full(n_keep, np.nan, dtype=np.float32)
    CESP = np.full(n_keep, np.nan, dtype=np.float32)
    ADD = np.zeros(n_keep, dtype=np.int16)
    POS = np.zeros(n_keep, dtype=np.int8)
    TIMS = np.zeros(n_keep, dtype=np.int8)
    LIB = np.zeros(n_keep, dtype=np.int16)
    SID = np.zeros(n_keep, dtype=np.int32)
    ROW = np.zeros(n_keep, dtype=np.int32)
    libs = sorted(pq.read_table(os.path.join(DATA, 'raw', 'train.parquet'),
                                columns=['ingest_lib']).column(0).unique().to_pylist())
    lib_id = {l: i for i, l in enumerate(libs)}
    add_id = {x: i for i, x in enumerate(ADDUCTS)}
    mk = meta.metric_key.to_numpy()
    j, r0, empty = 0, 0, 0
    for rg in range(pf.num_row_groups):
        t = pf.read_row_group(rg, columns=cols).to_pydict()
        n = len(t['precursor_mz'])
        for i in range(n):
            r = r0 + i
            if not want[r]:
                continue
            p = peaks(t['ms2_mzs'][i], t['ms2_normalized_intensities'][i], t['precursor_mz'][i])
            if p is None:
                empty += 1
                continue
            k = len(p[0])
            MZ[j, :k], IT[j, :k], NP_[j] = p[0], p[1], k
            PREC[j] = t['precursor_mz'][i]
            ce = t['collision_energy_ev'][i]
            if ce is not None and len(ce):
                CE[j], CESP[j] = float(np.mean(ce)), float(np.max(ce) - np.min(ce))
            ADD[j] = add_id.get(t['adduct'][i], len(ADDUCTS))
            POS[j] = int(t['ionization_mode'][i] == 'positive')
            TIMS[j] = int(t['instrument_type'][i] == 'timsTOF')
            LIB[j] = lib_id[t['ingest_lib'][i]]
            SID[j] = key2sid.get(mk[r], -1)
            ROW[j] = r
            j += 1
        r0 += n
        log(f'row group {rg + 1}/{pf.num_row_groups}: kept {j} spectra')
    sl = slice(0, j)
    assert (SID[sl] >= 0).all(), 'spectrum without a structure id'
    np.savez(os.path.join(a.out, 'spectra.npz'), mz=MZ[sl], it=IT[sl], npk=NP_[sl], prec=PREC[sl], ce=CE[sl],
             cesp=CESP[sl], add=ADD[sl], pos=POS[sl], tims=TIMS[sl], lib=LIB[sl], sid=SID[sl], row=ROW[sl],
             adducts=np.array(ADDUCTS), libs=np.array(libs))
    log('spectra kept', j, 'empty after the peak filter', empty)

    # ---------------------------------------------------------------- leak check
    spl = dict(zip(split.metric_key, split.split))
    sp_keys = set(s_key[SID[sl]])
    tr_spec_keys = {k for k in sp_keys if spl.get(k) == 'train'}
    neg_keys = set(s_key[np.concatenate(tr_lists)])
    chk = {
        'excluded_keys': len(Eset),
        'train_structures': len(train_set),
        'val_structures': len(val_keys), 'test_structures': len(test_keys),
        'np_panel_structures_with_spectra': len(panel),
        'train_in_excluded': len(train_set & Eset),
        'train_in_val_or_test': len(train_set & held),
        'train_negatives_in_excluded': len(neg_keys & Eset),
        'train_negatives_in_val_or_test': len(neg_keys & held),
        'hval_structures': len(hval_keys), 'htest_structures': len(htest_keys),
        'val_in_excluded': len(val_keys & Eset), 'test_in_excluded': len(test_keys & Eset),
        'heavy_in_excluded': len((hval_keys | htest_keys) & Eset),
        'val_test_overlap': len(val_keys & test_keys) + len(panel & (val_keys | test_keys))
                            + len(hval_keys & htest_keys) + len((hval_keys | htest_keys) & (val_keys | test_keys)),
        'spectra_of_excluded_structures': int(sum(1 for k in sp_keys if k in Eset)),
        'train_spectrum_structures': len(tr_spec_keys),
    }
    chk['passed'] = all(chk[k] == 0 for k in chk if k.endswith(('_in_excluded', '_in_val_or_test', '_overlap'))
                        or k == 'spectra_of_excluded_structures')
    json.dump(chk, open(os.path.join(a.out, 'leak_check.json'), 'w'), indent=1)
    log('leak check', chk)
    if not chk['passed']:
        sys.exit('LEAK CHECK FAILED')
    pd.DataFrame({'metric_key': sorted(train_set | neg_keys)}).to_csv(
        os.path.join(a.out, 'labels.tsv'), sep='\t', index=False)   # training manifest (structures + negatives)


if __name__ == '__main__':
    main()
