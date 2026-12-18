"""Phase 2, step 2: select the held-out structures of the practice test set.

Groups (workflow page, phase 2):
  A  all structures of enveda-np-examples (timsTOF, natural products, like the hidden test)
  B  about 500 enveda-180 structures (timsTOF, mostly drug-like)
  C  about 500 natural-product-like structures from the other libraries (other machines)
Rules (data lessons 1 and 3):
  - Select by the official metric key, so a structure is held out in all libraries.
  - Keep the neutral mass in the hidden-test range 157 to 1,159 Da.
  - The structure must have at least 1 spectrum with 1 of the 10 test adducts.
Group C uses the RDKit natural-product likeness score (NP score). It is an estimate, not a
database lookup (COCONUT/LOTUS are not on this computer).
Output: data/work/holdout_keys.csv  (metric_key, group, neutral_mass, np_score, libraries, n_rows)
Run: /opt/anaconda3/envs/casmi/bin/python src/02_select_holdout.py
"""
import os

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from rdkit import Chem, RDLogger
from rdkit.Chem import Descriptors
from rdkit.Contrib.NP_Score import npscorer

RDLogger.DisableLog("rdApp.*")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRAIN = os.path.join(ROOT, "data", "raw", "train.parquet")
KEYS = os.path.join(ROOT, "data", "work", "metric_keys.parquet")
OUT = os.path.join(ROOT, "data", "work", "holdout_keys.csv")

SEED = 42
N_B = 500
N_C = 500
N_SEALED_A = 80     # sealed final-exam set (see below)
N_SEALED_BC = 160
NP_MIN = 1.0  # NP score above 1.0 = clearly natural-product-like (scale about -5 to +5)
MASS_MIN, MASS_MAX = 157.0, 1159.0
TEST_ADDUCTS = {"[M+H]+", "[M+NH4]+", "[M+Na]+", "[M+K]+", "[M-H2O+H]+", "[M-2H2O+H]+",
                "[M-H]-", "[M-H2O-H]-", "[M+CH2O2-H]-", "[M+Cl]-"}


def main():
    rng = np.random.default_rng(SEED)
    keys = pd.read_parquet(KEYS)[["normalized_smiles", "metric_key"]]
    rows = pq.read_table(TRAIN, columns=["normalized_smiles", "ingest_lib", "adduct"]).to_pandas()
    rows = rows.merge(keys, on="normalized_smiles", how="left")
    rows["test_adduct"] = rows["adduct"].isin(TEST_ADDUCTS)

    per_key = rows.groupby("metric_key").agg(
        smiles=("normalized_smiles", "first"),
        n_rows=("ingest_lib", "size"),
        n_test_adduct=("test_adduct", "sum"),
        libraries=("ingest_lib", lambda s: ",".join(sorted(set(s)))),
    )
    print(f"metric keys: {len(per_key):,}")

    def has(lib):
        return per_key["libraries"].str.split(",").apply(lambda x: lib in x)

    in_np, in_180 = has("enveda-np-examples"), has("enveda-180")
    only_other = ~per_key["libraries"].str.contains("enveda")

    # Neutral mass for all keys (cheap), NP score only for the pools that need it.
    mols = {k: Chem.MolFromSmiles(s) for k, s in per_key["smiles"].items()}
    per_key["neutral_mass"] = [Descriptors.ExactMolWt(m) if m else np.nan for m in mols.values()]
    ok = per_key["neutral_mass"].between(MASS_MIN, MASS_MAX) & (per_key["n_test_adduct"] > 0)

    np_model = npscorer.readNPModel()
    pool_c_idx = per_key.index[only_other & ok]
    per_key["np_score"] = np.nan
    per_key.loc[pool_c_idx, "np_score"] = [npscorer.scoreMol(mols[k], np_model) for k in pool_c_idx]
    a_idx = per_key.index[in_np]
    per_key.loc[a_idx, "np_score"] = [npscorer.scoreMol(mols[k], np_model) if mols[k] else np.nan for k in a_idx]

    group_a = per_key.index[in_np]
    pool_b = per_key.index[in_180 & ~in_np & ok]
    pool_c = per_key.index[only_other & ok & (per_key["np_score"] > NP_MIN)]
    group_b = rng.choice(pool_b, size=min(N_B, len(pool_b)), replace=False)
    group_c = rng.choice(pool_c, size=min(N_C, len(pool_c)), replace=False)
    print(f"pool sizes: A {len(group_a)}  B {len(pool_b):,}  C {len(pool_c):,}")

    out = pd.concat([
        per_key.loc[group_a].assign(group="A_np_examples"),
        per_key.loc[group_b].assign(group="B_enveda180"),
        per_key.loc[group_c].assign(group="C_other_np"),
    ]).reset_index()

    # Sealed final-exam structures (added 27 Nov): no decision may use them; only the final check.
    # 80 of the 250 group A structures move to the sealed set; 160 new B and 160 new C structures join it.
    seal_rng = np.random.default_rng(SEED + 1)
    sealed_a = set(seal_rng.choice(np.asarray(group_a), size=N_SEALED_A, replace=False))
    sealed_b = seal_rng.choice(np.setdiff1d(np.asarray(pool_b), group_b), size=N_SEALED_BC, replace=False)
    sealed_c = seal_rng.choice(np.setdiff1d(np.asarray(pool_c), group_c), size=N_SEALED_BC, replace=False)
    out["split"] = np.where(out["metric_key"].isin(sealed_a), "sealed", "dev")
    out = pd.concat([out,
                     per_key.loc[sealed_b].assign(group="B_enveda180", split="sealed").reset_index(),
                     per_key.loc[sealed_c].assign(group="C_other_np", split="sealed").reset_index()],
                    ignore_index=True)
    print(out.groupby(["split", "group"]).size().to_string())
    out = out[["metric_key", "group", "split", "neutral_mass", "np_score", "libraries", "n_rows", "n_test_adduct",
               "smiles"]]
    out.to_csv(OUT, index=False)

    held = set(out["metric_key"])
    removed = rows["metric_key"].isin(held)
    print(f"held-out structures: {len(held):,}")
    print(out.groupby("group").agg(n=("metric_key", "size"), mass_median=("neutral_mass", "median"),
                                   np_median=("np_score", "median"), rows=("n_rows", "sum")).round(2).to_string())
    print(f"training rows removed: {removed.sum():,} of {len(rows):,} ({removed.mean():.2%})")
    print("rows removed by library:")
    print(rows.loc[removed, "ingest_lib"].value_counts().to_string())
    print(f"A in A-group with mass out of range: {(~per_key.loc[group_a, 'neutral_mass'].between(MASS_MIN, MASS_MAX)).sum()}")
    print(f"saved {OUT}")


if __name__ == "__main__":
    main()
