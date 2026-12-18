"""REPLACED by src/valid/ (python -m valid.run). Kept only for the record. Do not use for decisions.

Phase 2, step 5: a simple library-search baseline, to test the practice chain end to end.

For each practice query spectrum: take library rows with the same adduct and a precursor within 10 ppm,
compute the cosine similarity of the peaks (0.01 Da bins, square-root intensities), and rank the
structures by their best cosine. The library is train.parquet minus library_exclude.npy of the draw.
Expected result: class 1 above 0; classes 2 and 3 exactly 0 (else the practice set leaks the answer).
Output: data/work/practice/draw{d}/sub_libsearch.csv
Run: /opt/anaconda3/envs/casmi/bin/python src/05_libsearch_baseline.py --draw 0
"""
import argparse
import os
import time

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy import sparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRAIN = os.path.join(ROOT, "data", "raw", "train.parquet")
KEYS = os.path.join(ROOT, "data", "work", "metric_keys.parquet")
PRACTICE = os.path.join(ROOT, "data", "work", "practice")
PPM = 10.0
BIN = 0.01
N_BINS = int(2500 / BIN)


def to_sparse(mzs_list, ints_list, precs):
    rows, cols, vals = [], [], []
    for i, (mz, it, p) in enumerate(zip(mzs_list, ints_list, precs)):
        mz = np.asarray(mz, float)
        it = np.asarray(it, float)
        keep = (mz <= p + 2.2) & (mz < 2500)  # same peak filter as the test (data lesson 4)
        mz, it = mz[keep], np.sqrt(np.maximum(it[keep], 0))
        if len(mz) == 0:
            continue
        b = np.round(mz / BIN).astype(np.int64)
        rows.append(np.full(len(b), i))
        cols.append(b)
        vals.append(it)
    m = sparse.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                          shape=(len(precs), N_BINS))
    m.sum_duplicates()
    norm = np.sqrt(np.asarray(m.multiply(m).sum(axis=1)).ravel())
    norm[norm == 0] = 1
    return sparse.diags(1 / norm) @ m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draw", type=int, default=0)
    a = ap.parse_args()
    t0 = time.time()
    ddir = os.path.join(PRACTICE, f"draw{a.draw}")
    q = pd.read_parquet(os.path.join(ddir, "test.parquet"))
    excl = np.load(os.path.join(ddir, "library_exclude.npy"))

    lib = pq.read_table(TRAIN, columns=["normalized_smiles", "adduct", "precursor_mz"]).to_pandas()
    lib["row_id"] = np.arange(len(lib))
    lib = lib.merge(pd.read_parquet(KEYS)[["normalized_smiles", "metric_key"]], on="normalized_smiles", how="left")
    lib = lib[~lib["row_id"].isin(excl)].sort_values(["adduct", "precursor_mz"]).reset_index(drop=True)
    print(f"library rows {len(lib):,}  ({time.time() - t0:.0f} s)", flush=True)

    # candidate library rows for each query
    groups = {ad: g for ad, g in lib.groupby("adduct")}
    pairs = []
    for qi, (ad, p) in enumerate(zip(q["adduct"], q["precursor_mz"])):
        g = groups.get(ad)
        if g is None:
            continue
        mz = g["precursor_mz"].to_numpy()
        lo, hi = np.searchsorted(mz, p * (1 - PPM * 1e-6)), np.searchsorted(mz, p * (1 + PPM * 1e-6))
        pairs.append(np.stack([np.full(hi - lo, qi), g["row_id"].to_numpy()[lo:hi]], axis=1))
    pairs = np.concatenate(pairs)
    cand_rows = np.unique(pairs[:, 1])
    print(f"query-candidate pairs {len(pairs):,}  library rows to read {len(cand_rows):,}", flush=True)

    spec = pq.read_table(TRAIN, columns=["ms2_mzs", "ms2_normalized_intensities", "precursor_mz"]).take(cand_rows)
    C = to_sparse(spec.column("ms2_mzs").to_pylist(), spec.column("ms2_normalized_intensities").to_pylist(),
                  spec.column("precursor_mz").to_numpy())
    Q = to_sparse(q["ms2_mzs"], q["ms2_normalized_intensities"], q["precursor_mz"].to_numpy())
    pos = np.searchsorted(cand_rows, pairs[:, 1])
    cos = np.asarray(Q[pairs[:, 0]].multiply(C[pos]).sum(axis=1)).ravel()
    print(f"cosines done ({time.time() - t0:.0f} s)", flush=True)

    key_of = lib.set_index("row_id")["metric_key"]
    smi_of = lib.set_index("row_id")["normalized_smiles"]
    df = pd.DataFrame({"molecule_id": q["molecule_id"].to_numpy()[pairs[:, 0]], "row_id": pairs[:, 1], "cos": cos})
    df["metric_key"] = key_of.reindex(df["row_id"]).to_numpy()
    df["smiles"] = smi_of.reindex(df["row_id"]).to_numpy()
    best = df.sort_values("cos", ascending=False).drop_duplicates(["molecule_id", "metric_key"])
    out = best.groupby("molecule_id").head(25).groupby("molecule_id")["smiles"].apply(";".join)
    sub = pd.DataFrame({"molecule_id": q["molecule_id"].unique()})
    sub["smiles"] = sub["molecule_id"].map(out).fillna("C")
    path = os.path.join(ddir, "sub_libsearch.csv")
    sub.to_csv(path, index=False)
    print(f"saved {path}  total {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
