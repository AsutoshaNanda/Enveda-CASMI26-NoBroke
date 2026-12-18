"""Method M0, step 1: make a GLACIER (ms-pred) data set from the timsTOF training spectra.

Source rows: instrument timsTOF (enveda-180, enveda-np-examples), 1 collision energy per spectrum
(msg_known_ce rule: no imputed energies), 1 of the 10 test adducts.
Do not train on the practice set: all rows of the 1,250 held-out structures are removed.
The split (train / val / test) is made by the official metric key, so 1 structure is in 1 split only.
ms-pred knows only Orbitrap and QTOF in its MassSpecGym config, so the instrument is written as "QTOF"
(timsTOF is a QTOF type). The real name stays in the column instrument_orig.

Output (ms-pred format), in data/work/glacier_tims/:
  labels.tsv, spec_files.hdf5 (one "<spec>.ms" text per spectrum), splits/split.tsv, audit.json
Next steps run on Colab: MAGMa fragment step, then the GLACIER fine-tune from the MassSpecGym weights.
Run: /opt/anaconda3/envs/casmi/bin/python src/06_glacier_dataset.py [--max-structures 40000]
"""
import argparse
import json
import os

import h5py
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRAIN = os.path.join(ROOT, "data", "raw", "train.parquet")
KEYS = os.path.join(ROOT, "data", "work", "metric_keys.parquet")
HOLD = os.path.join(ROOT, "data", "work", "holdout_keys.csv")
OUT = os.path.join(ROOT, "data", "work", "glacier_tims")

# competition adduct name -> ms-pred adduct name (src/ms_pred/common/chem_utils.py, ion2mass)
ADDUCT_MAP = {"[M+H]+": "[M+H]+", "[M+NH4]+": "[M+NH4]+", "[M+Na]+": "[M+Na]+", "[M+K]+": "[M+K]+",
              "[M-H2O+H]+": "[M-H2O+H]+", "[M-2H2O+H]+": "[M+H-2H2O]+", "[M-H]-": "[M-H]-",
              "[M-H2O-H]-": "[M-H2O-H]-", "[M+CH2O2-H]-": "[M+CHO2]-", "[M+Cl]-": "[M+Cl]-"}
PEAK_LIMIT_DA = 2.2
MAX_SPEC_PER_KEY_ADDUCT = 6
SEED = 3


def ce_label(v):
    return str(int(v)) if float(v).is_integer() else str(float(v))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-structures", type=int, default=40000, help="0 = all structures")
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    rng = np.random.default_rng(SEED)

    cols = ["normalized_smiles", "inchikey", "molecular_formula", "instrument_type", "adduct", "precursor_mz",
            "collision_energy_ev", "ms2_mzs", "ms2_normalized_intensities", "ingest_lib"]
    t = pq.read_table(TRAIN, columns=["instrument_type", "adduct", "collision_energy_ev"]).to_pandas()
    n_ce = t["collision_energy_ev"].apply(lambda x: 0 if x is None else len(x)).to_numpy()
    ok = (t["instrument_type"].eq("timsTOF") & t["adduct"].isin(ADDUCT_MAP) & (n_ce == 1)).to_numpy()
    rows_idx = np.flatnonzero(ok)
    del t
    d = pq.read_table(TRAIN, columns=cols).take(rows_idx).to_pandas()
    d["row_id"] = rows_idx
    d = d.merge(pd.read_parquet(KEYS)[["normalized_smiles", "metric_key"]], on="normalized_smiles", how="left")
    held = set(pd.read_csv(HOLD)["metric_key"])
    n_before = len(d)
    d = d[~d["metric_key"].isin(held) & d["metric_key"].notna()]
    print(f"timsTOF single-energy rows with a test adduct: {n_before:,}; after removal of held-out: {len(d):,}")

    keys = d["metric_key"].unique()
    if a.max_structures and len(keys) > a.max_structures:
        keys = rng.choice(keys, size=a.max_structures, replace=False)
        d = d[d["metric_key"].isin(set(keys))]
    # cap the spectra for each structure and adduct, so a few structures do not dominate
    d = d.sample(frac=1.0, random_state=SEED).groupby(["metric_key", "adduct"]).head(MAX_SPEC_PER_KEY_ADDUCT)
    d = d.sort_values("row_id").reset_index(drop=True)

    split_of = pd.Series(rng.choice(["train", "val", "test"], size=len(keys), p=[0.90, 0.05, 0.05]), index=keys)
    d["spec"] = "tims_" + d["row_id"].astype(str)
    d["split"] = d["metric_key"].map(split_of)

    os.makedirs(os.path.join(a.out, "splits"), exist_ok=True)
    labels = pd.DataFrame({
        "dataset": "enveda_tims", "spec": d["spec"], "ionization": d["adduct"].map(ADDUCT_MAP),
        "formula": d["molecular_formula"], "smiles": d["normalized_smiles"], "inchikey": d["inchikey"],
        "instrument": "QTOF", "collision_energies": d["collision_energy_ev"].apply(lambda x: f"['{ce_label(x[0])}']"),
        "precursor": d["precursor_mz"], "collision_imputed": False,
        "instrument_orig": d["instrument_type"], "ingest_lib": d["ingest_lib"], "metric_key": d["metric_key"],
    })
    n_empty = 0
    with h5py.File(os.path.join(a.out, "spec_files.hdf5"), "w", libver="latest") as h5:
        for r, lab in zip(d.itertuples(index=False), labels.itertuples(index=False)):
            mz = np.asarray(r.ms2_mzs, float)
            it = np.asarray(r.ms2_normalized_intensities, float)
            keep = mz <= r.precursor_mz + PEAK_LIMIT_DA  # same peak filter as the test (data lesson 4)
            if keep.sum() == 0:
                n_empty += 1
                continue
            header = "\n".join([f"#compound {lab.spec}", f"#formula {lab.formula}", f"#parentmass {lab.precursor}",
                                f"#ionization {lab.ionization}", f"#InChiKey {lab.inchikey}",
                                f"#smiles {lab.smiles}", "#instrumentation QTOF"])
            peaks = "\n".join(f"{m} {i}" for m, i in zip(mz[keep], it[keep]))
            text = f"{header}\n\n>collision {ce_label(r.collision_energy_ev[0])} eV\n{peaks}\n"
            ds = h5.create_dataset(f"{lab.spec}.ms", (1,), dtype=h5py.string_dtype("utf-8"))
            ds[0] = text
    labels.to_csv(os.path.join(a.out, "labels.tsv"), sep="\t", index=False)
    pd.DataFrame({"name": d["spec"], "split": d["split"]}).to_csv(
        os.path.join(a.out, "splits", "split.tsv"), sep="\t", index=False)

    audit = {"spectra": int(len(labels)), "structures": int(d["metric_key"].nunique()),
             "empty_after_peak_filter": n_empty, "held_out_overlap": int(d["metric_key"].isin(held).sum()),
             "split_spectra": d["split"].value_counts().to_dict(),
             "adducts": labels["ionization"].value_counts().to_dict(),
             "collision_energies": labels["collision_energies"].value_counts().head(10).to_dict()}
    with open(os.path.join(a.out, "audit.json"), "w") as f:
        json.dump(audit, f, indent=1)
    print(json.dumps(audit, indent=1))


if __name__ == "__main__":
    main()
