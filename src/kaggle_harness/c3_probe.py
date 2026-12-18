"""Class 3 probe (Q01b step 1, see logs/q01b-design.md): find every row of every attached candidate source that holds
a practice answer. It runs on Kaggle (CPU) with the same datasets as the p509 harness. It reads only; it changes nothing.

A "store" is 1 table of structures:
  offset store : <prefix>mass.npy + <prefix>off.npy + <prefix>smiles.npy (a byte buffer)  -- PubChem tier, supplements, VT
  object store : <prefix>mass.npy + <prefix>smiles.npy (an object array)                  -- DreaMS natural products
  pickle store : <prefix>mass.npy + <prefix>meta.pkl (keys "smiles", "keys")              -- COCONUT, ChEBI/LMSD, PubChemLite
  table store  : a parquet or csv file with a SMILES column (and a mass column, if it has one)
A row is a HIT when its metric key (stereo removed, canonical tautomer, InChIKey first 14) equals a practice key,
or when its InChIKey first 14 characters equal the raw InChIKey14 of a practice structure.
Speed: only rows within TOL Da of a practice mass are parsed, and only rows with the same heavy-atom formula get a key.

Outputs (in OUT): hits.csv, stores.csv, unpaired.csv, truth_presence.csv, probe_manifest.json.
Local test: C3_INPUT=<folder> C3_OUT=<folder> python c3_probe.py
"""
import glob
import json
import os
import pickle
import subprocess
import sys
import time
from collections import Counter
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

T0 = time.time()
IN = Path(os.environ.get("C3_INPUT", "/kaggle/input"))
OUT = Path(os.environ.get("C3_OUT", "/kaggle/working/probe"))
OUT.mkdir(parents=True, exist_ok=True)
TOL = 0.01                      # Da, the same window as the design
CHUNK = 20_000_000              # rows per chunk for the mass scan
SKIP_PARTS = ("enveda-CASMI26-molecule-id-mass-spectra", "casmi-valid-pack", "rdkit-2026-3-3-wheel")
MASS_COLS = ("monoisotopic_mass", "exact_mass", "neutral_mono_mass", "mono_mass", "neutral_mass", "mass", "exactmass")
TRUTH = __TRUTH__               # [[metric_key, inchikey14, smiles], ...]

tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
whl = [w for w in glob.glob(str(IN / "**" / "rdkit-*.whl"), recursive=True)
       if tag in w and Path(w).name.startswith("rdkit-2026.3.3-")]
if whl:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--no-index", "--no-deps", whl[0]], check=True)
from rdkit import Chem, RDLogger  # noqa: E402
from rdkit.Chem import Descriptors  # noqa: E402
from rdkit.Chem.MolStandardize import rdMolStandardize  # noqa: E402

RDLogger.DisableLog("rdApp.*")
import rdkit  # noqa: E402

print("rdkit", rdkit.__version__, "| python", sys.version.split()[0], flush=True)


def log(*a):
    print(f"[{time.time() - T0:7.0f}s]", *a, flush=True)


def heavy(mol):
    c = Counter(a.GetSymbol() for a in mol.GetAtoms() if a.GetAtomicNum() != 1)
    return ",".join(f"{k}{v}" for k, v in sorted(c.items()))


_ENUM = None


def mkey(mol):
    global _ENUM
    if _ENUM is None:
        _ENUM = rdMolStandardize.TautomerEnumerator()
    m = Chem.Mol(mol)
    Chem.RemoveStereochemistry(m)
    return Chem.MolToInchiKey(_ENUM.Canonicalize(m))[:14]


# ---- the practice answers
T = pd.DataFrame(TRUTH, columns=["metric_key", "inchikey14", "smiles"])
_tm = [Chem.MolFromSmiles(s) for s in T.smiles]
assert all(m is not None for m in _tm), "a practice SMILES does not parse"
T["mass"] = [Descriptors.ExactMolWt(m) for m in _tm]
T["heavy"] = [heavy(m) for m in _tm]
T["check_key"] = [mkey(m) for m in _tm]
bad = (T.check_key != T.metric_key).sum()
log(f"{len(T)} practice answers; {bad} keys differ from the local keys (expect 0)")
KEYS = set(T.metric_key)
IK14 = dict(zip(T.inchikey14, T.metric_key))
HEAVY = set(T.heavy)
TM = np.sort(T.mass.values.astype(np.float64))


def near(m):
    """Boolean mask: mass within TOL of any practice mass. Works for unsorted arrays."""
    m = np.asarray(m, dtype=np.float64)
    pos = np.clip(np.searchsorted(TM, m), 1, len(TM) - 1)
    d = np.minimum(np.abs(m - TM[pos - 1]), np.abs(m - TM[pos]))
    return np.isfinite(m) & (d <= TOL)


def check(smiles):
    """Worker: SMILES -> metric key if the heavy-atom formula matches a practice answer, else None."""
    try:
        mol = Chem.MolFromSmiles(smiles)
        if mol is None or heavy(mol) not in HEAVY:
            return None
        k = mkey(mol)
        return k if k in KEYS else None
    except Exception:
        return None


def mass_of(smiles):
    try:
        mol = Chem.MolFromSmiles(smiles)
        return Descriptors.ExactMolWt(mol) if mol is not None else np.nan
    except Exception:
        return np.nan


POOL = get_context("fork").Pool(os.cpu_count() or 4)   # fork: the workers get the practice sets
HITS, STORES, UNPAIRED = [], [], []


def rel(p):
    return str(p).replace(str(IN), "")


def finish(name, kind, rows, n_all, smiles, masses, extra_ik=None, t0=None):
    """rows: row numbers inside the store; smiles/masses: the same length. extra_ik: {row: raw inchikey}."""
    keys = POOL.map(check, smiles, chunksize=2000) if smiles else []
    n_hit = 0
    for r, s, mval, k in zip(rows, smiles, masses, keys):
        if k is not None:
            HITS.append(dict(store=name, kind=kind, row=int(r), metric_key=k, by="metric_key", mass=float(mval), smiles=s))
            n_hit += 1
    for r, ik in (extra_ik or {}).items():
        k = IK14.get(str(ik)[:14])
        if k is not None:
            HITS.append(dict(store=name, kind=kind, row=int(r), metric_key=k, by="inchikey14", mass=np.nan, smiles=""))
            n_hit += 1
    STORES.append(dict(store=name, kind=kind, rows=int(n_all), window_rows=len(smiles), hits=n_hit,
                       seconds=round(time.time() - (t0 or time.time()), 1)))
    log(f"{kind:7s} {name}: {n_all:,} rows, {len(smiles):,} in the window, {n_hit} hits")


def window_rows(mass):
    idx = []
    for a in range(0, len(mass), CHUNK):
        idx.append(np.nonzero(near(mass[a:a + CHUNK]))[0] + a)
    return np.concatenate(idx) if idx else np.zeros(0, np.int64)


def skip(p):
    return any(s in str(p) for s in SKIP_PARTS)


def files(*suffixes):
    """All files under IN that end with a suffix. os.walk follows linked folders (Path.rglob does not, lesson L20)."""
    out = []
    for d, _, fs in os.walk(IN, followlinks=True):
        out += [Path(d) / f for f in fs if f.endswith(suffixes)]
    return sorted(out)


done = set()
# ---- 1. stores with a <prefix>mass.npy
for mp in files("mass.npy"):
    if skip(mp):
        continue
    pre = str(mp)[: -len("mass.npy")]
    t0 = time.time()
    try:
        mass = np.load(mp, mmap_mode="r")
        if mass.ndim != 1:
            UNPAIRED.append(dict(file=rel(mp), note=f"mass array with shape {mass.shape}"))
            continue
        if os.path.isfile(pre + "off.npy") and os.path.isfile(pre + "smiles.npy"):
            off = np.load(pre + "off.npy", mmap_mode="r")
            buf = np.load(pre + "smiles.npy", mmap_mode="r")
            if off.shape != (len(mass) + 1,) or buf.dtype != np.uint8:
                UNPAIRED.append(dict(file=rel(mp), note=f"offset store with off {off.shape} buf {buf.dtype}"))
                continue
            idx = window_rows(mass)
            o1 = np.asarray(off[idx], np.int64)
            o2 = np.asarray(off[idx + 1], np.int64)
            smi = [bytes(buf[a:b]).decode("ascii", "replace") for a, b in zip(o1, o2)]
            finish(rel(mp), "offset", idx, len(mass), smi, mass[idx], t0=t0)
            done |= {pre + "off.npy", pre + "smiles.npy", str(mp)}
        elif os.path.isfile(pre + "smiles.npy"):
            s = np.load(pre + "smiles.npy", allow_pickle=True, mmap_mode=None)
            if len(s) != len(mass):
                UNPAIRED.append(dict(file=rel(mp), note=f"smiles {len(s)} vs mass {len(mass)}"))
                continue
            idx = window_rows(mass)
            smi = [x.decode() if isinstance(x, bytes) else str(x) for x in s[idx]]
            finish(rel(mp), "object", idx, len(mass), smi, mass[idx], t0=t0)
            done |= {pre + "smiles.npy", str(mp)}
        elif os.path.isfile(pre + "meta.pkl"):
            meta = pickle.load(open(pre + "meta.pkl", "rb"))
            s = np.asarray(meta["smiles"], dtype=object)
            if len(s) != len(mass):
                UNPAIRED.append(dict(file=rel(mp), note=f"meta smiles {len(s)} vs mass {len(mass)}"))
                continue
            idx = window_rows(mass)
            ks = np.asarray(meta.get("keys", []), dtype=object)
            ik = {i: k for i, k in enumerate(ks) if str(k)[:14] in IK14} if len(ks) == len(mass) else {}
            finish(rel(mp), "pickle", idx, len(mass), [str(x) for x in s[idx]], mass[idx], extra_ik=ik, t0=t0)
            done |= {pre + "meta.pkl", str(mp)}
        else:
            UNPAIRED.append(dict(file=rel(mp), note="no smiles array or meta.pkl with the same prefix"))
    except Exception as e:
        UNPAIRED.append(dict(file=rel(mp), note=f"error {type(e).__name__}: {e}"[:300]))
        log("error", rel(mp), repr(e)[:200])

# ---- 2. tables (parquet, csv) with a SMILES column
tables = files(".parquet", ".csv", ".csv.gz")
for tp in tables:
    if skip(tp):
        continue
    t0 = time.time()
    try:
        if tp.suffix == ".parquet":
            cols = pq.ParquetFile(tp).schema_arrow.names
            n_all = pq.ParquetFile(tp).metadata.num_rows
        else:
            cols = list(pd.read_csv(tp, nrows=0).columns)
            n_all = None
        scol = next((c for c in cols if "smiles" in c.lower()), None)
        icol = next((c for c in cols if "inchikey" in c.lower()), None)
        mcol = next((c for c in cols for m in MASS_COLS if c.lower() == m), None)
        if scol is None and icol is None:
            continue
        rd = (lambda cs: pd.read_parquet(tp, columns=cs)) if tp.suffix == ".parquet" else (lambda cs: pd.read_csv(tp, usecols=cs))
        ik = {}
        if icol is not None:
            v = rd([icol])[icol].astype(str).str[:14]
            ik = {i: x for i, x in zip(np.nonzero(v.isin(IK14).values)[0], v[v.isin(IK14)])}
        if scol is None:
            finish(rel(tp), "table", [], len(v), [], [], extra_ik=ik, t0=t0)
            continue
        if mcol is not None and tp.suffix == ".parquet":
            # read in parts, keep only the rows in the window (some tables are large)
            keep_s, keep_m, keep_i, base = [], [], [], 0
            for b in pq.ParquetFile(tp).iter_batches(columns=[scol, mcol], batch_size=2_000_000):
                bm = pd.to_numeric(b.column(mcol).to_pandas(), errors="coerce").values
                w = np.nonzero(near(bm))[0]
                bs = b.column(scol).to_pylist()
                keep_s += [str(bs[i]) for i in w]; keep_m += list(bm[w]); keep_i += list(w + base)
                base += len(bm)
            finish(rel(tp), "table", keep_i, base, keep_s, keep_m, extra_ik=ik, t0=t0)
            continue
        if mcol is not None:
            df = rd([scol, mcol])
            mass = pd.to_numeric(df[mcol], errors="coerce").values
        else:
            df = rd([scol])
            if len(df) > 6_000_000:
                UNPAIRED.append(dict(file=rel(tp), note=f"{len(df):,} rows, SMILES but no mass column: not parsed"))
                finish(rel(tp), "table", [], len(df), [], [], extra_ik=ik, t0=t0)
                continue
            mass = np.array(POOL.map(mass_of, df[scol].astype(str).tolist(), chunksize=5000))
        idx = np.nonzero(near(mass))[0]
        finish(rel(tp), "table", idx, len(df), df[scol].astype(str).values[idx].tolist(), mass[idx], extra_ik=ik, t0=t0)
    except Exception as e:
        UNPAIRED.append(dict(file=rel(tp), note=f"error {type(e).__name__}: {e}"[:300]))
        log("error", rel(tp), repr(e)[:200])

# ---- 3. other pickle files with SMILES (not paired with a mass array)
for kp in files(".pkl"):
    if skip(kp) or str(kp) in done or kp.stat().st_size > 3e9:
        continue
    t0 = time.time()
    try:
        obj = pickle.load(open(kp, "rb"))
        if isinstance(obj, pd.DataFrame):
            obj = {c: obj[c].values for c in obj.columns}
        if not isinstance(obj, dict):
            continue
        scol = next((c for c in obj if isinstance(c, str) and "smiles" in c.lower()), None)
        if scol is None:
            continue
        s = [str(x) for x in obj[scol]]
        if len(s) > 6_000_000:
            UNPAIRED.append(dict(file=rel(kp), note=f"{len(s):,} SMILES in a pickle: not parsed"))
            continue
        mass = np.array(POOL.map(mass_of, s, chunksize=5000))
        idx = np.nonzero(near(mass))[0]
        finish(rel(kp), "pickle", idx, len(s), [s[i] for i in idx], mass[idx], t0=t0)
    except Exception as e:
        UNPAIRED.append(dict(file=rel(kp), note=f"error {type(e).__name__}: {e}"[:300]))

POOL.close()
H = pd.DataFrame(HITS, columns=["store", "kind", "row", "metric_key", "by", "mass", "smiles"])
H.to_csv(OUT / "hits.csv", index=False)
pd.DataFrame(STORES).to_csv(OUT / "stores.csv", index=False)
pd.DataFrame(UNPAIRED, columns=["file", "note"]).to_csv(OUT / "unpaired.csv", index=False)
is_vt = H.store.str.contains("casmi26-vt", case=False)   # the virtual-structure table: the method under test
db, vt = H[~is_vt], H[is_vt]
P = T[["metric_key", "mass"]].copy()
P["db_stores"] = P.metric_key.map(db.groupby("metric_key").store.nunique()).fillna(0).astype(int)
P["vt_rows"] = P.metric_key.map(vt.groupby("metric_key").size()).fillna(0).astype(int)
P.to_csv(OUT / "truth_presence.csv", index=False)
man = dict(practice=len(T), keys_differ=int(bad), stores=len(STORES), unpaired=len(UNPAIRED), hit_rows=len(H),
           truths_in_db=int((P.db_stores > 0).sum()), truths_only_vt=int(((P.db_stores == 0) & (P.vt_rows > 0)).sum()),
           truths_nowhere=int(((P.db_stores == 0) & (P.vt_rows == 0)).sum()), rdkit=rdkit.__version__,
           python=sys.version.split()[0], tol_da=TOL, seconds=round(time.time() - T0, 1))
(OUT / "probe_manifest.json").write_text(json.dumps(man, indent=1))
log("PROBE_DONE", json.dumps(man))
