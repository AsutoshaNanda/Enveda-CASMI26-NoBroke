"""Scoring, slices, class-mix robustness, leak checks and the submission format check."""
import os

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from . import config as C
from .keys import metric_key
from .suites import boards_for, load_suite, rakes_rare, rare_only

# ------------------------------------------------------------------ format check


def check_format(sub, expected_ids, strict_25=False):
    """Check a submission. Returns (errors, warnings, stats). Errors block a Kaggle submission."""
    errors, warns = [], []
    if list(sub.columns) != ["molecule_id", "smiles"]:
        errors.append(f"columns must be ['molecule_id', 'smiles'], found {list(sub.columns)}")
        return errors, warns, {}
    ids = sub["molecule_id"].astype(str)
    if ids.duplicated().any():
        errors.append(f"{ids.duplicated().sum()} duplicate molecule_id rows")
    missing = set(expected_ids) - set(ids)
    extra = set(ids) - set(expected_ids)
    if missing:
        errors.append(f"{len(missing)} molecule_id missing, for example {sorted(missing)[:3]}")
    if extra:
        errors.append(f"{len(extra)} unknown molecule_id, for example {sorted(extra)[:3]}")
    lists = sub["smiles"].fillna("").astype(str).str.split(";")
    n = lists.apply(lambda x: len([g for g in x if g]))
    empty_entries = lists.apply(lambda x: sum(1 for g in x if not g.strip()))
    if (n == 0).any():
        errors.append(f"{(n == 0).sum()} molecules have no guess")
    if (n > 25).any():
        errors.append(f"{(n > 25).sum()} molecules have more than 25 guesses")
    if empty_entries.sum():
        warns.append(f"{int(empty_entries.sum())} empty entries between ';'")
    if strict_25 and (n < 25).any():
        warns.append(f"{(n < 25).sum()} molecules have fewer than 25 guesses (free slots are lost)")
    flat = [g for x in lists for g in x if g]
    bad = sum(1 for g in set(flat) if metric_key(g) is None)
    if bad:
        warns.append(f"{bad} guesses are not valid SMILES (they count as wrong)")
    dup = lists.apply(lambda x: len([g for g in x if g]) - len({metric_key(g) for g in x if g}))
    if dup.sum():
        warns.append(f"{int(dup.sum())} guesses repeat a metric key already in the same list (lost slots)")
    stats = {"rows": int(len(sub)), "mean_guesses": round(float(n.mean()), 2),
             "invalid_smiles": int(bad), "repeated_keys": int(dup.sum())}
    return errors, warns, stats


def check_kaggle_file(path):
    """Format check against the real visible test (use before each Kaggle submission)."""
    test = pd.read_parquet(C.TEST, columns=["molecule_id"])
    return check_format(pd.read_csv(path), test["molecule_id"].unique().tolist(), strict_25=True)

# ------------------------------------------------------------------ scores


def molecule_rr(sub, truth):
    """Reciprocal rank of the true structure for each molecule (0 if not in the first 25)."""
    s = dict(zip(sub["molecule_id"].astype(str), sub["smiles"].fillna("").astype(str)))
    out = {}
    for mid, key in zip(truth["molecule_id"], truth["metric_key"]):
        out[mid] = 0.0
        for rank, g in enumerate([g for g in s.get(mid, "").split(";") if g][:25], start=1):
            if metric_key(g) == key:
                out[mid] = 1.0 / rank
                break
    return pd.Series(out, name="rr")


def board_scores(rr, boards):
    # boards can repeat a molecule (draws with repeats); reindex keeps the repeats
    # a molecule left out of the score (outside-library leak) is NaN after reindex: drop it, never count it as 0
    return np.array([rr.reindex(b).dropna().to_numpy().mean() for b in boards])


def mix_score(rr, truth, class_w):
    """Expected hidden-test score for a class mix and the group weights (no sampling noise)."""
    t = truth.set_index("molecule_id").loc[rr.index]
    total, wsum = 0.0, 0.0
    for g, gw in C.GROUP_W.items():
        for c, cw in class_w.items():
            m = (t["group"] == g) & (t["cls"] == c)
            if m.sum():
                total += gw * cw * rr[m.to_numpy()].mean()
                wsum += gw * cw
    return total / wsum if wsum else float("nan")

# ------------------------------------------------------------------ slices

_FEATURES = None


def molecule_features(suite):
    """Properties of each molecule, for slices. Built from the suite files and train.parquet."""
    global _FEATURES
    s = load_suite(suite)
    test, truth = s["test"], s["truth"]
    if _FEATURES is None:
        hold = pd.read_csv(C.HOLD)[["metric_key", "neutral_mass", "np_score"]]
        k = pd.read_parquet(C.KEYS, columns=["normalized_smiles", "metric_key"])
        f = pq.read_table(C.TRAIN, columns=["normalized_smiles", "molecular_formula"]).to_pandas().drop_duplicates()
        f = f.merge(k, on="normalized_smiles").drop_duplicates("metric_key")
        dens = f.groupby("molecular_formula")["metric_key"].nunique().rename("isomers")
        f = f.merge(dens, on="molecular_formula")[["metric_key", "isomers"]]
        _FEATURES = hold.merge(f, on="metric_key", how="left")
    g = test.groupby("molecule_id")
    feat = pd.DataFrame({
        "n_spectra": g.size(),
        "has_pos": g["ionization_mode"].apply(lambda x: (x == "positive").any()),
        "has_neg": g["ionization_mode"].apply(lambda x: (x == "negative").any()),
        "rare_adduct": g["adduct"].apply(lambda x: (~x.isin(["[M+H]+", "[M-H]-"])).any()),
        "median_peaks": g["ms2_mzs"].apply(lambda x: float(np.median([len(v) for v in x]))),
        "tims": g["instrument_type"].apply(lambda x: (x == "timsTOF").all()),
    })
    feat["rare_adduct_only"] = rare_only(test)
    feat = truth.set_index("molecule_id")[["metric_key", "group", "cls"]].join(feat)
    feat = feat.reset_index().merge(_FEATURES, on="metric_key", how="left").set_index("molecule_id")
    if rakes_rare(suite):  # the board weights use this column (lesson L35)
        feat["rare_only"] = feat["rare_adduct_only"].astype(bool)
    return feat


SLICES = {
    "class 1 (library match possible)": lambda f: f["cls"] == 1,
    "class 2 (database only)": lambda f: f["cls"] == 2,
    "class 3 (no database)": lambda f: f["cls"] == 3,
    "group A (timsTOF natural products)": lambda f: f["group"] == "A_np_examples",
    "group B (enveda-180)": lambda f: f["group"] == "B_enveda180",
    "group C (other libraries)": lambda f: f["group"] == "C_other_np",
    "1 spectrum only": lambda f: f["n_spectra"] == 1,
    "4 or more spectra": lambda f: f["n_spectra"] >= 4,
    "positive mode only": lambda f: f["has_pos"] & ~f["has_neg"],
    "negative mode only": lambda f: ~f["has_pos"] & f["has_neg"],
    "both modes": lambda f: f["has_pos"] & f["has_neg"],
    "rare adduct present": lambda f: f["rare_adduct"],
    "rare adduct only (no [M+H]+ or [M-H]-)": lambda f: f["rare_adduct_only"],
    "mass below 250 Da": lambda f: f["neutral_mass"] < 250,
    "mass 250 to 500 Da": lambda f: f["neutral_mass"].between(250, 500),
    "mass 500 to 800 Da": lambda f: f["neutral_mass"].between(500, 800, inclusive="right"),
    "mass above 800 Da": lambda f: f["neutral_mass"] > 800,
    "10 peaks or fewer (median)": lambda f: f["median_peaks"] <= 10,
    "many isomers (20+ with the same formula)": lambda f: f["isomers"] >= 20,
    "few isomers (1 to 3)": lambda f: f["isomers"] <= 3,
    "not timsTOF query": lambda f: ~f["tims"],
}


def slice_table(rr, feat, rr_base=None):
    rows = []
    for name, fn in SLICES.items():
        m = fn(feat.loc[rr.index]).fillna(False).to_numpy(dtype=bool)
        n = int(m.sum())
        if n == 0:
            continue
        r = {"slice": name, "molecules": n, "score": round(float(rr[m].mean()), 4)}
        if rr_base is not None:
            b = rr_base.reindex(rr.index).fillna(0)
            r["base"] = round(float(b[m].mean()), 4)
            r["gain"] = round(r["score"] - r["base"], 4)
        r["small"] = n < C.SLICE_MIN_MOLECULES
        rows.append(r)
    return pd.DataFrame(rows)

# ------------------------------------------------------------------ leak checks


def leak_checks(suite):
    """Return a list of (check, passed, detail). A failed check makes every score of the suite invalid."""
    s = load_suite(suite)
    truth, test, lib_ex = s["truth"], s["test"], set(s["library_exclude"].tolist())
    held = set(pd.read_csv(C.HOLD)["metric_key"])
    if suite.startswith("clean"):
        # clean suites (L27, L29): the truths come from outside train.parquet, so check 1 is "no truth is a
        # training structure" (fixed 30 Nov: before, the clean tier failed here and was scored outside valid.run)
        train_keys = set(pd.read_parquet(C.KEYS, columns=["metric_key"])["metric_key"])
        n_in = int(truth["metric_key"].isin(train_keys).sum())
        out = [("no truth is a training structure (clean suite)", n_in == 0, f"{n_in} in train")]
    else:
        out = [("all truths are held-out structures", truth["metric_key"].isin(held).all(), "")]
    hold = pd.read_csv(C.HOLD)
    if "split" in hold.columns:
        own = "sealed" if suite.startswith("sealed") else "dev"
        other = set(hold.loc[hold["split"] != own, "metric_key"])
        n = int(truth["metric_key"].isin(other).sum())
        out.append((f"no structure of the other split ({'dev' if own == 'sealed' else 'sealed'}) is in this suite",
                    n == 0, f"{n} molecules"))

    keys = pd.read_parquet(C.KEYS, columns=["normalized_smiles", "metric_key"])
    sm = pq.read_table(C.TRAIN, columns=["normalized_smiles", "instrument_type"]).to_pandas()
    sm["row_id"] = np.arange(len(sm))
    sm = sm.merge(keys, on="normalized_smiles", how="left")
    sm = sm[sm["metric_key"].isin(set(truth["metric_key"]))]
    left = sm[~sm["row_id"].isin(lib_ex)]
    cls_of = dict(zip(truth["metric_key"], truth["cls"]))
    bad23 = left[left["metric_key"].map(cls_of).isin([2, 3])]
    out.append(("class 2 and 3: no library spectrum of the truth is left", len(bad23) == 0,
                f"{len(bad23)} rows left"))
    q_inst = test.groupby("molecule_id")["instrument_type"].apply(set)
    inst_of = dict(zip(truth["metric_key"], truth["molecule_id"].map(q_inst)))
    l1 = left[left["metric_key"].map(cls_of) == 1]
    same = sum(i in inst_of.get(k, set()) for i, k in zip(l1["instrument_type"], l1["metric_key"]))
    out.append(("class 1: the library keeps only spectra from another machine", same == 0, f"{same} rows"))
    cand = set(s["candidate_exclude"])
    c3 = set(truth.loc[truth["cls"] == 3, "metric_key"])
    out.append(("class 3: the truth is removed from the candidates", c3 <= cand, f"{len(c3 - cand)} missing"))
    for path, sep, col in C.TRAINING_MANIFESTS:
        if os.path.exists(path):
            k = pd.read_csv(path, sep=sep, usecols=[col])[col]
            n = int(k.isin(held).sum())
            out.append((f"training file has no held-out structure: {os.path.relpath(path, C.ROOT)}", n == 0,
                        f"{n} rows"))
    return out


def board_weights(feat):
    """The weight of each molecule, the same as on the boards (raking weights, see suites)."""
    from .suites import molecule_weights
    return molecule_weights(feat)


def cluster_bootstrap(diff, feat, rounds=None, seed=11):
    """Resample STRUCTURES (not boards): the same structure is in all 5 draws, so it is 1 unit.
    Returns the weighted mean gain, its 90% interval, P(gain > 0) and the noise (1 standard deviation)."""
    rounds = rounds or C.ACCEPT["bootstrap_rounds"]
    f = feat.loc[diff.index]
    w = board_weights(f)
    g = pd.DataFrame({"k": f["metric_key"].to_numpy(), "wd": (w * diff).to_numpy(), "w": w.to_numpy()})
    agg = g.groupby("k")[["wd", "w"]].sum()
    wd, ww = agg["wd"].to_numpy(), agg["w"].to_numpy()
    rng = np.random.default_rng(seed)
    n = len(agg)
    counts = rng.multinomial(n, np.full(n, 1 / n), size=rounds)
    stats = (counts @ wd) / (counts @ ww)
    return {"gain": float(wd.sum() / ww.sum()), "ci90": [float(np.quantile(stats, 0.05)), float(np.quantile(stats, 0.95))],
            "p_positive": float((stats > 0).mean()), "noise_sd": float(stats.std()), "structures": int(n)}
