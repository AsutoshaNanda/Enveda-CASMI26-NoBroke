"""Q12: build a p512icegl variant with more candidates for the 2 failure groups of clean0 (2 Dec).

Lever A (--remap): the PubChem channel reads a copy of the test file where each rare-adduct spectrum is shown as
  its [M+H]+ / [M-H]- equivalent (same neutral mass). Only the PubChem channel sees the copy; every other engine
  reads the original file. Modes: none, v1 (Na/K peaks shifted), v2 (original + shifted peaks), v3 (no peak shift).
  Evidence: clean0 PubChem channel top 25 holds the answer for 161 of 173 [M+H]+ molecules, 0 of 59 rare-only.
Lever B (--libgate gentle): a molecule with a close library match (lib_max >= 0.9) now also gets the PubChem
  proposals at the gentle slots 4, 8, 12, 16, 20 (before: no PubChem proposal at all). Evidence: on clean0, 13 of
  the 17 such molecules lost an answer that was at PubChem rank 1 to 5 (7 at rank 1).

Only cells 34 (PubChem channel) and 43 (gated merge) of the pinned base pipeline change. The builder re-encodes
the pinned source and its SHA-256 in cell 11. Every other cell is byte for byte the same as p512icegl.

  /opt/anaconda3/envs/casmi/bin/python src/q12/build_q12.py --remap v1 --libgate gentle --name p512icegl-q12
Then: python src/kaggle_harness/build_harness.py --source notebooks/<name> --suite clean0 --owner itsasup
"""
import argparse
import base64
import hashlib
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "notebooks", "p512icegl")

REMAP_FN = r'''
# ---- Q12 lever A (itsasup, 2 Dec): rare-adduct spectra shown to the PubChem channel as [M+H]+ / [M-H]- ----
Q12_REMAP = __MODE__
def _q12_pc_test(path):
    if Q12_REMAP == 'none':
        return path
    import numpy as _np, pandas as _pd
    H, N, C, O = 1.00782503207, 14.0030740048, 12.0, 15.9949146196
    NA, K_, CL = 22.9897692809, 38.96370668, 34.96885268
    shift = {'[M+Na]+': NA - H, '[M+K]+': K_ - H}
    drop = {'[M+NH4]+': ('[M+H]+', N + 3 * H), '[M+CH2O2-H]-': ('[M-H]-', C + 2 * H + 2 * O), '[M+Cl]-': ('[M-H]-', H + CL)}
    df = _pd.read_parquet(path)
    mzs, its, ads, precs, n = [], [], [], [], 0
    for r in df.itertuples():
        mz = _np.asarray(r.ms2_mzs, _np.float64); it = _np.asarray(r.ms2_normalized_intensities, _np.float64)
        a, p = r.adduct, float(r.precursor_mz)
        if a in drop:
            a, d = drop[a]; p -= d; n += 1
        elif a in shift:
            d = shift[a]; a = '[M+H]+'; p -= d; n += 1
            k = mz - d > 1.0
            if Q12_REMAP == 'v1':
                mz, it = mz[k] - d, it[k]
            elif Q12_REMAP == 'v2':
                mz2 = _np.concatenate([mz, mz[k] - d]); it2 = _np.concatenate([it, it[k]])
                o = _np.argsort(mz2, kind='stable'); mz, it = mz2[o], it2[o]
        mzs.append(mz); its.append(it); ads.append(a); precs.append(p)
    df['ms2_mzs'] = mzs; df['ms2_normalized_intensities'] = its; df['adduct'] = ads; df['precursor_mz'] = precs
    out = '/kaggle/working/q12_pc_test.parquet'
    df.to_parquet(out)
    print('Q12 lever A:', Q12_REMAP, n, 'rare-adduct spectra shown as [M+H]+ / [M-H]- to the PubChem channel', flush=True)
    return out
'''

OLD_34 = "os.path.join(COMP, 'test.parquet'), '/kaggle/working/pc_lists.json'"
NEW_34 = "_q12_pc_test(os.path.join(COMP, 'test.parquet')), '/kaggle/working/pc_lists.json'"
OLD_43 = """    elif lib_max >= LIB_TAU:
        stats['untouched'] += 1; final = smis
"""
NEW_43 = """    elif lib_max >= LIB_TAU and not Q12_LIBGATE:
        stats['untouched'] += 1; final = smis
    elif lib_max >= LIB_TAU:            # Q12 lever B (itsasup, 2 Dec): PubChem proposals at the gentle slots
        stats['lib_gentle'] = stats.get('lib_gentle', 0) + 1
        final = merge(smis, keys, p['pc'], p['pc_keys'], SLOTS_GENTLE)
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--remap", choices=["none", "v1", "v2", "v3"], required=True)
    ap.add_argument("--libgate", choices=["none", "gentle"], required=True)
    ap.add_argument("--name", required=True)
    a = ap.parse_args()
    meta = json.load(open(os.path.join(SRC, "kernel-metadata.json")))
    nb = json.load(open(os.path.join(SRC, meta["code_file"])))
    c11 = "".join(nb["cells"][11]["source"])
    m_b64 = re.search(r"^FROZEN_B64 = '([A-Za-z0-9+/=]+)'$", c11, re.M)
    m_sha = re.search(r"^FROZEN_SHA256 = '([0-9a-f]{64})'$", c11, re.M)
    raw = base64.b64decode(m_b64.group(1))
    assert hashlib.sha256(raw).hexdigest() == m_sha.group(1), "pinned source and checksum differ"
    fz = json.loads(raw)
    s34 = "".join(fz["cells"][34]["source"])
    s43 = "".join(fz["cells"][43]["source"])
    assert s34.count(OLD_34) == 1 and s43.count(OLD_43) == 1, "the base cells changed: check the anchors"
    s34 = REMAP_FN.replace("__MODE__", repr(a.remap)) + s34.replace(OLD_34, NEW_34)
    s43 = f"Q12_LIBGATE = {a.libgate == 'gentle'}\n" + s43.replace(OLD_43, NEW_43)
    compile(s34, "cell34", "exec"); compile(s43, "cell43", "exec")
    fz["cells"][34]["source"] = s34
    fz["cells"][43]["source"] = s43
    new_raw = json.dumps(fz).encode("utf-8")
    new_sha = hashlib.sha256(new_raw).hexdigest()
    c11 = c11.replace(m_b64.group(0), "FROZEN_B64 = '" + base64.b64encode(new_raw).decode() + "'")
    c11 = c11.replace(m_sha.group(0), f"FROZEN_SHA256 = '{new_sha}'")
    assert c11.count(new_sha) == 1 and m_sha.group(1) not in c11
    nb["cells"][11]["source"] = c11
    note = (f"**Q12 variant ({a.name})**: lever A remap = `{a.remap}`, lever B library gate = `{a.libgate}`. "
            "Only pinned cells 34 and 43 differ from p512icegl (see src/q12/build_q12.py).")
    nb["cells"].insert(0, {"cell_type": "markdown", "metadata": {}, "source": note})
    out = os.path.join(ROOT, "notebooks", a.name)
    os.makedirs(out, exist_ok=True)
    fn = f"{a.name}.ipynb"
    json.dump(nb, open(os.path.join(out, fn), "w"))
    meta.update(id=f"itsasup/{a.name}-source", title=f"{a.name}-source", code_file=fn)
    meta.pop("id_no", None)
    json.dump(meta, open(os.path.join(out, "kernel-metadata.json"), "w"), indent=1)
    print("wrote", out, "| pinned source sha", new_sha[:12], "| remap", a.remap, "| libgate", a.libgate)


if __name__ == "__main__":
    main()
