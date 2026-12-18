"""Gate: the stored trees + rebuild() give the intensity model the same input as the runner's JointModel.predict_mol.

  python check_equal.py --dags DIR [--n 24] [--device cuda]

Compares the predicted peaks (m/z and intensity, every fragment and H shift) of both paths for the first N trees.
Exit code 1 if a difference is above 1e-4 (intensity) or 1e-3 Da (m/z).
"""
import argparse
import glob
import json
import os
import sys

import ice_common as C


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dags', required=True)
    ap.add_argument('--n', type=int, default=24)
    ap.add_argument('--device', default='cuda')
    a = ap.parse_args()
    E = C.Env(device=a.device)
    recs, meta = C.load_parts(sorted(glob.glob(os.path.join(a.dags, 'part_*.npz')))[:1])
    n = min(a.n, len(recs))
    res = {}
    for b in range(0, n, 8):
        r = E.check_equal(recs[b:b + 8], [str(s) for s in meta['smi'][b:b + 8]],
                          [str(s) for s in meta['adduct'][b:b + 8]], [float(c) for c in meta['ce'][b:b + 8]])
        for k, v in r.items():
            res[k] = (res.get(k, 0) + v) if k in ('n', 'same_set', 'exact_len_diff') else max(res.get(k, 0.0), v)
    # gate: rebuild() is exact, and a stored tree with the same fragment set gives the same peaks
    res['ok'] = bool(res['exact_len_diff'] == 0 and res['exact_dmz'] < 1e-3 and res['exact_dint'] < 1e-4
                     and res['sorted_dmz'] < 1e-3 and res['sorted_dint'] < 1e-4)
    res['same_set_share'] = round(res['same_set'] / max(res['n'], 1), 3)
    C.log('CHECK_EQUAL ' + json.dumps(res))
    sys.exit(0 if res['ok'] else 1)


if __name__ == '__main__':
    main()
