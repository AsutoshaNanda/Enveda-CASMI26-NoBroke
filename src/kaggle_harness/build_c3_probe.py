"""Build the Kaggle class 3 probe notebook (a private CPU script) for 1 practice suite.

  python src/kaggle_harness/build_c3_probe.py --suite clean0 --owner itsasup
It puts the practice answers (metric key, raw InChIKey14, SMILES) into c3_probe.py. The notebook is private.
It attaches the same datasets as the p509 harness notebook, without the practice pack.
"""
import argparse
import json
import os

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", default="clean0")
    ap.add_argument("--owner", required=True)
    ap.add_argument("--like", default="notebooks/casmi-harness-p509-clean0", help="harness notebook to copy the inputs from")
    a = ap.parse_args()
    t = pd.read_csv(os.path.join(ROOT, "data/work/practice", a.suite, "truth.csv"))
    h = pd.read_csv(os.path.join(ROOT, "data/work/export/casmi-valid-pack/holdout_inchikey14.csv")).drop_duplicates("metric_key")
    t = t.merge(h, on="metric_key", how="left")
    assert t.inchikey14.notna().all(), "a practice key has no raw InChIKey14 in the pack list"
    truth = t[["metric_key", "inchikey14", "smiles"]].values.tolist()
    code = open(os.path.join(HERE, "c3_probe.py")).read()
    assert code.count("__TRUTH__") == 1
    code = code.replace("__TRUTH__", json.dumps(truth))
    like = json.load(open(os.path.join(ROOT, a.like, "kernel-metadata.json")))
    name = f"casmi-c3-probe-{a.suite}"
    out = os.path.join(ROOT, "notebooks", name)
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, "c3_probe.py"), "w").write(code)
    meta = {"id": f"{a.owner}/{name}", "title": name, "code_file": "c3_probe.py", "language": "python",
            "kernel_type": "script", "is_private": True, "enable_gpu": False, "enable_tpu": False,
            "enable_internet": False,
            "dataset_sources": [d for d in like["dataset_sources"] if not d.endswith("/casmi-valid-pack")],
            "competition_sources": [], "kernel_sources": like.get("kernel_sources", []), "model_sources": []}
    if "docker_image" in like:
        meta["docker_image"] = like["docker_image"]
    json.dump(meta, open(os.path.join(out, "kernel-metadata.json"), "w"), indent=1)
    print(json.dumps({"notebook": os.path.relpath(out, ROOT), "answers": len(truth), "datasets": len(meta["dataset_sources"]),
                      "private": meta["is_private"]}, indent=1))


if __name__ == "__main__":
    main()
