"""Build the class 3 practice suite clean0c3 from clean0 (Q01b, lessons L30 and L33).

  /opt/anaconda3/envs/casmi/bin/python -m valid.clean_c3_suite        (from src/)

clean0c3 has the same 233 molecules and spectra as clean0. In the clean0c3 harness run, the class 3 block removed
every answer from the database stores (class3_candidates_left = 0), so each molecule is class 3 there.
The boards are a copy of the clean0 boards, so clean0 and clean0c3 are paired (the same molecule ids).
candidate_exclude lists all truths: the block did that on Kaggle (leak check "class 3: truth removed").
"""
import json
import os
import shutil

import pandas as pd

from . import config as C
from .suites import suite_dir


def build(src="clean0", name="clean0c3", overwrite=False):
    s, d = suite_dir(src), suite_dir(name)
    if os.path.exists(os.path.join(d, "suite.json")) and not overwrite:
        print(f"{name} exists (use overwrite=True to build again)")
        return
    man = os.path.join(C.RUNS, "p509", name, "harness_manifest.json")
    if not os.path.exists(man) or json.load(open(man)).get("class3_candidates_left") != 0:
        raise SystemExit(f"no p509 {name} run with class3_candidates_left = 0: the suite would be false")
    os.makedirs(d, exist_ok=True)
    for f in ("test.parquet", "library_exclude.npy", "boards.json"):
        shutil.copyfile(os.path.join(s, f), os.path.join(d, f))
    truth = pd.read_csv(os.path.join(s, "truth.csv"))
    truth["cls"] = 3
    truth.to_csv(os.path.join(d, "truth.csv"), index=False)
    truth[["metric_key"]].drop_duplicates().to_csv(os.path.join(d, "candidate_exclude.csv"), index=False)
    meta = json.load(open(os.path.join(s, "suite.json")))
    meta.update(name=name, basis=src, class3_real=True,
                note=f"the {meta['molecules']} {src} molecules, all class 3: the harness class 3 block removed each "
                     f"answer from the database stores (L30, L33). Only a structure generator (Engine 1, VT) can "
                     f"find an answer. Boards copied from {src} (paired). Practice only.")
    with open(os.path.join(d, "suite.json"), "w") as f:
        json.dump(meta, f, indent=1)
    print(f"{name}: {len(truth)} molecules, all class 3; boards paired with {src}")


if __name__ == "__main__":
    build()
