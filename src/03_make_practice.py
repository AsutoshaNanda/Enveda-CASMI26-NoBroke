"""Phase 2, step 3: make practice test files that look like the hidden test.

For each of the 1,250 held-out structures (src/02) and each of 5 random draws:
  - draw the number of spectra from the visible test distribution (1 to 9, mean 3),
  - draw the spectra from the training rows of that structure with a test adduct
    (timsTOF rows first, as the hidden test is timsTOF only),
  - apply the test peak filter: remove peaks more than 2.2 Da above the precursor
    (the visible test has no peak above precursor + 2.185 Da),
  - give the molecule a class:
      class 1: the library keeps the other spectra of the structure, from other machines only;
      class 2: the library loses all spectra of the structure;
      class 3: as class 2, and the structure is also removed from the candidate lists.
Outputs, for each draw d, in data/work/practice/draw{d}/:
  test.parquet          same columns as data/raw/test.parquet
  truth.csv             molecule_id, metric_key, smiles, group, cls
  library_exclude.npy   row numbers of train.parquet to remove from the reference library
  candidate_exclude.csv metric keys to remove from all candidate sources (class 3)
Do not train any model on the held-out structures. Training must drop all their rows.
Run: /opt/anaconda3/envs/casmi/bin/python src/03_make_practice.py
"""
import os

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRAIN = os.path.join(ROOT, "data", "raw", "train.parquet")
TEST = os.path.join(ROOT, "data", "raw", "test.parquet")
KEYS = os.path.join(ROOT, "data", "work", "metric_keys.parquet")
HOLD = os.path.join(ROOT, "data", "work", "holdout_keys.csv")
OUT = os.path.join(ROOT, "data", "work", "practice")

N_DRAWS = 5
N_SEALED_DRAWS = 2  # final exam: new structures, never used for a decision
CLASS_MIX = {1: 0.28, 2: 0.20, 3: 0.52}  # first guess (thread 748524); Gate 2 adjusts it
PEAK_LIMIT_DA = 2.2
TEST_ADDUCTS = ["[M+H]+", "[M+NH4]+", "[M+Na]+", "[M+K]+", "[M-H2O+H]+", "[M-2H2O+H]+",
                "[M-H]-", "[M-H2O-H]-", "[M+CH2O2-H]-", "[M+Cl]-"]
TEST_COLS = ["molecule_id", "spectrum_id", "ms2_mzs", "ms2_normalized_intensities", "base_peak_intensity",
             "adduct", "ionization_mode", "instrument_type", "precursor_mz", "collision_energy_orig",
             "collision_energy_ev", "collision_energy_orig_units"]


def peak_filter(mzs, ints, prec):
    mzs = np.asarray(mzs, dtype=float)
    ints = np.asarray(ints, dtype=float)
    keep = mzs <= prec + PEAK_LIMIT_DA
    if keep.sum() == 0:
        return None, None
    i = ints[keep]
    return mzs[keep].tolist(), (i / i.max()).tolist()  # test intensities are scaled to the highest peak


def main():
    test = pd.read_parquet(TEST)
    n_spec_dist = test.groupby("molecule_id").size().value_counts(normalize=True).sort_index()
    adduct_share = test["adduct"].value_counts(normalize=True).to_dict()  # weight the draw toward the test mix
    hold = pd.read_csv(HOLD)
    held = set(hold["metric_key"])

    keys = pd.read_parquet(KEYS)[["normalized_smiles", "metric_key"]]
    smi = pq.read_table(TRAIN, columns=["normalized_smiles"]).to_pandas()
    smi["row_id"] = np.arange(len(smi))
    smi = smi.merge(keys, on="normalized_smiles", how="left")
    smi = smi[smi["metric_key"].isin(held)]
    print(f"held-out rows: {len(smi):,}")

    cols = ["ingest_lib", "instrument_type", "adduct", "ionization_mode", "precursor_mz", "ms2_mzs",
            "ms2_normalized_intensities", "base_peak_intensity", "collision_energy_ev",
            "collision_energy_orig", "collision_energy_orig_units"]
    rows = pq.read_table(TRAIN, columns=cols).take(smi["row_id"].to_numpy()).to_pandas()
    rows["row_id"] = smi["row_id"].to_numpy()
    rows["metric_key"] = smi["metric_key"].to_numpy()
    rows["is_tims"] = rows["instrument_type"].eq("timsTOF")
    rows["is_query_adduct"] = rows["adduct"].isin(TEST_ADDUCTS)
    by_key = dict(tuple(rows.groupby("metric_key")))

    os.makedirs(OUT, exist_ok=True)
    summary = []
    split = hold["split"] if "split" in hold.columns else pd.Series("dev", index=hold.index)
    dev, sealed = hold[split.eq("dev")].reset_index(drop=True), hold[split.eq("sealed")].reset_index(drop=True)
    plan = [(f"draw{d}", dev, 1000 + d) for d in range(N_DRAWS)] + \
           [(f"sealed{d}", sealed, 2000 + d) for d in range(N_SEALED_DRAWS)]
    for name, hs, seed in plan:
        rng = np.random.default_rng(seed)
        out_dir = os.path.join(OUT, name)
        os.makedirs(out_dir, exist_ok=True)
        test_rows, truth, lib_ex, cand_ex = [], [], [], []
        ids = rng.permutation(len(hs))
        for j, h in enumerate(hs.itertuples(index=False)):
            r = by_key[h.metric_key]
            q = r[r["is_query_adduct"]]
            if q["is_tims"].any():
                q = q[q["is_tims"]]  # query spectra come from the timsTOF machine when possible
            n = int(rng.choice(n_spec_dist.index.to_numpy(), p=n_spec_dist.to_numpy()))
            n = min(n, len(q))
            w = q["adduct"].map(lambda a: adduct_share.get(a, 0.0) + 0.002).to_numpy()
            pick = q.iloc[rng.choice(len(q), size=n, replace=False, p=w / w.sum())]

            # Class 1 needs other library spectra from another machine than ALL query spectra.
            other = r[~r["row_id"].isin(pick["row_id"]) & ~r["instrument_type"].isin(set(pick["instrument_type"]))]
            mix = dict(CLASS_MIX)
            if len(other) == 0:
                mix.pop(1)
            p = np.array(list(mix.values()))
            cls = int(rng.choice(list(mix.keys()), p=p / p.sum()))

            mol_id = ("s_" if name.startswith("sealed") else "p_") + f"{ids[j]:05d}"
            for k, s in enumerate(pick.itertuples(index=False)):
                mz, it = peak_filter(s.ms2_mzs, s.ms2_normalized_intensities, s.precursor_mz)
                if mz is None:
                    continue
                test_rows.append(dict(
                    molecule_id=mol_id, spectrum_id=f"{mol_id}_s{k}", ms2_mzs=mz, ms2_normalized_intensities=it,
                    base_peak_intensity=s.base_peak_intensity, adduct=s.adduct, ionization_mode=s.ionization_mode,
                    instrument_type=s.instrument_type, precursor_mz=s.precursor_mz,
                    collision_energy_orig=s.collision_energy_orig, collision_energy_ev=s.collision_energy_ev,
                    collision_energy_orig_units=s.collision_energy_orig_units))
            truth.append(dict(molecule_id=mol_id, metric_key=h.metric_key, smiles=h.smiles, group=h.group,
                              cls=cls, n_spectra=n, has_tims=bool(pick["is_tims"].any())))
            if cls == 1:
                keep = set(other["row_id"])
                lib_ex.extend(x for x in r["row_id"] if x not in keep)
            else:
                lib_ex.extend(r["row_id"].tolist())
                if cls == 3:
                    cand_ex.append(h.metric_key)

        tdf = pd.DataFrame(test_rows, columns=TEST_COLS)
        trd = pd.DataFrame(truth)
        trd = trd[trd["molecule_id"].isin(tdf["molecule_id"])]
        tdf.to_parquet(os.path.join(out_dir, "test.parquet"), index=False)
        trd.to_csv(os.path.join(out_dir, "truth.csv"), index=False)
        np.save(os.path.join(out_dir, "library_exclude.npy"), np.array(sorted(set(lib_ex)), dtype=np.int64))
        pd.DataFrame({"metric_key": cand_ex}).to_csv(os.path.join(out_dir, "candidate_exclude.csv"), index=False)
        summary.append(dict(draw=name, molecules=len(trd), spectra=len(tdf),
                            spectra_per_mol=round(len(tdf) / len(trd), 2),
                            share_MH=round(tdf["adduct"].eq("[M+H]+").mean(), 3),
                            share_MminusH=round(tdf["adduct"].eq("[M-H]-").mean(), 3),
                            share_tims=round(tdf["instrument_type"].eq("timsTOF").mean(), 3),
                            c1=(trd["cls"] == 1).sum(), c2=(trd["cls"] == 2).sum(), c3=(trd["cls"] == 3).sum(),
                            lib_rows_removed=len(set(lib_ex))))
    s = pd.DataFrame(summary)
    print(s.to_string(index=False))
    print("visible test: spectra/mol 3.03, [M+H]+ 0.791, [M-H]- 0.159, timsTOF 1.0")
    s.to_csv(os.path.join(OUT, "summary.csv"), index=False)


if __name__ == "__main__":
    main()
