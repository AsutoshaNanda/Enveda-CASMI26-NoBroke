"""Phase 2, step 1: calculate the official metric key for each unique training structure.

The metric key is the official scorer rule: remove stereo, canonical tautomer, InChIKey first 14 characters.
Output: data/work/metric_keys.parquet with the columns
  normalized_smiles, inchikey14 (the given column), metric_key, n_rows, libraries.
Run with the casmi environment:
  /opt/anaconda3/envs/casmi/bin/python src/01_metric_keys.py
"""
import os
import sys
import time
from multiprocessing import Pool

import pandas as pd
import pyarrow.parquet as pq
from rdkit import Chem, RDLogger
from rdkit.Chem.MolStandardize import rdMolStandardize

RDLogger.DisableLog("rdApp.*")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRAIN = os.path.join(ROOT, "data", "raw", "train.parquet")
OUT = os.path.join(ROOT, "data", "work", "metric_keys.parquet")

_ENUM = None


def metric_key(smiles):
    """Official metric key (same code as the scorer, see the dataset guide)."""
    global _ENUM
    if _ENUM is None:
        _ENUM = rdMolStandardize.TautomerEnumerator()
    try:
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            return None
        Chem.RemoveStereochemistry(mol)
        canonical = _ENUM.Canonicalize(mol)
        return Chem.MolToInchiKey(canonical)[:14]
    except Exception:
        return None


def main():
    t0 = time.time()
    cols = ["normalized_smiles", "inchikey14", "ingest_lib"]
    df = pq.read_table(TRAIN, columns=cols).to_pandas()
    print(f"rows {len(df):,}  read in {time.time() - t0:.0f} s", flush=True)
    g = df.groupby("normalized_smiles", sort=False).agg(
        inchikey14=("inchikey14", "first"),
        n_rows=("inchikey14", "size"),
        libraries=("ingest_lib", lambda s: ",".join(sorted(set(s)))),
    ).reset_index()
    del df
    print(f"unique structures {len(g):,}", flush=True)

    smiles = g["normalized_smiles"].tolist()
    keys = []
    n_proc = max(1, (os.cpu_count() or 2) - 1)
    with Pool(n_proc) as pool:
        for i, k in enumerate(pool.imap(metric_key, smiles, chunksize=200)):
            keys.append(k)
            if (i + 1) % 20000 == 0:
                print(f"  {i + 1:,} / {len(smiles):,}  {time.time() - t0:.0f} s", flush=True)
    g["metric_key"] = keys

    n_fail = g["metric_key"].isna().sum()
    n_diff = (g["metric_key"].notna() & (g["metric_key"] != g["inchikey14"])).sum()
    print(f"failed {n_fail:,}  key differs from the given inchikey14: {n_diff:,}", flush=True)
    print(f"unique metric keys {g['metric_key'].nunique():,}  unique given inchikey14 {g['inchikey14'].nunique():,}")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    g.to_parquet(OUT, index=False)
    print(f"saved {OUT}  total {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    sys.exit(main())
