"""Test the harness cell on a fake Kaggle input folder, with the Python of Kaggle (3.13).
Run: /opt/anaconda3/envs/py313/bin/python src/kaggle_harness/test_harness.py
Prints HARNESS_TEST_OK and exits 0 only if every check passes.

Checks:
 0. negative control: in this Python, Path.rglob does NOT find a file inside a LINKED folder
    (this is the fault of the first Kaggle runs, lesson L20; if the control does not show it, the test is weak)
 1. after the harness, Path.rglob and glob.glob find a model file deep inside a linked dataset
 2. no file of the competition data or of the pack can be reached through the redirect folder
 3. train.parquet in the redirect folder lost exactly the excluded rows
 4. the scan marks spectral files as "spectral" and structure lists as "structures" (lessons L21, L26)
"""
import glob
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PACK = ROOT / "data/work/export/casmi-valid-pack"
RAW = ROOT / "data/raw"
SLUG = "enveda-CASMI26-molecule-id-mass-spectra"
fails = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


tmp = Path(tempfile.mkdtemp(prefix="harness_test_"))
try:
    inp, work, farm = tmp / "input", tmp / "working", tmp / "farm"
    real = tmp / "real"  # the real data behind the links (Kaggle mounts can be links)
    # competition folder (real folder with links to the real files)
    comp = inp / "competitions" / SLUG
    comp.mkdir(parents=True)
    for f in ("train.parquet", "test.parquet", "sample_submission.csv"):
        (comp / f).symlink_to(RAW / f)
    # a dataset whose model file is deep inside; the dataset folder itself is a LINK
    ds = real / "owner1" / "casmi-spectrum-model-v1"
    (ds / "casmi_spectrum_model_v1").mkdir(parents=True)
    (ds / "casmi_spectrum_model_v1" / "final_model.pt").write_bytes(b"x" * 10)
    (ds / "casmi_spectrum_model_v1" / "config.json").write_text("{}")
    (inp / "datasets" / "owner1").mkdir(parents=True)
    (inp / "datasets" / "owner1" / "casmi-spectrum-model-v1").symlink_to(ds)
    # 2 outside files: 1 with spectra, 1 structure list (3 held-out keys in each)
    hold = pd.read_csv(PACK / "holdout_inchikey14.csv")
    keys = list(hold["inchikey14"][:3])
    lib = inp / "datasets" / "owner2" / "speclib"
    lib.mkdir(parents=True)
    pd.DataFrame({"inchikey14": keys + ["AAAAAAAAAAAAAA"], "precursor_mz": [1.0] * 4,
                  "mzs": [[1.0, 2.0]] * 4, "intensities": [[1.0, 0.5]] * 4}).to_parquet(lib / "spectra.parquet")
    pd.DataFrame({"inchikey": [k + "-XXXXXXXXXX-N" for k in keys], "smiles": ["C"] * 3}).to_parquet(lib / "pool_structures.parquet")
    # lesson L26: a fold list with "spectra" in its name has no spectra; a DreaMS index (no peaks) is spectral
    pd.DataFrame({"inchikey14": keys, "fold_identity": [0, 1, 2], "row": [0, 1, 2]}).to_parquet(lib / "spectra_folds.parquet")
    pd.DataFrame({"inchikey14": keys[:2], "precursor_mz": [1.0, 2.0], "train_idx": [0, 1]}).to_parquet(lib / "X_DreaMS_index.parquet")
    # the pack, as a link (the hard case of lesson L14)
    (inp / "datasets" / "me").mkdir(parents=True)
    (inp / "datasets" / "me" / "casmi-valid-pack").symlink_to(PACK)

    # 0. negative control
    found_in_link = list((inp / "datasets" / "owner1").rglob("final_model.pt"))
    check(len(found_in_link) == 0, f"control: Python {sys.version.split()[0]} Path.rglob does not enter a linked folder "
          f"(found {len(found_in_link)})")

    code = (ROOT / "src/kaggle_harness/harness_cell.py").read_text()
    code = code.replace("__SUITE__", "slow0").replace("__FARM__", str(farm)).replace("__C3__", "None")
    code = code.replace("/kaggle/input", str(inp)).replace("/kaggle/working", str(work))
    ns = {}
    exec(compile(code, "harness_cell", "exec"), ns)

    # 1. the pipeline's own searches find the model file
    check(len(list(farm.rglob("final_model.pt"))) == 1, "Path.rglob finds the model file through the redirect folder")
    check(len(glob.glob(str(farm / "**" / "final_model.pt"), recursive=True)) == 1, "glob.glob finds it too")
    # 2. hidden data stays hidden
    vis = [p for p in farm.rglob("*") if p.name in ("holdout_inchikey14.csv", "suite_test.parquet", "library_exclude_rows.npy")]
    check(not vis, f"no pack file is visible ({len(vis)})")
    tr = farm / "competitions" / SLUG / "train.parquet"
    check(tr.is_file() and not tr.is_symlink(), "train.parquet in the redirect folder is a real filtered file")
    # 3. rows
    import numpy as np
    import pyarrow.parquet as pq
    n_ex = len(np.load(PACK / "slow0" / "library_exclude_rows.npy"))
    n = pq.ParquetFile(tr).metadata.num_rows
    check(n == 2539608 - n_ex, f"train rows {n:,} = 2,539,608 - {n_ex:,}")
    # 4. scan kinds
    man = json.loads((work / "harness" / "harness_manifest.json").read_text())
    kinds = {f["file"].split("/")[-1]: (f["kind"], f["held_out_found"]) for f in man["scanned_files"]}
    check(kinds.get("spectra.parquet") == ("spectral", 3), f"spectra.parquet is spectral with 3 keys ({kinds.get('spectra.parquet')})")
    check(kinds.get("pool_structures.parquet") == ("structures", 3), f"pool list is structures ({kinds.get('pool_structures.parquet')})")
    check(kinds.get("spectra_folds.parquet") == ("structures", 3), f"fold list is structures ({kinds.get('spectra_folds.parquet')})")
    check(kinds.get("X_DreaMS_index.parquet") == ("spectral", 2), f"DreaMS index is spectral ({kinds.get('X_DreaMS_index.parquet')})")
    check(man["held_out_with_outside_spectra"] == 3, f"leak count uses spectral files only ({man['held_out_with_outside_spectra']})")
    sys.path.insert(0, str(ROOT / "src/kaggle_harness"))
    import leak_rule
    same = all(leak_rule.kind(f["file"].split("/")[-1], f["columns"]) == f["kind"] for f in man["scanned_files"])
    check(same, "leak_rule.py gives the same kinds as the harness cell")
    # 5. the pipeline gets only timsTOF spectra; the other molecules are listed and left out (lesson L25)
    st = pd.read_parquet(PACK / "slow0" / "suite_test.parquet")
    te = pd.read_parquet(farm / "competitions" / SLUG / "test.parquet")
    dropped = pd.read_csv(work / "harness" / "harness_dropped.csv")
    n_t = st[st["instrument_type"] == "timsTOF"]["molecule_id"].nunique()
    check(set(te["instrument_type"]) == {"timsTOF"}, f"test.parquet holds only timsTOF spectra ({sorted(set(te['instrument_type']))[:3]})")
    check(man["test_molecules"] == n_t and len(dropped) == st["molecule_id"].nunique() - n_t,
          f"{man['test_molecules']} molecules kept, {len(dropped)} left out and listed")
    check({"p_00249", "p_00567"} <= set(dropped["molecule_id"]), "the 2 QqQ molecules of the failed run are left out")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

if fails:
    print(f"HARNESS_TEST_FAILED ({len(fails)})")
    sys.exit(1)
print("HARNESS_TEST_OK")
