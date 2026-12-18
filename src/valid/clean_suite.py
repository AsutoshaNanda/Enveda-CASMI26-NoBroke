"""Build the clean practice suite clean0 (lessons L27 and L28).

  cd src && /opt/anaconda3/envs/casmi/bin/python -m valid.clean_suite --release ../data/external/enveda180_full/enveda-180.parquet

What it does:
 1. Takes the Enveda-180 release structures that are NOT in train.parquet (first 14 InChIKey characters).
 2. Removes every structure with a spectrum close to a visible test spectrum (5 ppm precursor, cosine > 0.7).
    The release may hold test answers (L28): these structures never enter a practice suite.
 3. Keeps only test-like spectra: the 10 test adducts, the test collision energies, neutral mass 157 to 1,159 Da,
    no peak above the precursor + 2.2 Da. Intensities are scaled to a maximum of 1, as in the test.
 4. Picks CLEAN_N molecules (seeded), and 1 to 6 spectra for each, close to the test count of spectra.
 5. Writes data/work/practice/clean0/ (test.parquet, truth.csv, ...) and the pack folder clean0/ for Kaggle,
    and adds the clean structures to the pack holdout list (so the outside-file leak scan sees them).
"""
import argparse
import json
import os

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from . import config as C
from .keys import metric_key, save_cache
from .suites import _save

ADDUCT_MAP = {"[M+FA-H]-": "[M+CH2O2-H]-", "[M+HCOO]-": "[M+CH2O2-H]-"}
TEST_CE = {"20", "40", "60", "20,40,60", "-20", "-40", "-60", "-60,-40,-20"}
PACK = os.path.join(C.WORK, "export", "casmi-valid-pack")
SEED = 4100


def _cos(m1, i1, m2, i2, tol=0.01):
    m1, i1, m2, i2 = (np.asarray(x, float) for x in (m1, i1, m2, i2))
    if not len(m1) or not len(m2):
        return 0.0
    i1 = i1 / (np.linalg.norm(i1) + 1e-12)
    i2 = i2 / (np.linalg.norm(i2) + 1e-12)
    j = np.clip(np.searchsorted(m2, m1), 1, len(m2) - 1)
    near = np.where(np.abs(m2[j] - m1) < np.abs(m2[j - 1] - m1), j, j - 1)
    ok = np.abs(m2[near] - m1) < tol
    return float((i1[ok] * i2[near[ok]]).sum())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", required=True)
    ap.add_argument("--name", default="clean0")
    a = ap.parse_args()
    rng = np.random.default_rng(SEED)

    train14 = set(pq.read_table(C.TRAIN, columns=["inchikey14"]).column(0).to_pylist())
    cols = ["inchikey", "smiles", "adduct", "pepmass", "collision_energies", "ionmode", "mzs", "intensities"]
    e = pq.read_table(a.release, columns=cols).to_pandas()
    e["ik14"] = e["inchikey"].astype(str).str[:14]
    e = e[~e["ik14"].isin(train14)].copy()
    print(f"release rows not in train: {len(e):,} spectra, {e['ik14'].nunique():,} structures")
    e["adduct"] = e["adduct"].replace(ADDUCT_MAP)
    e["precursor_mz"] = e["pepmass"].astype(float)
    e["mzs"] = e["mzs"].apply(lambda x: np.asarray(x, float))
    e["intensities"] = e["intensities"].apply(lambda x: np.asarray(x, float))

    # 2. no structure that is close to a visible test spectrum (L28)
    te = pd.read_parquet(C.TEST)
    order = np.argsort(e["precursor_mz"].to_numpy())
    pm = e["precursor_mz"].to_numpy()[order]
    near_test = set()
    for _, r in te.iterrows():
        p = float(r["precursor_mz"])
        lo, hi = np.searchsorted(pm, p * (1 - 5e-6)), np.searchsorted(pm, p * (1 + 5e-6))
        for k in order[lo:hi]:
            q = e.iloc[k]
            if _cos(r["ms2_mzs"], r["ms2_normalized_intensities"], np.sort(q["mzs"]), q["intensities"][np.argsort(q["mzs"])]) > 0.7:
                near_test.add(q["ik14"])
    known = os.path.join(C.WORK, "e180_test_overlap.csv")
    if os.path.exists(known):
        near_test |= set(pd.read_csv(known)["ik14"])
    e = e[~e["ik14"].isin(near_test)]
    print(f"structures close to a test spectrum, removed: {len(near_test)}")

    # 3. test-like spectra
    e = e[e["adduct"].isin(C.TEST_ADDUCTS) & e["collision_energies"].astype(str).isin(TEST_CE)].copy()
    lim = e["precursor_mz"] + C.PEAK_LIMIT_DA
    keep_peaks = [m <= l for m, l in zip(e["mzs"], lim)]
    e["mzs"] = [m[k] for m, k in zip(e["mzs"], keep_peaks)]
    e["intensities"] = [i[k] for i, k in zip(e["intensities"], keep_peaks)]
    e = e[e["mzs"].apply(len) > 0]
    keys = {s: metric_key(s) for s in e["smiles"].unique()}
    save_cache()
    e["metric_key"] = e["smiles"].map(keys)
    e = e[e["metric_key"].notna()]
    # also not in train by the official metric key (stereo and tautomer forms count as the same structure)
    train_mk = set(pd.read_parquet(C.KEYS, columns=["metric_key"])["metric_key"])
    n0 = e["metric_key"].nunique()
    e = e[~e["metric_key"].isin(train_mk)]
    print(f"structures with the metric key of a train structure, removed: {n0 - e['metric_key'].nunique()}")
    # neutral mass from the RDKit formula of the structure
    from rdkit import Chem
    from rdkit.Chem.Descriptors import ExactMolWt
    mass = {s: ExactMolWt(Chem.MolFromSmiles(s)) for s in e["smiles"].unique()}
    e["mass"] = e["smiles"].map(mass)
    e = e[(e["mass"] >= C.MASS_RANGE[0]) & (e["mass"] <= C.MASS_RANGE[1])]
    # the test has almost no [M+NH4]+ (0.3%): a molecule uses its [M+NH4]+ spectra only if it has no other
    # test adduct, and such molecules are at most 2% of the suite
    other = set(e.loc[e["adduct"] != "[M+NH4]+", "metric_key"])
    e = e[(e["adduct"] != "[M+NH4]+") | ~e["metric_key"].isin(other)]
    mols = sorted(e["metric_key"].unique())
    main_mols = sorted(other)
    nh4_only = sorted(set(mols) - other)
    print(f"test-like spectra: {len(e):,}; structures: {len(mols):,} ({len(nh4_only)} with [M+NH4]+ only)")

    # 4. pick molecules and spectra
    n_main = min(C.CLEAN_N, len(main_mols))
    n_nh4 = min(len(nh4_only), max(0, min(C.CLEAN_N - n_main, int(0.02 * C.CLEAN_N))))
    pick = sorted(list(rng.choice(main_mols, size=n_main, replace=False)) +
                  (list(rng.choice(nh4_only, size=n_nh4, replace=False)) if n_nh4 else []))
    counts = te.groupby("molecule_id").size().to_numpy()
    rows, truth = [], []
    for n, mk in enumerate(pick):
        s = e[e["metric_key"] == mk]
        k = int(min(len(s), max(1, rng.choice(counts))))
        s = s.iloc[rng.choice(len(s), size=k, replace=False)]
        mid = f"c_{n:05d}"
        for j, (_, q) in enumerate(s.iterrows()):
            o = np.argsort(q["mzs"])
            it = q["intensities"][o]
            ce = str(q["collision_energies"])
            rows.append({"molecule_id": mid, "spectrum_id": f"{mid}_s{j}", "ms2_mzs": q["mzs"][o],
                         "ms2_normalized_intensities": it / it.max(), "base_peak_intensity": float(it.max()),
                         "adduct": q["adduct"], "ionization_mode": "negative" if "neg" in str(q["ionmode"]).lower() else "positive",
                         "instrument_type": "timsTOF", "precursor_mz": float(q["precursor_mz"]),
                         "collision_energy_orig": ce,
                         "collision_energy_ev": np.array(sorted(abs(float(x)) for x in ce.split(","))),
                         "collision_energy_orig_units": "eV"})
        truth.append({"molecule_id": mid, "metric_key": mk, "smiles": s["smiles"].iloc[0], "group": C.CLEAN_GROUP,
                      "cls": 2, "n_spectra": k, "has_tims": True, "inchikey14": s["ik14"].iloc[0]})
    test = pd.DataFrame(rows)
    truth = pd.DataFrame(truth)
    _save(a.name, test, truth.drop(columns=["inchikey14"]), [], [],
          f"{len(truth)} clean structures from the public Enveda-180 release, not in train.parquet (lesson L27); "
          "no structure close to a test spectrum (L28). Practice only: never use the release in a submission.")

    # 5. the pack for Kaggle
    d = os.path.join(PACK, a.name)
    os.makedirs(d, exist_ok=True)
    test.to_parquet(os.path.join(d, "suite_test.parquet"), index=False)
    np.save(os.path.join(d, "library_exclude_rows.npy"), np.array([], dtype=np.int64))
    hold = pd.read_csv(os.path.join(PACK, "holdout_inchikey14.csv"))
    add = truth[["inchikey14", "metric_key"]]
    hold = pd.concat([hold, add[~add["inchikey14"].isin(hold["inchikey14"])]], ignore_index=True)
    hold.to_csv(os.path.join(PACK, "holdout_inchikey14.csv"), index=False)
    json.dump({"suite": a.name, "molecules": int(len(truth)), "spectra": int(len(test)),
               "adducts": test["adduct"].value_counts().to_dict()},
              open(os.path.join(d, "suite_info.json"), "w"), indent=1)
    print(f"{a.name}: {len(truth)} molecules, {len(test)} spectra; adducts {test['adduct'].value_counts().to_dict()}")


if __name__ == "__main__":
    main()
