"""Build the M0 data-step notebooks (1 for each shard). Run: python src/m0/build_magma_shards.py --n 5 --owner itsasup"""
import argparse, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=5); ap.add_argument("--owner", required=True)
a = ap.parse_args()
cell = open(os.path.join(ROOT, "src", "m0", "magma_shard_cell.py")).read()
for i in range(a.n):
    name = f"m0-magma-s{i}-of{a.n}"
    src = cell.replace("__I__", str(i)).replace("__N__", str(a.n)); compile(src, name, "exec")
    d = os.path.join(ROOT, "notebooks", name); os.makedirs(d, exist_ok=True)
    nb = {"cells": [{"cell_type": "code", "metadata": {}, "source": src, "outputs": [], "execution_count": None}],
          "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}},
          "nbformat": 4, "nbformat_minor": 5}
    json.dump(nb, open(os.path.join(d, f"{name}.ipynb"), "w"), indent=1)
    meta = {"id": f"{a.owner}/{name}", "title": name, "code_file": f"{name}.ipynb", "language": "python",
            "kernel_type": "notebook", "is_private": True, "enable_gpu": False, "enable_tpu": False, "enable_internet": True,
            "dataset_sources": [f"{a.owner}/casmi-glacier-tims", "ahmedberatozer/casmi26-glacier"],
            "competition_sources": [], "kernel_sources": [], "model_sources": []}
    json.dump(meta, open(os.path.join(d, "kernel-metadata.json"), "w"), indent=1)
    print(d)
