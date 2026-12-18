"""Gate: the ICEBERG package with the new inten.pt still runs through the unchanged runner (the submission path).

  python swap_test.py --dags DIR --inten FILE [--device cuda] [--n 6]

Copies the package to /tmp/ice_pkg_swap, puts the new ckpt/inten.pt in it, and runs ice_runner.py on N test
molecules (their own spectrum and SMILES). Prints the runner status and the scores of the old and the new package.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

import numpy as np

import ice_common as C


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dags', required=True)
    ap.add_argument('--inten', required=True)
    ap.add_argument('--device', default='cuda')
    ap.add_argument('--n', type=int, default=6)
    a = ap.parse_args()
    pkg = os.path.dirname(C.find('/kaggle/input/**/casmi26-iceberg/ice_runner.py'))
    new = '/tmp/ice_pkg_swap'
    shutil.rmtree(new, ignore_errors=True)
    shutil.copytree(pkg, new)
    shutil.copyfile(a.inten, os.path.join(new, 'ckpt', 'inten.pt'))
    S = np.load(os.path.join(a.dags, 'spectra.npz'), allow_pickle=False)
    off = S['off']
    idx = [j for j in range(len(S['spec'])) if S['split'][j] == 'test'][:a.n]
    mols = [{'mid': str(S['spec'][j]), 'cands': [str(S['csmi'][j])],
             'spectra': [{'mz': S['mz'][off[j]:off[j + 1]].tolist(), 'it': S['it'][off[j]:off[j + 1]].tolist(),
                          'prec': float(S['prec'][j]), 'adduct': str(S['adduct'][j]), 'mode': 1,
                          'instrument': 'timsTOF', 'ce': float(S['ceb'][j])}]} for j in idx]
    json.dump(mols, open('/tmp/swap_in.json', 'w'))
    res = {}
    for tag, p in (('old', pkg), ('new', new)):
        r = subprocess.run([sys.executable, os.path.join(p, 'ice_runner.py'), p, '/tmp/swap_in.json', f'/tmp/swap_{tag}.json',
                            '--device', a.device, '--site', '/tmp/ice_site', '--quiet'], capture_output=True, text=True)
        meta = json.load(open(f'/tmp/swap_{tag}.json.meta.json'))
        out = json.load(open(f'/tmp/swap_{tag}.json'))
        res[tag] = {'rc': r.returncode, 'status': meta.get('status'), 'n_scored': meta.get('n_scored'),
                    'errors': meta.get('errors', [])[:3],
                    'scores': [round(v, 4) if v is not None else None for d in out.values() for v in d.values()]}
    res['ok'] = bool(res['new']['status'] == 'ok' and res['new']['n_scored'] == len(idx))
    C.log('SWAP_TEST ' + json.dumps(res))
    sys.exit(0 if res['ok'] else 1)


if __name__ == '__main__':
    main()
