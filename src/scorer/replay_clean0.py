"""Stop check 1, part 2: does our isomer score add to the ICE+M0 v2 lists? Offline replay on the clean0 practice suite
(233 Enveda-180 molecules that are not in train.parquet; none of them is in our training, our negatives or our early
stop: they are in the exclusion set E of build_data.py).

The ICE and GL scores of the clean0 run were not saved, so an exact 4th z-term replay is not possible offline. This
replay adds our score as ONE more re-rank stage after the ICE+GL stage, on the final p521_q12b_m0v2 clean0 lists, with
the same rule as gl_fuse.rerank_multi (copied, not imported): inside the top 25, each formula group with >= 2 members
is re-sorted by z(1/(i+1)) + lam * z(our score) and put back into the same positions; z uses ddof=1.
Main weight lam = 0.5 (fixed before the result, = the ICE and GL weights). Other weights are for information only.

  1. /opt/anaconda3/envs/casmi/bin/python src/scorer/replay_clean0.py prep   (RDKit 2026.03.3: formulas, features)
  2. /opt/anaconda3/envs/llms/bin/python  src/scorer/replay_clean0.py score --run data/work/scorer/runs/full1
  3. /opt/anaconda3/envs/casmi/bin/python src/scorer/replay_clean0.py judge
"""
import argparse, json, os, sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(ROOT, 'data', 'work', 'scorer', 'replay')
SUITE = os.path.join(ROOT, 'data', 'work', 'practice', 'clean0')
BASE_SUB = os.path.join(ROOT, 'data', 'work', 'runs', 'p521_q12b_m0v2', 'clean0', 'submission.csv')
LAM_MAIN = 0.5
LAMS = [0.25, 0.5, 1.0, 1.5]
sys.path.insert(0, HERE)


def prep():
    from rdkit import Chem, RDLogger
    from rdkit.Chem import rdMolDescriptors as D
    RDLogger.DisableLog('rdApp.*')
    import build_data as B
    import feats
    os.makedirs(OUT, exist_ok=True)
    sub = pd.read_csv(BASE_SUB, dtype=str, keep_default_na=False)
    test = pd.read_parquet(os.path.join(SUITE, 'test.parquet'))
    cands = {r.molecule_id: [s for s in r.smiles.split(';') if s] for r in sub.itertuples()}
    uniq = sorted({s for v in cands.values() for s in v[:25]})
    form, off, idx, val, ok = {}, [0], [], [], []
    for s in uniq:
        m = Chem.MolFromSmiles(s)
        form[s] = D.CalcMolFormula(m) if m is not None else ''
        f = feats.mol_feats(s)
        ok.append(f is not None)
        if f is not None:
            idx.append(f[0]); val.append(f[1])
        off.append(off[-1] + (len(f[0]) if f is not None else 0))
    add_id = {x: i for i, x in enumerate(B.ADDUCTS)}
    n = len(test)
    MZ = np.zeros((n, B.NPEAK), np.float32); IT = np.zeros((n, B.NPEAK), np.float16)
    NPK = np.zeros(n, np.int16); PREC = np.zeros(n, np.float32)
    CE = np.full(n, np.nan, np.float32); CESP = np.full(n, np.nan, np.float32)
    ADD = np.zeros(n, np.int16); POS = np.zeros(n, np.int8); TIMS = np.zeros(n, np.int8); keep = np.zeros(n, bool)
    for j, r in enumerate(test.itertuples()):
        p = B.peaks(r.ms2_mzs, r.ms2_normalized_intensities, r.precursor_mz)
        if p is None:
            continue
        k = len(p[0]); MZ[j, :k], IT[j, :k], NPK[j], PREC[j], keep[j] = p[0], p[1], k, r.precursor_mz, True
        ce = r.collision_energy_ev
        if ce is not None and len(ce):
            CE[j], CESP[j] = float(np.mean(ce)), float(np.max(ce) - np.min(ce))
        ADD[j] = add_id.get(r.adduct, len(B.ADDUCTS))
        POS[j] = int(r.ionization_mode == 'positive')
        TIMS[j] = int(r.instrument_type == 'timsTOF')
    np.savez(os.path.join(OUT, 'clean0_inputs.npz'), mz=MZ, it=IT, npk=NPK, prec=PREC, ce=CE, cesp=CESP, add=ADD,
             pos=POS, tims=TIMS, keep=keep, mol=test.molecule_id.to_numpy().astype(str),
             adducts=np.array(B.ADDUCTS), off=np.array(off, np.int64),
             idx=np.concatenate(idx).astype(np.int16), val=np.concatenate(val).astype(np.uint8), ok=np.array(ok),
             n_feat=feats.N_FEAT)
    json.dump(dict(uniq=uniq, form=form, cands=cands), open(os.path.join(OUT, 'clean0_cands.json'), 'w'))
    print('molecules', len(cands), 'unique top-25 candidates', len(uniq), 'no features', int((~np.array(ok)).sum()),
          'spectra', n, 'empty after the peak cut', int((~keep).sum()))


def score(run):
    import torch
    import torch.nn.functional as F
    sys.path.insert(0, os.path.join(ROOT, 'data', 'external', 'scorer_inputs', 'dreams'))
    import model as M
    from train import Batcher
    X = dict(np.load(os.path.join(OUT, 'clean0_inputs.npz')))
    C = json.load(open(os.path.join(OUT, 'clean0_cands.json')))
    dev = torch.device('cpu')
    net = M.Scorer(os.path.join(ROOT, 'data', 'external', 'scorer_inputs', 'dreams', 'embedding_model_state_dict.pt'),
                   int(X['adducts'].shape[0]), int(X['n_feat']), 2).to(dev)
    sd = torch.load(os.path.join(run, 'best.pt'), map_location=dev, weights_only=True)
    net.load_state_dict({k: v.float() if v.is_floating_point() else v for k, v in sd.items()})
    net.eval()
    sel = np.where(X['keep'])[0]
    S = {k: X[k][sel] for k in ('mz', 'it', 'npk', 'prec', 'ce', 'cesp', 'add', 'pos', 'tims')}
    b = Batcher(S, dev)
    b.ce_pool = np.load(os.path.join(ROOT, 'data', 'work', 'scorer', 'spectra.npz'))['ce']
    b.ce_pool = b.ce_pool[np.isfinite(b.ce_pool)]                   # missing energy: a real training value, as in eval
    with torch.no_grad():
        x, a, m = b.spectra(np.arange(len(sel)), np.random.default_rng(0))
        sv = F.normalize(net.spec(x, a, m).float(), dim=-1)
        fpt = M.FpTable(X['off'], X['idx'], X['val'], dev)
        okc = np.where(X['ok'])[0]
        mv = torch.zeros(len(X['ok']), sv.shape[1])
        for s in range(0, len(okc), 2048):
            ii, ww, oo = fpt.gather(okc[s:s + 2048])
            mv[okc[s:s + 2048]] = F.normalize(net.mol(ii, ww, oo).float(), dim=-1)
    pos = {s: i for i, s in enumerate(C['uniq'])}
    mol_of = X['mol'][sel]
    out = {}
    for mid, lst in C['cands'].items():
        rows = np.where(mol_of == mid)[0]
        if not len(rows):
            continue
        v = sv[rows].mean(0)                                          # mean over the molecule's spectra
        out[mid] = {s: (float(mv[pos[s]] @ v) if X['ok'][pos[s]] else None) for s in lst[:25]}
    json.dump(out, open(os.path.join(OUT, 'clean0_scores.json'), 'w'))
    print('molecules scored', len(out), 'of', len(C['cands']))


def z(vals):
    ok = [v is not None and np.isfinite(v) for v in vals]
    xs = np.array([v for v, o in zip(vals, ok) if o], float)
    if len(xs) < 2 or not xs.std(ddof=1) > 0:
        return np.zeros(len(vals))
    mu, sd = xs.mean(), xs.std(ddof=1)
    return np.array([(v - mu) / sd if o else 0.0 for v, o in zip(vals, ok)])


def rerank(lst, form, sc, lam, top_n=25, min_covered=2):
    """= gl_fuse.rerank_multi with 1 re-scorer (base scores 1/(i+1))."""
    top = lst[:top_n]
    groups = {}
    for i, s in enumerate(top):
        groups.setdefault(form.get(s, ''), []).append(i)
    new = list(top)
    for f, idx in groups.items():
        if len(idx) < 2:
            continue
        v = [sc.get(top[i]) for i in idx]
        if sum(x is not None for x in v) < max(2, min_covered):
            continue
        fused = z([1.0 / (i + 1) for i in idx]) + lam * z(v)
        order = sorted(range(len(idx)), key=lambda k: -fused[k])     # stable on ties
        for slot, k in zip(idx, order):
            new[slot] = top[idx[k]]
    return new + lst[top_n:]


def judge():
    sys.path.insert(0, os.path.join(ROOT, 'src'))
    from valid.run import compare, decide
    from valid.scoring import molecule_features, molecule_rr
    C = json.load(open(os.path.join(OUT, 'clean0_cands.json')))
    SC = json.load(open(os.path.join(OUT, 'clean0_scores.json')))
    truth = pd.read_csv(os.path.join(SUITE, 'truth.csv'))
    base = pd.read_csv(BASE_SUB, dtype=str, keep_default_na=False)
    rr0 = molecule_rr(base, truth)
    feat = molecule_features('clean0')
    rows, subs = [], {}
    for lam in LAMS:
        sub = base.copy()
        sub['smiles'] = [';'.join(rerank([s for s in r.smiles.split(';') if s], C['form'], SC.get(r.molecule_id, {}), lam))
                         for r in base.itertuples()]
        rr = molecule_rr(sub, truth)
        cmp, bd = compare({'clean0': rr}, {'clean0': rr0}, ['clean0'])
        acc, reasons, warns, bt = decide(cmp, bd, rr, rr0, feat)
        moved = int(sum(a != b for a, b in zip(sub.smiles, base.smiles)))
        rows.append(dict(lam=lam, main=lam == LAM_MAIN, base_mean_rr=round(rr0.mean(), 4), new_mean_rr=round(rr.mean(), 4),
                         private_gain=round(float(bd.mean()), 4), board_wins=int((bd > 0).sum()),
                         p_positive=round(bt.get('p_positive', float('nan')), 3), ci90=[round(x, 4) for x in bt.get('ci90', [])],
                         up=int((rr > rr0).sum()), down=int((rr < rr0).sum()), lists_changed=moved,
                         accept=bool(acc), reasons=reasons, warnings=warns))
        subs[lam] = sub
    res = pd.DataFrame(rows)
    print(res.drop(columns=['reasons', 'warnings']).to_string(index=False))
    for r in rows:
        if r['main']:
            print('MAIN lam', r['lam'], 'ACCEPT' if r['accept'] else 'REJECT', r['reasons'], r['warnings'])
    res.to_json(os.path.join(OUT, 'clean0_judge.json'), orient='records', indent=1)
    subs[LAM_MAIN].to_csv(os.path.join(OUT, 'clean0_submission_lam05.csv'), index=False)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('stage', choices=['prep', 'score', 'judge'])
    ap.add_argument('--run', default=os.path.join(ROOT, 'data', 'work', 'scorer', 'runs', 'full1'))
    a = ap.parse_args()
    {'prep': prep, 'score': lambda: score(a.run), 'judge': judge}[a.stage]()
