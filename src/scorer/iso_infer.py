"""Inference of our isomer scorer: score the top-25 candidates of each test molecule (Kaggle step and offline replay).

score_lists(test_df, cands_by_mid, model_dir) -> ({molecule_id: {smiles: score}}, info)
  test_df       rows with molecule_id, ms2_mzs, ms2_normalized_intensities, precursor_mz, adduct, ionization_mode,
                instrument_type, collision_energy_ev (the competition test.parquet layout)
  cands_by_mid  {molecule_id: [smiles, ...]} in the current ranked order (only the first top_n are scored)
  model_dir     folder with best.pt, iso_config.json, model.py, feats.py, dreams_minimal_model.py
The score is the cosine of the mean spectrum vector of the molecule and the candidate vector (higher = better).
Candidates heavier than max_mass Da (neutral monoisotopic mass) get no score: our check data (held-out timsTOF
structures and clean0) has no molecule above 500 Da, so the step is untested there and stays out (6 Dec).
Peaks: the pipeline filter (precursor + 2.2 Da, height > 0), then the card cut (precursor + 0.05 Da), then the top
100 by height in m/z order, normalised to the base peak: the same as build_data.peaks (checked by check_same_peaks()).
Runs in float32 (no autocast): the T4 has no fast bfloat16, and the DreaMS Fourier features need float32.
"""
import json
import math
import os
import sys
import time

import numpy as np

PEAK_LIMIT_DA = 2.2
ABOVE_PREC_TOL_DA = 0.05
NPEAK = 100
ADDUCTS = ['[M+H]+', '[M+NH4]+', '[M+Na]+', '[M+K]+', '[M-H2O+H]+', '[M-2H2O+H]+', '[M-H]-', '[M-H2O-H]-',
           '[M+CH2O2-H]-', '[M+Cl]-', '[2M+Na]+', '[2M+H]+', '[2M-H]-', '[M]+', '[M+C2H4O2-H]-', '[2M+CH2O2-H]-',
           '[M+2H]2+']
N_TEST_ADDUCTS = 10


def peaks(mz, it, prec):
    mz = np.asarray(mz, dtype=np.float64)
    it = np.asarray(it, dtype=np.float64)
    keep = (mz <= prec + PEAK_LIMIT_DA) & (it > 0) & np.isfinite(mz) & np.isfinite(it)
    keep &= mz <= prec + ABOVE_PREC_TOL_DA
    mz, it = mz[keep], it[keep]
    if len(mz) == 0:
        return None
    if len(mz) > NPEAK:
        idx = np.sort(np.argsort(it, kind='stable')[-NPEAK:])
        mz, it = mz[idx], it[idx]
    o = np.argsort(mz, kind='stable')
    mz, it = mz[o], it[o]
    return mz, it / it.max()


def augment(x, p, gen):
    """x (B,101,2) DreaMS input: drop fragment peaks with prob p (keep >= 1), intensity x e^(0.3 eps), m/z x
    (1 + 5e-6 eps), re-normalise to the base peak. The precursor token (row 0) stays."""
    import torch
    mz, it = x[:, 1:, 0].clone(), x[:, 1:, 1].clone()
    valid = mz > 0
    r = torch.rand(mz.shape, generator=gen).to(mz.device)
    drop = (r < p) & valid
    none_left = (valid & ~drop).sum(1) == 0
    if none_left.any():
        top = it.argmax(1)
        drop[none_left, top[none_left]] = False
    it = it * torch.exp(0.3 * torch.randn(it.shape, generator=gen).to(it.device))
    mz = mz * (1 + 5e-6 * torch.randn(mz.shape, generator=gen).to(mz.device))
    gone = drop | ~valid
    it = it.masked_fill(gone, 0.0)
    mz = mz.masked_fill(gone, 0.0)
    it = it / it.amax(1, keepdim=True).clamp(min=1e-12)
    y = x.clone()
    y[:, 1:, 0], y[:, 1:, 1] = mz, it
    return y


def _ce(v):
    try:
        a = np.asarray(v, dtype=np.float64).reshape(-1)
        a = a[np.isfinite(a)]
        return (float(a.mean()), float(a.max() - a.min())) if len(a) else (None, None)
    except Exception:
        return None, None


def load(model_dir, device):
    import torch
    if model_dir not in sys.path:
        sys.path.insert(0, model_dir)
    import feats
    import model as M
    cfg = json.load(open(os.path.join(model_dir, 'iso_config.json')))
    net = M.Scorer(None, len(ADDUCTS), feats.N_FEAT, int(cfg['train_layers']))
    sd = torch.load(os.path.join(model_dir, 'best.pt'), map_location='cpu', weights_only=True)
    net.load_state_dict({k: v.float() if v.is_floating_point() else v for k, v in sd.items()})
    return net.to(device).eval(), M, feats, cfg


def score_lists(test_df, cands_by_mid, model_dir, device=None, max_mass=500.0, top_n=25, bs=256, tta=0, tta_p=0.2):
    import torch
    import torch.nn.functional as F
    from rdkit import Chem, RDLogger
    from rdkit.Chem.Descriptors import ExactMolWt
    RDLogger.DisableLog('rdApp.*')
    t0 = time.time()
    dev = torch.device(device or ('cuda' if torch.cuda.is_available() else 'cpu'))
    net, M, feats, cfg = load(model_dir, dev)
    add_id = {a: i for i, a in enumerate(ADDUCTS)}

    # spectra -> one mean unit vector per molecule
    want = set(str(m) for m in cands_by_mid)
    rows = [r for r in test_df.itertuples(index=False) if str(r.molecule_id) in want]
    X, A, MT, mids = [], [], [], []
    for r in rows:
        p = peaks(r.ms2_mzs, r.ms2_normalized_intensities, float(r.precursor_mz))
        if p is None:
            continue
        x = np.zeros((101, 2), np.float32)
        x[0] = (float(r.precursor_mz), M.dm.PRECURSOR_INTENSITY)
        # the training file stores m/z as float32 and heights as float16: round the same way
        x[1:1 + len(p[0]), 0] = p[0].astype(np.float32)
        x[1:1 + len(p[0]), 1] = p[1].astype(np.float16).astype(np.float32)
        ce, cesp = _ce(getattr(r, 'collision_energy_ev', None))
        ce = cfg['ce_fill'] if ce is None else ce
        a = add_id.get(str(r.adduct), len(ADDUCTS))
        MT.append([(str(r.ionization_mode) == 'positive') * 2.0 - 1.0, ce / 100.0, (cesp or 0.0) / 100.0,
                   float(str(r.instrument_type) == 'timsTOF'), math.log(max(float(r.precursor_mz), 1.0)) / 7.0,
                   float(a < N_TEST_ADDUCTS)])
        X.append(x)
        A.append(a)
        mids.append(str(r.molecule_id))
    vec = {}
    gen = torch.Generator(device='cpu').manual_seed(1234)
    with torch.no_grad():
        V = []
        for s in range(0, len(X), bs):
            x = torch.as_tensor(np.stack(X[s:s + bs]), device=dev)
            a = torch.as_tensor(np.array(A[s:s + bs], np.int64), device=dev)
            m = torch.as_tensor(np.array(MT[s:s + bs], np.float32), device=dev)
            v = F.normalize(net.spec(x, a, m).float(), dim=-1)
            for _ in range(int(tta)):   # test-time augmentation: the training recipe (arXiv 2610.37979 App. D)
                v = v + F.normalize(net.spec(augment(x, tta_p, gen), a, m).float(), dim=-1)
            V.append(F.normalize(v, dim=-1).cpu())
        V = torch.cat(V) if V else torch.zeros(0, 512)
    for mid in set(mids):
        idx = [i for i, m in enumerate(mids) if m == mid]
        vec[mid] = V[idx].mean(0)

    # candidates -> unit vectors (only <= max_mass)
    uniq, mass = {}, {}
    for mid, lst in cands_by_mid.items():
        if str(mid) not in vec:
            continue
        for s in lst[:top_n]:
            if s in uniq:
                continue
            mol = Chem.MolFromSmiles(s)
            w = ExactMolWt(mol) if mol is not None else float('inf')
            mass[s] = w
            uniq[s] = feats.mol_feats(s) if w <= max_mass else None
    good = [s for s, f in uniq.items() if f is not None]
    mvec = {}
    if good:
        off = np.concatenate([[0], np.cumsum([len(uniq[s][0]) for s in good])]).astype(np.int64)
        fpt = M.FpTable(off, np.concatenate([uniq[s][0] for s in good]), np.concatenate([uniq[s][1] for s in good]), dev)
        with torch.no_grad():
            for s in range(0, len(good), 4096):
                ii, ww, oo = fpt.gather(np.arange(s, min(s + 4096, len(good))))
                mv = F.normalize(net.mol(ii, ww, oo).float(), dim=-1).cpu()
                for k, smi in enumerate(good[s:s + 4096]):
                    mvec[smi] = mv[k]
    out = {}
    for mid, lst in cands_by_mid.items():
        v = vec.get(str(mid))
        if v is None:
            continue
        d = {s: float(mvec[s] @ v) for s in lst[:top_n] if s in mvec}
        if len(d) >= 2:
            out[str(mid)] = d
    n_spec = {mid: mids.count(mid) for mid in set(mids)}
    info = dict(molecules_in=len(cands_by_mid), molecules_scored=len(out), spectra=len(X), tta=int(tta),
                one_spectrum_molecules=int(sum(1 for v in n_spec.values() if v == 1)), n_spec=n_spec,
                candidates=len(uniq), candidates_scored=len(good),
                candidates_over_mass=int(sum(1 for s in uniq if mass[s] > max_mass)),
                device=str(dev), seconds=round(time.time() - t0, 1))
    return out, info


def check_same_peaks(n=2000, seed=0):
    """Compare peaks() with build_data.peaks on random training rows (run from src/scorer)."""
    import pyarrow.parquet as pq
    import build_data as B
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    t = pq.read_table(os.path.join(root, 'data', 'raw', 'train.parquet'),
                      columns=['ms2_mzs', 'ms2_normalized_intensities', 'precursor_mz'])
    rng = np.random.default_rng(seed)
    bad = 0
    for i in rng.choice(t.num_rows, n, replace=False):
        r = {c: t.column(c)[int(i)].as_py() for c in t.column_names}
        a = peaks(r['ms2_mzs'], r['ms2_normalized_intensities'], r['precursor_mz'])
        b = B.peaks(r['ms2_mzs'], r['ms2_normalized_intensities'], r['precursor_mz'])
        if (a is None) != (b is None) or (a is not None and not (np.array_equal(a[0], b[0]) and np.allclose(a[1], b[1]))):
            bad += 1
    return bad
