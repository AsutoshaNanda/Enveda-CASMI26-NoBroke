"""Build an UNCHANGED private copy of a public notebook for a baseline submission (phase 1).

The code cells are byte-for-byte the original cells (checked). Only the text cells are removed, because Kaggle
can refuse a notebook source of 1 MB or more; text cells do not run. The software image, the machine, the
datasets, the input notebooks and the competition are the same as in the original.
Run: python src/kaggle_harness/build_baseline.py --source notebooks/p509 --owner USER
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--owner", required=True)
    a = ap.parse_args()
    src = os.path.join(ROOT, a.source)
    meta = json.load(open(os.path.join(src, "kernel-metadata.json")))
    nb = json.load(open(os.path.join(src, meta["code_file"])))
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    for c in code:
        c["outputs"], c["execution_count"] = [], None
    note = {"cell_type": "markdown", "metadata": {}, "source":
            f"Baseline copy of {meta['id']} (unchanged code; text cells removed for the size limit)."}
    nb["cells"] = [note] + code
    name = f"casmi-baseline-{os.path.basename(src.rstrip('/'))}"
    out = os.path.join(ROOT, "notebooks", name)
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, f"{name}.ipynb")
    json.dump(nb, open(path, "w"), separators=(",", ":"))
    # check: the code is the same as the original
    orig = ["".join(c["source"]) for c in json.load(open(os.path.join(src, meta["code_file"])))["cells"]
            if c["cell_type"] == "code"]
    new = ["".join(c["source"]) if isinstance(c["source"], list) else c["source"]
           for c in json.load(open(path))["cells"] if c["cell_type"] == "code"]
    problems = [] if orig == new else ["the code cells differ from the original"]
    size = os.path.getsize(path)
    if size >= 1_000_000:
        problems.append(f"{size:,} bytes; Kaggle can refuse 1 MB or more")
    m = {"id": f"{a.owner}/{name}", "title": name, "code_file": f"{name}.ipynb", "language": "python",
         "kernel_type": "notebook", "is_private": True, "enable_gpu": meta.get("enable_gpu", True),
         "enable_tpu": False, "enable_internet": False, "dataset_sources": meta.get("dataset_sources", []),
         "competition_sources": meta.get("competition_sources", []), "kernel_sources": meta.get("kernel_sources", []),
         "model_sources": meta.get("model_sources", [])}
    for k in ("docker_image", "machine_shape", "keywords"):
        if k in meta:
            m[k] = meta[k]
    json.dump(m, open(os.path.join(out, "kernel-metadata.json"), "w"), indent=1)
    print(json.dumps({"notebook": os.path.relpath(path, ROOT), "code_cells": len(new), "bytes": size,
                      "same_code": orig == new, "problems": problems}))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
