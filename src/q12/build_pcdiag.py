"""Q12 step 1: build a CPU Kaggle script that runs ONLY the PubChem channel of p512icegl on clean0, with
rare-adduct variants, and keeps the top 100 per molecule (the champion keeps 25).

Why: on clean0 the PubChem channel ranks the answer in its top 25 for 161 of 173 [M+H]+ molecules, but for
0 of 59 rare-adduct-only molecules ([M+Na]+, formate, [M+NH4]+). This test shows whether presenting a rare-adduct
spectrum as its [M+H]+ / [M-H]- equivalent brings the answer into the list.

Variants (only rows with a rare adduct change; the neutral mass stays the same):
  v0  unchanged (control: must match the champion pc_lists.json)
  v1  [M+NH4]+ -> [M+H]+ (precursor - NH3); formate -> [M-H]- (precursor - CH2O2); [M+Cl]- -> [M-H]- (- HCl);
      [M+Na]+ / [M+K]+ -> [M+H]+ (precursor - (Na-H) or (K-H)) AND every peak shifted by the same amount
  v2  v1, but [M+Na]+ / [M+K]+ keep the original peaks and add the shifted peaks
  v3  v1, but [M+Na]+ / [M+K]+ peaks are not shifted
The script holds no answer. Scoring happens on this computer (src/q12/score_pcdiag.py).

  /opt/anaconda3/envs/casmi/bin/python src/q12/build_pcdiag.py
"""
import ast
import base64
import json
import os
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NB = os.path.join(ROOT, "notebooks", "p512icegl", "p512icegl.ipynb")
OUT = os.path.join(ROOT, "notebooks", "casmi-q12-pcdiag")


def frozen_cell(idx):
    nb = json.load(open(NB))
    ns = {}
    exec("".join(nb["cells"][11]["source"]), ns)
    raw = base64.b64decode(ns["FROZEN_B64"])
    try:
        raw = zlib.decompress(raw)
    except zlib.error:
        pass
    return "".join(json.loads(raw)["cells"][idx]["source"])


def strings_of(src, names):
    out = {}
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id in names:
            out[node.targets[0].id] = ast.literal_eval(node.value)
    return out


TEMPLATE = r'''
"""Q12 PubChem-channel diagnostic (itsasup). Runs the p512icegl PubChem channel (unchanged code, list depth 100)
on clean0 practice molecules with rare-adduct variants. No answers are in this script."""
import os, sys, glob, json, time, hashlib, subprocess
from pathlib import Path
import numpy as np, pandas as pd
T0 = time.time()

def find(pattern):
    hits = sorted(glob.glob(f'/kaggle/input/**/{pattern}', recursive=True), key=len)
    if not hits:
        raise FileNotFoundError(pattern)
    return hits[0]

def dataset_dir(slug, marker):
    hits = sorted(glob.glob(f'/kaggle/input/**/{slug}/{marker}', recursive=True), key=len)
    return Path(hits[0]).parent if hits else None

def sha256(path, n=1 << 22):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(n), b''):
            h.update(b)
    return h.hexdigest()

tag = f'cp{sys.version_info.major}{sys.version_info.minor}'
whl = [w for w in glob.glob('/kaggle/input/**/rdkit-*.whl', recursive=True) if tag in w and Path(w).name.startswith('rdkit-2026.3.3-')]
assert whl, 'Official RDKit 2026.3.3 wheel is missing'
r = subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '--no-index', '--no-deps', whl[0]], capture_output=True, text=True)
print(r.stdout[-300:], r.stderr[-300:]); r.check_returncode()

POP = dataset_dir('casmi26-pubchem-popularity-prior', 'pc_lsid.npy')
FOLD = dataset_dir('casmi26-fold-safe-fpnet', 'MODEL_INPUTS.json')
FOLD0_PATH = str(FOLD / 'fpnet_fold0.pt')
assert sha256(FOLD0_PATH) == 'ddf6eaaa8e541a16e3f0357ed30f0346e529054f75d5619aedb6024dcb1bd7f0'
env = {'CASMI_FPNET_FOLD0': FOLD0_PATH, 'CASMI_POP_DIR': str(POP), 'CASMI_POP_LAM': '0.15', 'CASMI_POP_UNION': '200',
       'CASMI_SRC_BONUS': '0.5', 'CASMI_SRC_BITS': '1', 'CASMI_NP_BONUS': '1.0', 'CASMI_LOTUS_W': '0.5',
       'NUMBA_CACHE_DIR': '/kaggle/working/numba_cache', 'PYTHONHASHSEED': '0'}
os.makedirs('/kaggle/working/numba_cache', exist_ok=True)
V3CODE = os.path.dirname(os.path.dirname(find('casmi26-v3-models/**/casmi/engine.py')))
V3MOD = os.path.dirname(find('casmi26-v3-models/**/ranker_0.pkl'))
POOL_DIR = os.path.dirname(find('pool_meta.parquet'))
PC_DIR = os.path.dirname(find('pc_smiles.npy'))
print('V3CODE', V3CODE, 'POOL', POOL_DIR, 'PC', PC_DIR, flush=True)

CORE = __CORE__
V17_PATCH = __V17__
RUNNER = __RUNNER__
assert CORE.count('\nK = 25\n') == 1
open('/kaggle/working/probe_core2.py', 'w').write(CORE.replace('\nK = 25\n', '\nK = 100\n') + V17_PATCH)
open('/kaggle/working/pc_runner.py', 'w').write(RUNNER)

TEST = find('clean0/suite_test.parquet')
te = pd.read_parquet(TEST)
H, N, C, O = 1.00782503207, 14.0030740048, 12.0, 15.9949146196
NA, K_, CL = 22.9897692809, 38.96370668, 34.96885268
SHIFT = {'[M+Na]+': NA - H, '[M+K]+': K_ - H}
DROP = {'[M+NH4]+': ('[M+H]+', N + 3 * H), '[M+CH2O2-H]-': ('[M-H]-', C + 2 * H + 2 * O), '[M+Cl]-': ('[M-H]-', H + CL)}
RARE = set(SHIFT) | set(DROP)
g = te.groupby('molecule_id').adduct.apply(set)
rare_only = sorted(g[g.apply(lambda s: bool(s & RARE) and not (s & {'[M+H]+', '[M-H]-'}))].index)
controls = sorted(g[g.apply(lambda s: not (s & RARE))].index)[:10]
print('rare-only molecules', len(rare_only), 'controls', len(controls), flush=True)

def variant(df, v):
    df = df.copy()
    if v == 'v0':
        return df
    mzs, its, ads, precs = [], [], [], []
    for r in df.itertuples():
        mz = np.asarray(r.ms2_mzs, np.float64); it = np.asarray(r.ms2_normalized_intensities, np.float64)
        a, p = r.adduct, float(r.precursor_mz)
        if a in DROP:
            a, d = DROP[a]; p = p - d
        elif a in SHIFT:
            d = SHIFT[a]; a = '[M+H]+'; p = p - d
            if v == 'v1':
                k = mz - d > 1.0; mz, it = mz[k] - d, it[k]
            elif v == 'v2':
                k = mz - d > 1.0
                mz2 = np.concatenate([mz, mz[k] - d]); it2 = np.concatenate([it, it[k]])
                o = np.argsort(mz2, kind='stable'); mz, it = mz2[o], it2[o]
        mzs.append(mz); its.append(it); ads.append(a); precs.append(p)
    df['ms2_mzs'] = mzs; df['ms2_normalized_intensities'] = its; df['adduct'] = ads; df['precursor_mz'] = precs
    return df

summary = {}
for v in ['v0', 'v1', 'v2', 'v3']:
    ids = rare_only + (controls if v == 'v0' else [])
    sub = variant(te[te.molecule_id.isin(ids)], v)
    path = f'/kaggle/working/test_{v}.parquet'; sub.to_parquet(path)
    out = f'/kaggle/working/pc_{v}.json'
    t1 = time.time()
    rr = subprocess.run([sys.executable, '/kaggle/working/pc_runner.py', V3CODE, V3MOD, POOL_DIR, PC_DIR, path, out, '4'],
                        capture_output=True, text=True, timeout=3 * 3600, env={**os.environ, **env})
    print(v, rr.stdout[-800:], rr.stderr[-1500:], flush=True)
    rr.check_returncode()
    res = json.load(open(out))
    summary[v] = dict(molecules=len(res), secs=round(time.time() - t1))
    print(v, 'done', summary[v], f'{time.time()-T0:.0f}s total', flush=True)
json.dump(dict(summary=summary, rare_only=rare_only, controls=controls), open('/kaggle/working/q12_manifest.json', 'w'), indent=1)
print('Q12 PCDIAG DONE', f'{time.time()-T0:.0f}s')
'''


def main():
    s = strings_of(frozen_cell(34), {"CORE", "V17_PATCH", "RUNNER"})
    code = (TEMPLATE.replace("__CORE__", repr(s["CORE"])).replace("__V17__", repr(s["V17_PATCH"]))
            .replace("__RUNNER__", repr(s["RUNNER"])))
    compile(code, "q12_pcdiag.py", "exec")
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "q12_pcdiag.py"), "w").write(code)
    meta = json.load(open(os.path.join(ROOT, "notebooks", "casmi-c3-probe-clean0", "kernel-metadata.json")))
    meta.update(id="itsasup/casmi-q12-pcdiag", title="casmi-q12-pcdiag", code_file="q12_pcdiag.py", enable_gpu=False)
    meta["dataset_sources"] = [d for d in meta["dataset_sources"] if "vt" not in d] + ["itsasup/casmi-valid-pack"]
    json.dump(meta, open(os.path.join(OUT, "kernel-metadata.json"), "w"), indent=1)
    print("wrote", OUT, len(code), "bytes")


if __name__ == "__main__":
    main()
