"""ICEBERG fine-tune, tree step (item C): gen.pt fragment trees for the Enveda-180 timsTOF training spectra.

  python build_dags.py --data DIR --out DIR [--max-train-spectra 60000] [--smoke 20] [--device cuda] [--budget S]

--data: the M0 v2 data output (glacier_tims_v2: labels.tsv, spec_files.hdf5, splits/split.tsv; public Zenodo
Enveda-180 release only, split by structure, practice structures removed). Kept: [M+H]+ / [M+Na]+ spectra with a CE.
Train structures are sampled (seed) until --max-train-spectra; val and test keep all their structures.
Output: spectra.npz (1 row per spectrum: name, split, metric key, tree key, precursor, cleaned peaks),
part_NNN.npz (stored trees, 1 row per tree key = canonical SMILES + adduct + CE bucket), audit.json.
A time budget stops cleanly; every finished part stays usable.
"""
import argparse
import json
import os
import re
import time

import numpy as np
import pandas as pd

import ice_common as C


def read_peaks(h5, spec):
    txt = h5[f'{spec}.ms'][0]
    txt = txt.decode() if isinstance(txt, bytes) else txt
    body = txt.split('>collision', 1)[1].split('\n', 1)[1]
    a = np.array([l.split() for l in body.strip().splitlines() if l.strip()], float)
    return a[:, 0], a[:, 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--max-train-spectra', type=int, default=60000)
    ap.add_argument('--max-val-spectra', type=int, default=0, help='0 = all')
    ap.add_argument('--smoke', type=int, default=0, help='N structures only (12/4/4 split mix) for a test')
    ap.add_argument('--device', default='cuda')
    ap.add_argument('--bs', type=int, default=96)
    ap.add_argument('--part-jobs', type=int, default=5000)
    ap.add_argument('--budget', type=float, default=0)
    ap.add_argument('--seed', type=int, default=42)
    a = ap.parse_args()
    t0 = time.time()
    deadline = t0 + a.budget if a.budget > 0 else float('inf')
    os.makedirs(a.out, exist_ok=True)
    E = C.Env(device=a.device)
    C.log(f'env: rdkit {E.rdkit}, torch {E.torch.__version__}, device {E.dev}, trainable inten tensors {len(E.trainable)}')
    import h5py

    lab = pd.read_csv(os.path.join(a.data, 'labels.tsv'), sep='\t')
    spl = pd.read_csv(os.path.join(a.data, 'splits', 'split.tsv'), sep='\t').rename(columns={'name': 'spec'})
    lab = lab.merge(spl, on='spec', how='inner')
    n0 = len(lab)
    lab = lab[lab['ionization'].isin(C.COV)].copy()
    ce = lab['collision_energies'].astype(str).map(lambda s: [float(x) for x in re.findall(r'[0-9]+\.?[0-9]*', s)])
    lab['ce'] = ce.map(lambda v: float(np.mean(v)) if v else np.nan)
    lab['ceb'] = lab['ce'].map(E.R.ce_bucket)
    lab = lab[np.isfinite(lab['ceb'])]
    C.log(f'spectra: {n0:,} in the M0 v2 data; {len(lab):,} [M+H]+/[M+Na]+ with a CE')

    rng = np.random.default_rng(a.seed)
    keep = []
    for split, cap in (('train', a.max_train_spectra), ('val', a.max_val_spectra), ('test', 0)):
        d = lab[lab['split'] == split]
        keys = d['metric_key'].unique()
        rng.shuffle(keys)
        if a.smoke:
            keys = keys[:{'train': a.smoke * 6 // 10, 'val': a.smoke * 2 // 10, 'test': a.smoke * 2 // 10}[split]]
        elif cap:
            cnt = d.groupby('metric_key').size().reindex(keys).cumsum().to_numpy()
            keys = keys[:int(np.searchsorted(cnt, cap)) + 1]
        keep.append(d[d['metric_key'].isin(set(keys))])
    lab = pd.concat(keep, ignore_index=True)

    can = {s: E.canon(s) for s in lab['smiles'].unique()}
    lab['csmi'] = lab['smiles'].map(can)
    bad = int(lab['csmi'].isna().sum())
    lab = lab[lab['csmi'].notna()].reset_index(drop=True)
    C.log(f'kept {len(lab):,} spectra of {lab["metric_key"].nunique():,} structures; {bad} spectra with a bad SMILES dropped')
    C.log('by split: ' + json.dumps(lab['split'].value_counts().to_dict()))

    # spectra table with the cleaned peaks (the runner's cleaning: <= precursor + 2 Da, floor 0.001, top 512)
    mzs, its, offs = [], [], [0]
    with h5py.File(os.path.join(a.data, 'spec_files.hdf5'), 'r') as h5:
        for spec, prec in zip(lab['spec'], lab['precursor']):
            mz, it = read_peaks(h5, spec)
            m1, i1 = E.R.clean_peaks(mz, it, float(prec), 0.001, 512, 2.0)
            mzs.append(m1); its.append(i1); offs.append(offs[-1] + len(m1))
    np.savez_compressed(os.path.join(a.out, 'spectra.npz'), spec=lab['spec'].to_numpy(str), split=lab['split'].to_numpy(str),
                        metric_key=lab['metric_key'].to_numpy(str), csmi=lab['csmi'].to_numpy(str),
                        adduct=lab['ionization'].to_numpy(str), ceb=lab['ceb'].to_numpy(float),
                        prec=lab['precursor'].to_numpy(float), mz=np.concatenate(mzs).astype(np.float32),
                        it=np.concatenate(its).astype(np.float32), off=np.array(offs, np.int64))
    C.log(f'spectra.npz written ({time.time() - t0:.0f} s)')

    jobs = sorted(set(zip(lab['csmi'], lab['ionization'], lab['ceb'])), key=lambda j: (len(j[0]), j[0], j[1], j[2]))
    C.log(f'tree jobs: {len(jobs):,} (canonical SMILES x adduct x CE bucket)')
    done, fail, part, recs, meta = 0, 0, 0, [], {'smi': [], 'adduct': [], 'ce': []}

    def run(batch):
        nonlocal fail
        try:
            return list(zip(batch, E.gen_batch(*zip(*batch))))
        except Exception as e:
            if E.dev != 'cpu':
                E.torch.cuda.empty_cache()
            if len(batch) == 1:
                fail += 1
                if fail <= 5:
                    C.log('tree failed', batch[0][0][:80], repr(e)[:200])
                return []
            h = len(batch) // 2
            return run(batch[:h]) + run(batch[h:])

    def flush():
        nonlocal part, recs, meta
        if recs:
            C.save_part(os.path.join(a.out, f'part_{part:03d}.npz'), recs, meta)
            part += 1
        recs, meta = [], {'smi': [], 'adduct': [], 'ce': []}

    i, t1, stopped = 0, time.time(), False
    while i < len(jobs):
        if time.time() > deadline:
            stopped = True
            break
        L = len(jobs[min(i + a.bs, len(jobs)) - 1][0])
        bs = a.bs if L <= 60 else (a.bs // 2 if L <= 90 else (a.bs // 4 if L <= 140 else a.bs // 8))
        batch = jobs[i:i + max(1, bs)]
        i += len(batch)
        for job, r in run(batch):
            r['bits'] = np.packbits(r.pop('frags').reshape(-1))
            recs.append(r)
            meta['smi'].append(job[0]); meta['adduct'].append(job[1]); meta['ce'].append(job[2])
            done += 1
        if len(recs) >= a.part_jobs:
            flush()
            C.log(f'trees {done:,}/{len(jobs):,}, {done / (time.time() - t1):.1f} per s, failed {fail}')
    flush()
    audit = dict(spectra=int(len(lab)), structures=int(lab['metric_key'].nunique()),
                 split_spectra=lab['split'].value_counts().to_dict(),
                 split_structures=lab.drop_duplicates('metric_key')['split'].value_counts().to_dict(),
                 adducts=lab['ionization'].value_counts().to_dict(), bad_smiles_spectra=bad, jobs=len(jobs),
                 trees_done=done, trees_failed=fail, stopped_by_budget=stopped, parts=part,
                 trees_per_s=round(done / max(time.time() - t1, 1e-9), 2), seconds=round(time.time() - t0),
                 rdkit=E.rdkit, torch=E.torch.__version__, device=E.dev,
                 gen_hparams={k: v for k, v in E.ckpt['gen.pt']['hyper_parameters'].items() if not isinstance(v, (list, dict))},
                 inten_hparams={k: v for k, v in E.ckpt['inten.pt']['hyper_parameters'].items() if not isinstance(v, (list, dict))})
    json.dump(audit, open(os.path.join(a.out, 'audit.json'), 'w'), indent=1, default=str)
    C.log('audit ' + json.dumps(audit, default=str))


if __name__ == '__main__':
    main()
