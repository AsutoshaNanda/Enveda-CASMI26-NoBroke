"""E1 premise check (10 Dec 2026): does plant-family evidence (TIMA idea, LOTUS data) help to rank isomers?

Offline only. No Kaggle. Inputs:
  data/raw/train.parquet                                   (rows with ingest_lib == 'enveda-np-examples')
  data/external/lotus-260413/260413_frozen_metadata.csv.gz (LOTUS frozen 2026-04-13, Zenodo 19360665, CC-BY-4.0)

Questions:
  Q1. How many of the np-example molecules are in LOTUS?
  Q2. Do they sit in a few plant families (compared with random LOTUS molecules of the same count)?
  Q3. The key test. For each np-example molecule in LOTUS, take its LOTUS isomers (same formula, other
      InChIKey first block). These are known natural products, so the stack's "known NP" prior cannot
      split them. Rank the true molecule and its isomers by a leave-one-out family score:
          fam(m) = sum over the families f of m of share_LOO(f)
      share_LOO(f) = the share of the OTHER np-example molecules that occur in family f.
      Control A: random order. Control B: breadth only (the number of families of m), because a molecule
      seen in many families wins any sum by chance. E1 has real signal only if fam beats both controls.
      Also: fam_norm(m) = fam(m) / number of families of m (removes the breadth effect).

  /opt/anaconda3/bin/python -I src/tools/e1_premise_lotus.py
"""
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "data", "work", "e1_premise")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(0)

# 1. np-example molecules
t = pd.read_parquet(os.path.join(ROOT, "data/raw/train.parquet"),
                    columns=["ingest_lib", "inchikey14", "molecular_formula"])
np_ex = t[t.ingest_lib == "enveda-np-examples"].drop_duplicates("inchikey14")[["inchikey14", "molecular_formula"]]
del t
print(f"np-example molecules: {len(np_ex)}")

# 2. LOTUS pairs (structure, family)
cols = ["structure_inchikey", "structure_molecular_formula", "organism_taxonomy_02kingdom",
        "organism_taxonomy_06family", "organism_taxonomy_08genus"]
L = pd.read_csv(os.path.join(ROOT, "data/external/lotus-260413/260413_frozen_metadata.csv.gz"),
                usecols=cols, low_memory=False)
L["ik14"] = L.structure_inchikey.str[:14]
L = L.rename(columns={"structure_molecular_formula": "formula", "organism_taxonomy_06family": "family",
                      "organism_taxonomy_08genus": "genus", "organism_taxonomy_02kingdom": "kingdom"})
print(f"LOTUS rows: {len(L)}, structures: {L.ik14.nunique()}, families: {L.family.nunique()}")
fam_of = L.dropna(subset=["family"]).groupby("ik14").family.apply(lambda s: set(s)).to_dict()
formula_of = L.drop_duplicates("ik14").set_index("ik14").formula.to_dict()

# Q1
inl = np_ex[np_ex.inchikey14.isin(fam_of)]
q1 = {"np_examples": len(np_ex), "in_lotus_with_family": len(inl), "share": round(len(inl) / len(np_ex), 3)}
print("Q1", q1)


# Q2: family concentration vs random LOTUS molecules of the same count
def top_share(keys, k):
    cnt = {}
    for m in keys:
        for f in fam_of[m]:
            cnt[f] = cnt.get(f, 0) + 1
    top = sorted(cnt.items(), key=lambda x: -x[1])[:k]
    covered = {m for m in keys if fam_of[m] & {f for f, _ in top}}
    return len(covered) / len(keys), top


keys = list(inl.inchikey14)
q2 = {}
for k in (1, 3, 5, 10):
    s, top = top_share(keys, k)
    rand = []
    allk = np.array(list(fam_of))
    for _ in range(50):
        rand.append(top_share(list(rng.choice(allk, len(keys), replace=False)), k)[0])
    q2[f"top{k}"] = {"np_share": round(s, 3), "random_share_mean": round(float(np.mean(rand)), 3)}
_, top10 = top_share(keys, 10)
q2["top10_families"] = top10
print("Q2", json.dumps(q2, indent=1))

# Q3: isomer ranking with leave-one-out family share
by_formula = {}
for m, f in formula_of.items():
    if m in fam_of:
        by_formula.setdefault(f, []).append(m)
fam_cnt = {}
for m in keys:
    for f in fam_of[m]:
        fam_cnt[f] = fam_cnt.get(f, 0) + 1
n = len(keys)


def rank_of_true(scores, true_idx):
    """1-based rank of the true item; ties take the mean rank."""
    s = scores[true_idx]
    better = int(np.sum(scores > s))
    ties = int(np.sum(scores == s)) - 1
    return 1 + better + ties / 2


rows = []
for m in keys:
    form = formula_of.get(m)
    iso = [x for x in by_formula.get(form, []) if x != m]
    if not iso:
        continue
    cand = [m] + iso
    own = fam_of[m]
    # leave-one-out share: remove m's own contribution
    share = {f: (fam_cnt.get(f, 0) - (1 if f in own else 0)) / (n - 1) for f in set().union(*[fam_of[c] for c in cand])}
    fam = np.array([sum(share[f] for f in fam_of[c]) for c in cand])
    breadth = np.array([len(fam_of[c]) for c in cand], dtype=float)
    fam_norm = fam / breadth
    fam_max = np.array([max(share[f] for f in fam_of[c]) for c in cand])
    rows.append({"ik14": m, "n_cand": len(cand),
                 "r_fam": rank_of_true(fam, 0), "r_breadth": rank_of_true(breadth, 0),
                 "r_norm": rank_of_true(fam_norm, 0), "r_max": rank_of_true(fam_max, 0),
                 "r_random": (len(cand) + 1) / 2})
R = pd.DataFrame(rows)
R.to_csv(os.path.join(OUT, "isomer_ranks.csv"), index=False)


def summ(col):
    r = R[col]
    return {"MRR": round(float((1 / r).mean()), 3), "hit1": round(float((r <= 1).mean()), 3),
            "hit3": round(float((r <= 3).mean()), 3), "median_rank": float(r.median())}


q3 = {"molecules_with_isomers": len(R), "median_isomers": float(R.n_cand.median() - 1)}
for c in ["r_random", "r_breadth", "r_fam", "r_norm", "r_max"]:
    q3[c] = summ(c)
# expected MRR of a random order, exact: mean of H(n)/n
q3["r_random"]["MRR_exact"] = round(float(np.mean([sum(1 / k for k in range(1, c + 1)) / c for c in R.n_cand])), 3)
print("Q3", json.dumps(q3, indent=1))

# Q4: does the family signal add anything ON TOP OF breadth (a popularity stand-in)?
#     score = log(breadth) + w * fam_norm; w = 0 is breadth alone.
q4 = {}
for w in [0, 0.5, 1, 2, 4, 8, 16]:
    rr = []
    for m in keys:
        iso = [x for x in by_formula.get(formula_of.get(m), []) if x != m]
        if not iso:
            continue
        cand = [m] + iso
        own = fam_of[m]
        share = {f: (fam_cnt.get(f, 0) - (1 if f in own else 0)) / (n - 1) for f in set().union(*[fam_of[c] for c in cand])}
        b = np.array([len(fam_of[c]) for c in cand], dtype=float)
        fn = np.array([sum(share[f] for f in fam_of[c]) for c in cand]) / b
        rr.append(rank_of_true(np.log(b) + w * fn, 0))
    rr = np.array(rr)
    q4[f"w={w}"] = {"MRR": round(float((1 / rr).mean()), 3), "hit1": round(float((rr <= 1).mean()), 3)}
print("Q4", json.dumps(q4))

json.dump({"Q1": q1, "Q2": q2, "Q3": q3, "Q4": q4}, open(os.path.join(OUT, "summary.json"), "w"), indent=1, default=str)
print("wrote", os.path.join(OUT, "summary.json"))
sys.exit(0)
