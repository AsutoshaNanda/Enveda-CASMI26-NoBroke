"""REPLACED by src/valid/ (python -m valid.run). Kept only for the record. Do not use for decisions.

Phase 2, step 4: score a practice submission on simulated private and public boards.

A board is a random sample of practice molecules that looks like the hidden test:
  - group weights  A 0.60 (timsTOF natural products), B 0.25 (enveda-180), C 0.15 (other libraries)
  - class mix      1: 0.28, 2: 0.20, 3: 0.52 (first guess; Gate 2 adjusts it)
  - private-like boards: 275 molecules; public-like boards: 125 molecules; 20 of each per draw.
The boards are fixed (seeded) and saved, so a base and a change always use the same boards.

Score: MRR@25 on the official metric key (stereo removed, canonical tautomer, InChIKey first 14).

Use from Python:
    from score import load_truth, molecule_rr, board_report, compare
Use from the shell:
    python src/04_score.py --draw 0 SUBMISSION.csv [--base BASE.csv]
Rule to accept a change (plan, section 2): mean gain > 0, wins on >= 15 of 20 private boards,
no class loses more than 0.01, truth-absent test does not fall.
"""
import argparse
import json
import os
from functools import lru_cache

import numpy as np
import pandas as pd
from rdkit import Chem, RDLogger
from rdkit.Chem.MolStandardize import rdMolStandardize

RDLogger.DisableLog("rdApp.*")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRACTICE = os.path.join(ROOT, "data", "work", "practice")
BOARDS = os.path.join(PRACTICE, "boards.json")

GROUP_W = {"A_np_examples": 0.60, "B_enveda180": 0.25, "C_other_np": 0.15}
CLASS_W = {1: 0.28, 2: 0.20, 3: 0.52}
N_PRIVATE, N_PUBLIC, N_BOARDS = 275, 125, 20
_ENUM = rdMolStandardize.TautomerEnumerator()


@lru_cache(maxsize=2_000_000)
def metric_key(smiles):
    try:
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            return None
        Chem.RemoveStereochemistry(mol)
        return Chem.MolToInchiKey(_ENUM.Canonicalize(mol))[:14]
    except Exception:
        return None


def load_truth(draw):
    return pd.read_csv(os.path.join(PRACTICE, f"draw{draw}", "truth.csv"))


def _sample_board(truth, n, rng):
    cell = truth.groupby(["group", "cls"])["molecule_id"].transform("size")
    w = truth["group"].map(GROUP_W) * truth["cls"].map(CLASS_W) / cell
    return rng.choice(truth["molecule_id"].to_numpy(), size=n, replace=False, p=(w / w.sum()).to_numpy()).tolist()


def make_boards(n_draws=5, seed=7):
    rng = np.random.default_rng(seed)
    boards = {}
    for d in range(n_draws):
        t = load_truth(d)
        boards[str(d)] = {"private": [_sample_board(t, N_PRIVATE, rng) for _ in range(N_BOARDS)],
                          "public": [_sample_board(t, N_PUBLIC, rng) for _ in range(N_BOARDS)]}
    with open(BOARDS, "w") as f:
        json.dump(boards, f)
    return boards


def get_boards():
    if not os.path.exists(BOARDS):
        return make_boards()
    with open(BOARDS) as f:
        return json.load(f)


def molecule_rr(sub, truth):
    """Reciprocal rank for each practice molecule (0 if the answer is not in the first 25)."""
    s = dict(zip(sub["molecule_id"], sub["smiles"].fillna("")))
    rr = {}
    for mid, key in zip(truth["molecule_id"], truth["metric_key"]):
        guesses = [g for g in s.get(mid, "").split(";") if g][:25]
        rr[mid] = 0.0
        for rank, g in enumerate(guesses, start=1):
            if metric_key(g) == key:
                rr[mid] = 1.0 / rank
                break
    return pd.Series(rr, name="rr")


def board_scores(rr, boards):
    return np.array([rr.reindex(b).fillna(0).mean() for b in boards])


def board_report(rr, truth, draw):
    b = get_boards()[str(draw)]
    priv, pub = board_scores(rr, b["private"]), board_scores(rr, b["public"])
    t = truth.set_index("molecule_id")
    by_cls = rr.groupby(t.loc[rr.index, "cls"]).mean().round(4).to_dict()
    by_grp = rr.groupby(t.loc[rr.index, "group"]).mean().round(4).to_dict()
    return {"private_mean": round(priv.mean(), 4), "private_sd": round(priv.std(ddof=1), 4),
            "private_min": round(priv.min(), 4), "private_max": round(priv.max(), 4),
            "public_mean": round(pub.mean(), 4), "public_sd": round(pub.std(ddof=1), 4),
            "by_class": by_cls, "by_group": by_grp}


def compare(rr_base, rr_new, truth, draw):
    """Paired test of a change against a base on the same 20 private and 20 public boards."""
    b = get_boards()[str(draw)]
    d_priv = board_scores(rr_new, b["private"]) - board_scores(rr_base, b["private"])
    d_pub = board_scores(rr_new, b["public"]) - board_scores(rr_base, b["public"])
    t = truth.set_index("molecule_id")
    diff = (rr_new.reindex(rr_base.index).fillna(0) - rr_base)
    by_cls = diff.groupby(t.loc[diff.index, "cls"]).mean()
    res = {"private_gain_mean": round(d_priv.mean(), 4), "private_wins": int((d_priv > 0).sum()),
           "private_losses": int((d_priv < 0).sum()), "public_gain_mean": round(d_pub.mean(), 4),
           "public_gain_range": [round(d_pub.min(), 4), round(d_pub.max(), 4)],
           "gain_by_class": by_cls.round(4).to_dict(),
           "molecules_up": int((diff > 0).sum()), "molecules_down": int((diff < 0).sum())}
    res["accept"] = bool(res["private_gain_mean"] > 0 and res["private_wins"] >= 15 and by_cls.min() >= -0.01)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("submission")
    ap.add_argument("--draw", type=int, default=0)
    ap.add_argument("--base")
    a = ap.parse_args()
    truth = load_truth(a.draw)
    rr = molecule_rr(pd.read_csv(a.submission), truth)
    print(json.dumps(board_report(rr, truth, a.draw), indent=1))
    if a.base:
        rr0 = molecule_rr(pd.read_csv(a.base), truth)
        print(json.dumps(compare(rr0, rr, truth, a.draw), indent=1))


if __name__ == "__main__":
    main()
