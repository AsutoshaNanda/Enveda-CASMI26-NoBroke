"""Check if the practice test agrees with the board history of the p509 layers (lesson L27).

  cd src && /opt/anaconda3/envs/casmi/bin/python -m valid.layer_history --method p509 --suite slow0

The p509 run saves its answer list before several layers (submission_pre_*.csv). Each of these stages has a
known public board score (from the write-ups of the public notebooks). A fair practice test must rank the
stages in the same order as the board. Writes logs/layer-history.json; gate P2:G13 reads it.
Stage files: data/work/runs/<method>/<suite>/stages/ (download them with src/kaggle_harness/kout.py).
"""
import argparse
import json
import os

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from valid import config as C
from valid.run import score_method
from valid.scoring import molecule_rr
from valid.suites import load_suite

# stage file -> public board score of that stage (source: the p509 notebook write-ups, read on 29 Nov)
BOARD = {
    "submission_reference.csv": 0.465,   # the embedded base pipeline
    "submission_public0466.csv": 0.466,  # + neural025 fusion
    "submission_pre_aprior.csv": 0.495,  # the 0.495 base + UNIQ + overlay checks, before APRIOR
    "submission_pre_e180x.csv": 0.500,   # the 0.500 APRIOR stack, before E180X
    "submission_pre_npx.csv": 0.501,     # + E180X, before NPX
    "submission.csv": 0.509,             # the full p509 pipeline (NPX + VT)
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", default="p509")
    ap.add_argument("--suite", default="slow0")
    a = ap.parse_args()
    run = os.path.join(C.ROOT, "data/work/runs", a.method, a.suite)
    rr, problems = score_method(a.method, [a.suite])
    keep = rr[a.suite].index            # the molecules that the scorer keeps (no leak, timsTOF)
    truth = load_suite(a.suite)["truth"]
    truth = truth[truth["molecule_id"].isin(keep)]
    rows = []
    for name, board in BOARD.items():
        path = os.path.join(run, "submission.csv") if name == "submission.csv" else os.path.join(run, "stages", name)
        if not os.path.exists(path):
            rows.append({"stage": name, "board": board, "practice": None, "note": "file missing"})
            continue
        sub = pd.read_csv(path)
        sub = sub[sub["molecule_id"].astype(str).isin(set(map(str, keep)))]
        r = molecule_rr(sub, truth).reindex(keep)
        rows.append({"stage": name, "board": board, "practice": round(float(r.mean()), 4), "molecules": int(r.notna().sum())})
    ok_rows = [x for x in rows if x["practice"] is not None]
    rho = float(spearmanr([x["board"] for x in ok_rows], [x["practice"] for x in ok_rows]).correlation) if len(ok_rows) >= 4 else float("nan")
    out = {"method": a.method, "suite": a.suite, "molecules": int(len(keep)), "stages": rows,
           "spearman": round(rho, 3), "rule": "spearman >= 0.8 over at least 5 stages, and the last stage above the first"}
    json.dump(out, open(os.path.join(C.ROOT, "logs", "layer-history.json"), "w"), indent=1)
    for x in rows:
        print(f"{x['stage']:32s} board {x['board']:.3f}  practice {x['practice']}")
    print(f"Spearman (board order vs practice order): {rho:.3f} on {len(ok_rows)} stages, {len(keep)} molecules")


if __name__ == "__main__":
    main()
