"""Weak-point report: where a method loses its points, and why.

For each molecule the answer is at rank 1, at rank 2 to 5, at rank 6 to 25, or missing.
- "order" points: the answer is in the list but not at rank 1. A better ranker can win them.
- "recall" points: the answer is missing. Only more or better candidates can win them
  (library, database, virtual structures, generation).
Each molecule has the same weight as on the simulated boards (group and class weights).
The slices with the most lost points are the next targets of the champion-challenger loop.

Run from src/:  python -m valid.weakness --method libsearch10
"""
import argparse
import datetime as dt
import os

import numpy as np
import pandas as pd

from . import config as C
from .run import pooled, score_method
from .scoring import SLICES


def weights(feat):
    from .scoring import board_weights
    return board_weights(feat)


def weakness_table(rr, feat):
    w = weights(feat.loc[rr.index])
    w = w / w.sum()
    order_lost = np.where((rr > 0) & (rr < 1), 1 - rr, 0) * w
    recall_lost = np.where(rr == 0, 1.0, 0.0) * w
    rows = []
    for name, fn in SLICES.items():
        m = fn(feat.loc[rr.index]).fillna(False).to_numpy(dtype=bool)
        if m.sum() == 0:
            continue
        r = rr[m]
        rows.append({
            "slice": name, "molecules": int(m.sum()), "weight_share": float(w[m].sum()),
            "score": float(r.mean()), "rank1": float((r == 1).mean()), "rank2_5": float(((r >= 0.2) & (r < 1)).mean()),
            "rank6_25": float(((r > 0) & (r < 0.2)).mean()), "missing": float((r == 0).mean()),
            "order_points": float(order_lost[m].sum()), "recall_points": float(recall_lost[m].sum()),
        })
    t = pd.DataFrame(rows)
    t["lost_points"] = t["order_points"] + t["recall_points"]
    total = {"expected_score": float((rr * w).sum()), "order_points": float(order_lost.sum()),
             "recall_points": float(recall_lost.sum())}
    return t.sort_values("lost_points", ascending=False), total


def target_list(t, top=5):
    """The slices with the most lost points; the main cause decides the type of fix."""
    out = []
    main = t[~t["slice"].str.startswith(("class", "group"))].head(top)
    for r in pd.concat([t[t["slice"].str.startswith(("class", "group"))], main]).itertuples():
        cause = "recall (more candidates)" if r.recall_points >= r.order_points else "order (better ranking)"
        out.append(f"{r.slice}: {r.lost_points:.3f} points lost, mostly {cause}; "
                   f"{r.missing:.0%} missing, {r.rank2_5 + r.rank6_25:.0%} in the list but not at rank 1")
    return out


def weakness_report(method, tier="full", rr=None):
    suites = [s for s in C.TIERS[tier] if not s.startswith("edge_")]
    if rr is None:
        rr, _ = score_method(method, suites)
    rr_p, feat_p = pooled(rr, suites)
    t, total = weakness_table(rr_p, feat_p)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    os.makedirs(C.REPORTS, exist_ok=True)
    path = os.path.join(C.REPORTS, f"weakness_{method}_{stamp}.md")
    md = [f"# Weak points of {method}", "",
          f"Base draws pooled: {len(rr_p)} molecules. Weights as on the simulated boards.", "",
          f"- Expected score: **{total['expected_score']:.4f}**",
          f"- Points lost because the answer is in the list but not at rank 1 (order): **{total['order_points']:.4f}**",
          f"- Points lost because the answer is missing (recall): **{total['recall_points']:.4f}**", "",
          "## Targets (largest lost points first)", ""] + [f"- {x}" for x in target_list(t)] + \
         ["", "## All slices", "", t.to_markdown(index=False, floatfmt=".3f")]
    with open(path, "w") as f:
        f.write("\n".join(md) + "\n")
    return path, t, total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", required=True, choices=list(C.METHODS))
    ap.add_argument("--tier", default="full", choices=list(C.TIERS))
    a = ap.parse_args()
    path, t, total = weakness_report(a.method, a.tier)
    print(f"expected {total['expected_score']:.4f}  order points {total['order_points']:.4f}  "
          f"recall points {total['recall_points']:.4f}")
    for x in target_list(t):
        print(" -", x)
    print("report:", os.path.relpath(path, C.ROOT))


if __name__ == "__main__":
    main()
