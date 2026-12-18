"""Q12 step 1 scoring: rank of the answer in the PubChem channel list (depth 100) for each rare-adduct variant.

  /opt/anaconda3/envs/casmi/bin/python src/q12/score_pcdiag.py
Reads data/work/runs/q12diag/pc_v*.json (Kaggle run itsasup/casmi-q12-pcdiag) and the clean0 truth on this
computer. Writes logs/validation/q12_pcdiag_clean0.csv (one row per molecule and variant).
"""
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))
from valid.keys import metric_key, save_cache  # noqa: E402

RUN = os.path.join(ROOT, "data", "work", "runs", "q12diag")
CHAMP = os.path.join(ROOT, "data", "work", "runs", "p512icegl", "clean0_raw", "diag", "pc_lists.json")


def rank_of(smiles, key):
    for i, s in enumerate(smiles, 1):
        if metric_key(s) == key:
            return i
    return np.nan


def main():
    truth = pd.read_csv(os.path.join(ROOT, "data", "work", "practice", "clean0", "truth.csv"))
    tk = dict(zip(truth.molecule_id, truth.metric_key))
    test = pd.read_parquet(os.path.join(ROOT, "data", "work", "practice", "clean0", "test.parquet"),
                           columns=["molecule_id", "adduct"])
    main_adduct = test.groupby("molecule_id").adduct.agg(lambda s: "+".join(sorted(set(s))))
    champ = json.load(open(CHAMP))
    rows = []
    for v in ["v0", "v1", "v2", "v3"]:
        f = os.path.join(RUN, f"pc_{v}.json")
        if not os.path.exists(f):
            print("missing", f)
            continue
        res = json.load(open(f))
        for m, p in res.items():
            rows.append(dict(variant=v, molecule_id=m, adducts=main_adduct[m], rank=rank_of(p["pc"], tk[m]),
                             champ_rank25=rank_of(champ[m]["pc"], tk[m]), n=len(p["pc"])))
    save_cache()
    d = pd.DataFrame(rows)
    os.makedirs(os.path.join(ROOT, "logs", "validation"), exist_ok=True)
    d.to_csv(os.path.join(ROOT, "logs", "validation", "q12_pcdiag_clean0.csv"), index=False)
    rare = d[~d.adducts.str.contains(r"\[M\+H\]\+|\[M-H\]-", regex=True)]
    ctrl = d[d.adducts.str.contains(r"\[M\+H\]\+|\[M-H\]-", regex=True)]
    if len(ctrl):
        same = (ctrl["rank"].fillna(-1).clip(upper=26) == ctrl["champ_rank25"].fillna(-1)).mean()
        print(f"controls (v0, [M+H]+ molecules): same top-25 rank as the champion run for {same:.0%}")
    v0 = rare[rare.variant == "v0"]
    print(f"v0 rare-only: rank equal to the champion run for "
          f"{(v0['rank'].clip(upper=26).fillna(-1) == v0['champ_rank25'].fillna(-1)).mean():.0%} (expect 100%)")

    def summ(x):
        r = x["rank"]
        return pd.Series(dict(n=len(x), top1=(r <= 1).sum(), top5=(r <= 5).sum(), top25=(r <= 25).sum(),
                              top100=(r <= 100).sum(), mrr25=float(np.where(r <= 25, 1.0 / r, 0.0).mean())))
    print("\nRare-adduct-only molecules of clean0, answer rank in the PubChem list:")
    print(rare.groupby("variant").apply(summ).to_string())
    print("\nBy adduct group:")
    print(rare.groupby(["adducts", "variant"]).apply(summ).to_string())


if __name__ == "__main__":
    main()
