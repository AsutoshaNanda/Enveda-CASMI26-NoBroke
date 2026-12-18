"""Local methods. Each method has the same contract:

    fn(suite: dict, out_csv: str, **params) -> None

suite is valid.suites.load_suite(name): test spectra, library_exclude (train.parquet rows that the method
must not use as references), candidate_exclude (metric keys that must not be a candidate).
The method writes a submission file: molecule_id, smiles (1 to 25 guesses, separated by ';').
A method must never read truth.csv.
"""
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy import sparse

from . import config as C

BIN = 0.01
N_BINS = int(2500 / BIN)
_LIB = None


def _library():
    global _LIB
    if _LIB is None:
        lib = pq.read_table(C.TRAIN, columns=["normalized_smiles", "adduct", "precursor_mz"]).to_pandas()
        lib["row_id"] = np.arange(len(lib))
        lib = lib.merge(pd.read_parquet(C.KEYS, columns=["normalized_smiles", "metric_key"]),
                        on="normalized_smiles", how="left")
        _LIB = lib.sort_values(["adduct", "precursor_mz"]).reset_index(drop=True)
    return _LIB


def _to_sparse(mzs_list, ints_list, precs):
    rows, cols, vals = [], [], []
    for i, (mz, it, p) in enumerate(zip(mzs_list, ints_list, precs)):
        mz, it = np.asarray(mz, float), np.asarray(it, float)
        keep = (mz <= p + C.PEAK_LIMIT_DA) & (mz < 2500)
        if keep.sum() == 0:
            continue
        rows.append(np.full(keep.sum(), i))
        cols.append(np.round(mz[keep] / BIN).astype(np.int64))
        vals.append(np.sqrt(np.maximum(it[keep], 0)))
    m = sparse.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                          shape=(len(precs), N_BINS))
    m.sum_duplicates()
    norm = np.sqrt(np.asarray(m.multiply(m).sum(axis=1)).ravel())
    norm[norm == 0] = 1
    return sparse.diags(1 / norm) @ m


def libsearch(suite, out_csv, ppm=10.0):
    """Cosine library search: same adduct, precursor within ppm, rank structures by the best cosine."""
    q = suite["test"]
    lib = _library()
    lib = lib[~lib["row_id"].isin(set(suite["library_exclude"].tolist()))]
    lib = lib[~lib["metric_key"].isin(set(suite["candidate_exclude"]))]
    groups = {ad: (g["precursor_mz"].to_numpy(), g["row_id"].to_numpy()) for ad, g in lib.groupby("adduct")}
    pairs = []
    for qi, (ad, p) in enumerate(zip(q["adduct"], q["precursor_mz"])):
        if ad not in groups:
            continue
        mz, rid = groups[ad]
        lo, hi = np.searchsorted(mz, p * (1 - ppm * 1e-6)), np.searchsorted(mz, p * (1 + ppm * 1e-6))
        if hi > lo:
            pairs.append(np.stack([np.full(hi - lo, qi), rid[lo:hi]], axis=1))
    sub = pd.DataFrame({"molecule_id": q["molecule_id"].unique()})
    if not pairs:
        sub["smiles"] = "C"
        sub.to_csv(out_csv, index=False)
        return
    pairs = np.concatenate(pairs)
    cand = np.unique(pairs[:, 1])
    spec = pq.read_table(C.TRAIN, columns=["ms2_mzs", "ms2_normalized_intensities", "precursor_mz"]).take(cand)
    Cm = _to_sparse(spec.column("ms2_mzs").to_pylist(), spec.column("ms2_normalized_intensities").to_pylist(),
                    spec.column("precursor_mz").to_numpy())
    Qm = _to_sparse(q["ms2_mzs"], q["ms2_normalized_intensities"], q["precursor_mz"].to_numpy())
    cos = np.asarray(Qm[pairs[:, 0]].multiply(Cm[np.searchsorted(cand, pairs[:, 1])]).sum(axis=1)).ravel()
    li = lib.set_index("row_id")
    df = pd.DataFrame({"molecule_id": q["molecule_id"].to_numpy()[pairs[:, 0]], "cos": cos,
                       "metric_key": li["metric_key"].reindex(pairs[:, 1]).to_numpy(),
                       "smiles": li["normalized_smiles"].reindex(pairs[:, 1]).to_numpy()})
    best = df.sort_values("cos", ascending=False).drop_duplicates(["molecule_id", "metric_key"])
    lists = best.groupby("molecule_id").head(25).groupby("molecule_id")["smiles"].apply(";".join)
    sub["smiles"] = sub["molecule_id"].map(lists).fillna("C")
    sub.to_csv(out_csv, index=False)
