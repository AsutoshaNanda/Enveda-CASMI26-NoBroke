"""Build the M0 full training notebook. Run: python src/m0/build_train_full.py --hours 5 --owner itsasup"""
import argparse, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ap = argparse.ArgumentParser(); ap.add_argument("--hours", type=float, default=5.0); ap.add_argument("--owner", required=True)
a = ap.parse_args()
ft = open(os.path.join(ROOT, "src", "m0", "glacier_finetune.py")).read()
cell = "FINETUNE_SRC = " + repr(ft) + "\n" + open(os.path.join(ROOT, "src", "m0", "train_full_cell.py")).read().replace("__HOURS__", str(a.hours))
compile(cell, "m0-train-full", "exec")
name = "m0-train-full"; d = os.path.join(ROOT, "notebooks", name); os.makedirs(d, exist_ok=True)
nb = {"cells": [{"cell_type": "code", "metadata": {}, "source": cell, "outputs": [], "execution_count": None}],
      "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}}, "nbformat": 4, "nbformat_minor": 5}
json.dump(nb, open(os.path.join(d, f"{name}.ipynb"), "w"), indent=1)
meta = {"id": f"{a.owner}/{name}", "title": name, "code_file": f"{name}.ipynb", "language": "python", "kernel_type": "notebook",
        "is_private": True, "enable_gpu": True, "enable_tpu": False, "enable_internet": True,
        "dataset_sources": [f"{a.owner}/casmi-glacier-tims", "ahmedberatozer/casmi26-glacier"], "competition_sources": [],
        "kernel_sources": [f"{a.owner}/m0-magma-s{i}-of5" for i in range(5)], "model_sources": [], "machine_shape": "NvidiaTeslaT4"}
json.dump(meta, open(os.path.join(d, "kernel-metadata.json"), "w"), indent=1)
print("wrote", d, len(cell), "bytes")
