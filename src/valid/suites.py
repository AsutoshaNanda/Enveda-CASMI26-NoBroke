"""Build the edge suites from draw0 (same molecules, 1 hard condition each), and the boards.

Each suite folder holds: test.parquet, truth.csv, library_exclude.npy, candidate_exclude.csv, suite.json.
Base draws (draw0..draw4) come from src/03_make_practice.py.
"""
import json
import os

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from . import config as C


def suite_dir(name):
    return os.path.join(C.PRACTICE, name)


def load_suite(name):
    d = suite_dir(name)
    return {
        "test": pd.read_parquet(os.path.join(d, "test.parquet")),
        "truth": pd.read_csv(os.path.join(d, "truth.csv")),
        "library_exclude": np.load(os.path.join(d, "library_exclude.npy")),
        "candidate_exclude": pd.read_csv(os.path.join(d, "candidate_exclude.csv"))["metric_key"].tolist(),
        "dir": d,
    }


def _save(name, test, truth, lib_ex, cand_ex, note):
    d = suite_dir(name)
    os.makedirs(d, exist_ok=True)
    truth = truth[truth["molecule_id"].isin(test["molecule_id"])]
    test.to_parquet(os.path.join(d, "test.parquet"), index=False)
    truth.to_csv(os.path.join(d, "truth.csv"), index=False)
    np.save(os.path.join(d, "library_exclude.npy"), np.array(sorted(set(lib_ex)), dtype=np.int64))
    pd.DataFrame({"metric_key": list(cand_ex)}).to_csv(os.path.join(d, "candidate_exclude.csv"), index=False)
    with open(os.path.join(d, "suite.json"), "w") as f:
        json.dump({"name": name, "basis": "draw0" if name.startswith("edge_") else name, "note": note, "molecules": int(len(truth)),
                   "spectra": int(len(test))}, f, indent=1)
    print(f"  {name}: {len(truth):,} molecules, {len(test):,} spectra", flush=True)


def _renorm(it):
    it = np.asarray(it, float)
    return (it / it.max()).tolist()


def _held_rows():
    """train.parquet row numbers for each held-out metric key."""
    keys = pd.read_parquet(C.KEYS, columns=["normalized_smiles", "metric_key"])
    held = set(pd.read_csv(C.HOLD)["metric_key"])
    s = pq.read_table(C.TRAIN, columns=["normalized_smiles"]).to_pandas()
    s["row_id"] = np.arange(len(s))
    s = s.merge(keys, on="normalized_smiles", how="left")
    s = s[s["metric_key"].isin(held)]
    return s.groupby("metric_key")["row_id"].apply(list).to_dict()


def build_edges(overwrite=False):
    base = load_suite("draw0")
    test, truth = base["test"], base["truth"]
    rng = np.random.default_rng(2026)
    todo = [n for n in C.EDGE_SUITES if overwrite or not os.path.exists(os.path.join(suite_dir(n), "suite.json"))]
    if not todo:
        return
    print("building edge suites from draw0:", flush=True)
    rows_of = _held_rows() if any(n.startswith("edge_absent") for n in todo) else None

    for name in todo:
        t = test.copy()
        tr = truth.copy()
        lib_ex, cand_ex = base["library_exclude"].tolist(), list(base["candidate_exclude"])
        if name == "edge_noise":
            mzs, its = [], []
            for mz, it, p in zip(t["ms2_mzs"], t["ms2_normalized_intensities"], t["precursor_mz"]):
                k = max(1, int(np.ceil(0.2 * len(mz))))
                nm = rng.uniform(50.0, p, size=k)
                ni = rng.uniform(0.001, 0.02, size=k)
                m2 = np.concatenate([mz, nm])
                i2 = np.concatenate([it, ni])
                o = np.argsort(m2)
                mzs.append(m2[o].tolist())
                its.append(_renorm(i2[o]))
            t["ms2_mzs"], t["ms2_normalized_intensities"] = mzs, its
        elif name == "edge_dropout":
            mzs, its = [], []
            for mz, it in zip(t["ms2_mzs"], t["ms2_normalized_intensities"]):
                mz, it = np.asarray(mz), np.asarray(it)
                drop = (it < 0.05) & (rng.random(len(it)) < 0.30)
                if (~drop).sum() < 3:
                    drop[:] = False
                mzs.append(mz[~drop].tolist())
                its.append(_renorm(it[~drop]))
            t["ms2_mzs"], t["ms2_normalized_intensities"] = mzs, its
        elif name == "edge_shift":
            shift = {m: -1.5 + rng.normal(0, 1.5) for m in t["molecule_id"].unique()}
            f = t["molecule_id"].map(lambda m: 1 + shift[m] * 1e-6)
            t["precursor_mz"] = t["precursor_mz"] * f
            t["ms2_mzs"] = [(np.asarray(mz) * ff).tolist() for mz, ff in zip(t["ms2_mzs"], f)]
        elif name == "edge_single":
            t = t.sample(frac=1.0, random_state=int(rng.integers(1e9))).drop_duplicates("molecule_id")
        elif name == "edge_neg":
            t = t[t["ionization_mode"].eq("negative")]
        elif name in ("edge_absent2", "edge_absent3"):
            cls = 2 if name == "edge_absent2" else 3
            tr["cls"] = cls
            lib_ex = [r for k in tr["metric_key"] for r in rows_of.get(k, [])]
            cand_ex = tr["metric_key"].tolist() if cls == 3 else []
        tr["n_spectra"] = tr["molecule_id"].map(t.groupby("molecule_id").size()).fillna(0).astype(int)
        _save(name, t.reset_index(drop=True), tr, lib_ex, cand_ex, C.EDGE_SUITES[name])


MAX_MOLECULE_WEIGHT = 0.01


def molecule_weights(df):
    """Weights that give the target group mix AND the target class mix (raking: iterative
    proportional fitting). A tiny cell (for example 2 class 1 molecules of group B) does not get
    a huge weight. No molecule gets more than 1% of the total. Lessons L10 and L11.
    df needs the columns group and cls. With a rare_only column (clean suites, lesson L35), it also gives the
    rare-adduct-only molecules the test share C.RARE_ONLY_W."""
    w = np.ones(len(df))
    g, c = df["group"].to_numpy(), df["cls"].to_numpy()
    dims = [(g, C.GROUP_W), (c, C.CLASS_W)]
    if "rare_only" in df.columns:
        r = df["rare_only"]
        assert r.notna().all(), "rare_only must be set for every molecule (do not mix clean and draw suites)"
        dims.append((r.to_numpy().astype(bool), {True: C.RARE_ONLY_W, False: 1 - C.RARE_ONLY_W}))
    for _ in range(100):
        for col, target in dims:
            for k, t in target.items():
                m = col == k
                if m.any():
                    w[m] *= t / (w[m].sum() / w.sum())
        w = np.minimum(w / w.sum(), MAX_MOLECULE_WEIGHT)
    return pd.Series(w / w.sum(), index=df.index)


def build_slow(overwrite=False):
    """slow0 / slow1: 400 molecules of draw0 / draw1. Same spectra, classes and exclusions as the parent."""
    for name, parent in C.SLOW_SUITES.items():
        if os.path.exists(os.path.join(suite_dir(name), "suite.json")) and not overwrite:
            continue
        p = load_suite(parent)
        rng = np.random.default_rng(300 + int(parent.replace("draw", "")))
        w = molecule_weights(p["truth"]).to_numpy()
        keep = set(rng.choice(p["truth"]["molecule_id"].to_numpy(), size=C.SLOW_N, replace=False, p=w))
        test = p["test"][p["test"]["molecule_id"].isin(keep)].reset_index(drop=True)
        tr = p["truth"][p["truth"]["molecule_id"].isin(keep)]
        _save(name, test, tr, p["library_exclude"].tolist(), p["candidate_exclude"],
              f"{C.SLOW_N} molecules of {parent}, picked with the board weights (for slow methods)")


def rare_only(test):
    """Lesson L35: True for a molecule with no [M+H]+ and no [M-H]- spectrum (index: molecule_id)."""
    main = set(C.MAIN_ADDUCTS)
    return test.groupby("molecule_id")["adduct"].apply(lambda x: not set(x) & main)


def rakes_rare(name):
    return name.startswith(C.RARE_ONLY_RAKE_PREFIXES)


def _sample_board(truth, n, rng):
    """Draw with repeats, with the raking weights, so that each board has the target mix."""
    w = molecule_weights(truth).to_numpy()
    return rng.choice(truth["molecule_id"].to_numpy(), size=n, replace=True, p=w).tolist()


def boards_for(name, overwrite=False):
    """Fixed boards of a suite. Edge suites of draw0 reuse the boards of draw0 (paired)."""
    path = os.path.join(suite_dir(name), "boards.json")
    if os.path.exists(path) and not overwrite:
        with open(path) as f:
            return json.load(f)
    s = load_suite(name)
    truth = s["truth"]
    if rakes_rare(name):
        truth = truth.assign(rare_only=truth["molecule_id"].map(rare_only(s["test"])).astype(bool))
    if name.startswith("edge_"):
        b0 = boards_for("draw0")
        ids = set(truth["molecule_id"])
        b = {k: [[m for m in board if m in ids] for board in v] for k, v in b0.items()}
    else:
        sealed = name.startswith("sealed")
        slow = name.startswith("slow")
        clean = name.startswith("clean")
        idx = int(name.replace("sealed", "").replace("draw", "").replace("slow", "").replace("clean", ""))
        rng = np.random.default_rng(C.BOARD_SEED + (100 if sealed else 0) + (200 if slow else 0) + (300 if clean else 0) + idx)
        n_priv, n_pub = C.SEALED_BOARD if sealed else (C.N_PRIVATE, C.N_PUBLIC)
        b = {"private": [_sample_board(truth, n_priv, rng) for _ in range(C.N_BOARDS)],
             "public": [_sample_board(truth, n_pub, rng) for _ in range(C.N_BOARDS)]}
    with open(path, "w") as f:
        json.dump(b, f)
    return b
