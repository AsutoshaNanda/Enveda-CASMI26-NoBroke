"""M0 v2, step 0 (this computer): the split plan for a bigger GLACIER timsTOF set, made from the PUBLIC Zenodo
Enveda-180 release only (record 20436851, file enveda-180-filtered.parquet, CC-BY-4.0; host: allowed, thread 743569).

Why: M0 (2 Dec) used 40,000 structures and stopped at its 5-hour limit (test cosine 0.467 -> 0.698). M0 v2 uses
about 2.5 times more structures. The training notebook gets only this plan (spectrum titles of the public release + split)
and downloads the spectra from Zenodo itself. No row of train.parquet, test.parquet or the practice pack goes there.

Rules kept from M0 (src/06_glacier_dataset.py): single collision energy, the test adducts, peaks above the precursor
removed later in the data notebook (data lesson 4), at most 6 spectra for each structure and adduct, split by the
official metric key. Held-out practice structures (data/work/holdout_keys.csv, all groups, and the practice pack
inchikey14 list) are removed. M0 val and test structures stay val and test, so M0 and M0 v2 are compared on the same
test structures. New structures go to train.

  /opt/anaconda3/envs/casmi/bin/python src/m0/build_m0v2_plan.py --structures 100000
Output: data/work/m0v2/plan/m0v2_plan.csv (title, split, metric_key) and plan_audit.json
"""
import argparse
import json
import os
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))
ZEN = os.path.join(ROOT, "data/external/zenodo-e180/enveda-180-filtered.parquet")
ADDUCTS = {"[M+H]+", "[M+NH4]+", "[M+Na]+", "[M+K]+", "[M-H]-", "[M+FA-H]-", "[M+Cl]-"}   # test adducts present in the release
CAP, SEED = 6, 3


def mkey(smi):
    import importlib
    return importlib.import_module("01_metric_keys").metric_key(smi)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--structures", type=int, default=100000)
    a = ap.parse_args()
    rng = np.random.default_rng(SEED)
    z = pq.read_table(ZEN, columns=["title", "adduct", "collision_energies", "inchikey", "smiles"]).to_pandas()
    n0 = len(z)
    z = z[~z["collision_energies"].str.contains(",") & z["adduct"].isin(ADDUCTS)].copy()
    print(f"release rows {n0:,}; single energy with a test adduct {len(z):,}", flush=True)

    # inchikey -> metric key: from the keys already computed for the same structures, else computed here
    tr = pq.read_table(os.path.join(ROOT, "data/raw/train.parquet"), columns=["inchikey", "normalized_smiles"]).to_pandas()
    tr = tr.drop_duplicates("inchikey").merge(pd.read_parquet(os.path.join(ROOT, "data/work/metric_keys.parquet"))
                                              [["normalized_smiles", "metric_key"]], on="normalized_smiles", how="left")
    ik2key = dict(zip(tr["inchikey"], tr["metric_key"]))
    del tr
    z["metric_key"] = z["inchikey"].map(ik2key)
    miss = z.loc[z["metric_key"].isna()].drop_duplicates("inchikey")
    print(f"structures without a cached key: {len(miss):,} (computed now)", flush=True)
    with Pool(max(1, os.cpu_count() - 1)) as p:
        got = dict(zip(miss["inchikey"], p.map(mkey, miss["smiles"].tolist(), chunksize=50)))
    z.loc[z["metric_key"].isna(), "metric_key"] = z.loc[z["metric_key"].isna(), "inchikey"].map(got)
    z = z[z["metric_key"].notna()]

    held = set(pd.read_csv(os.path.join(ROOT, "data/work/holdout_keys.csv"))["metric_key"])
    held14 = set(pd.read_csv(os.path.join(ROOT, "data/work/export/casmi-valid-pack/holdout_inchikey14.csv"))["inchikey14"])
    n1 = len(z)
    z = z[~z["metric_key"].isin(held) & ~z["inchikey"].str[:14].isin(held14)]
    print(f"rows removed as held-out practice structures: {n1 - len(z):,}", flush=True)

    m0 = pd.read_csv(os.path.join(ROOT, "data/work/glacier_tims/labels.tsv"), sep="\t", usecols=["spec", "metric_key"])
    m0 = m0.merge(pd.read_csv(os.path.join(ROOT, "data/work/glacier_tims/splits/split.tsv"), sep="\t"),
                  left_on="spec", right_on="name")
    m0split = m0.drop_duplicates("metric_key").set_index("metric_key")["split"]
    keys_all = z["metric_key"].unique()
    old = [k for k in keys_all if k in m0split.index]
    new = np.array([k for k in keys_all if k not in m0split.index])
    n_new = max(0, min(len(new), a.structures - len(old)))
    pick = set(old) | set(rng.choice(new, size=n_new, replace=False))
    z = z[z["metric_key"].isin(pick)]
    z = z.sample(frac=1.0, random_state=SEED).groupby(["metric_key", "adduct"]).head(CAP)
    z["split"] = z["metric_key"].map(m0split).fillna("train")
    z = z.sort_values("title")
    out = os.path.join(ROOT, "data/work/m0v2/plan")
    os.makedirs(out, exist_ok=True)
    z[["title", "split", "metric_key"]].to_csv(os.path.join(out, "m0v2_plan.csv"), index=False)

    # checks: no held-out structure, M0 test structures only in test, the split is by structure
    assert not z["metric_key"].isin(held).any()
    assert z.groupby("metric_key")["split"].nunique().max() == 1
    t_m0 = set(m0split[m0split == "test"].index)
    assert z.loc[z["metric_key"].isin(t_m0), "split"].eq("test").all()
    audit = {"source": "Zenodo 20436851 enveda-180-filtered.parquet (CC-BY-4.0)", "spectra": int(len(z)),
             "structures": int(z["metric_key"].nunique()), "m0_structures_kept": int(len(old)), "new_structures": int(n_new),
             "split_spectra": z["split"].value_counts().to_dict(),
             "split_structures": z.drop_duplicates("metric_key")["split"].value_counts().to_dict(),
             "adducts": z["adduct"].value_counts().to_dict(), "held_out_overlap": 0}
    json.dump(audit, open(os.path.join(out, "plan_audit.json"), "w"), indent=1)
    json.dump({"title": "e180-glacier-plan-v2", "id": "<kaggle-user>/e180-glacier-plan-v2",
               "licenses": [{"name": "CC-BY-4.0"}]}, open(os.path.join(out, "dataset-metadata.json"), "w"), indent=1)
    print(json.dumps(audit, indent=1))


if __name__ == "__main__":
    main()
