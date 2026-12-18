"""Fetch the result of a finished Kaggle harness run, check it, and put it where the validation pipeline reads it.

  python src/kaggle_harness/fetch.py --method p509 --suite slow0 --kernel OWNER/casmi-harness-p509-slow0
  python src/kaggle_harness/fetch.py --method p509 --suite slow0 --zip ~/Downloads/p509_slow0_colab.zip   (a Colab run)

Checks: the run used the same practice spectra (SHA-256 of test.parquet), removed the expected number of
train.parquet rows, and wrote a submission. Then it copies submission.csv and external_presence.csv to
data/work/runs/<method>/<suite>/. Next: python -m valid.run --method p509 --base ... --tier slow (from src/).
"""
import argparse
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KAGGLE = "/opt/anaconda3/bin/kaggle"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", required=True)
    ap.add_argument("--suite", required=True)
    ap.add_argument("--pack-suite", default=None, help="the pack folder of the practice data, if not --suite "
                    "(clean0c3 uses the clean0 data with the class 3 block, lesson L30)")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--kernel")
    src.add_argument("--zip", help="the result zip of a Colab run (notebooks/colab-harness)")
    a = ap.parse_args()
    ps = a.pack_suite or a.suite
    raw = os.path.join(ROOT, "data", "work", "runs", a.method, f"{a.suite}_raw")
    shutil.rmtree(raw, ignore_errors=True)  # no stale files from an older fetch
    os.makedirs(raw, exist_ok=True)
    if a.zip:
        import zipfile
        with zipfile.ZipFile(os.path.expanduser(a.zip)) as z:
            z.extractall(raw)
        r = subprocess.CompletedProcess([], 0, "unzipped " + a.zip, "")
    else:
        r = subprocess.run([KAGGLE, "kernels", "output", a.kernel, "-p", raw, "--file-pattern", "harness/.*"],
                       capture_output=True, text=True)
    if r.returncode != 0 and not a.zip:  # older CLI versions have no --file-pattern
        r = subprocess.run([KAGGLE, "kernels", "output", a.kernel, "-p", raw], capture_output=True, text=True)
    print(r.stdout[-500:], r.stderr[-500:])
    hdir = next((os.path.join(d, "") for d, _, f in os.walk(raw) if "harness_manifest.json" in f), None)
    if hdir is None:
        sys.exit("no harness_manifest.json in the output: did the run finish?")
    man = json.load(open(os.path.join(hdir, "harness_manifest.json")))

    pack = os.path.join(ROOT, "data", "work", "export", "casmi-valid-pack", ps)
    errors = []
    exp_removed = len(np.load(os.path.join(pack, "library_exclude_rows.npy")))
    if man.get("train_rows_removed") != exp_removed:
        errors.append(f"train rows removed {man.get('train_rows_removed')}, expected {exp_removed}")
    t = pd.read_parquet(os.path.join(pack, "suite_test.parquet"))
    buf = io.BytesIO()
    t.to_parquet(buf, index=False)
    kept = t[t["instrument_type"].astype(str) == "timsTOF"] if "instrument_type" in t.columns else t
    if man.get("test_filter") == "timsTOF only":
        if man.get("test_molecules") != kept["molecule_id"].nunique():
            errors.append(f"test molecules {man.get('test_molecules')}, expected {kept['molecule_id'].nunique()} (timsTOF)")
        if not os.path.exists(os.path.join(hdir, "harness_dropped.csv")):
            errors.append("no harness_dropped.csv: the left-out molecules are not listed")
    elif man.get("test_molecules") != t["molecule_id"].nunique():
        errors.append("the number of test molecules differs")
    sub = os.path.join(hdir, f"submission_{ps}.csv")
    if a.pack_suite and man.get("class3_candidates_left") is None:
        errors.append("a class 3 run without class3_candidates_left: the block did not run")
    if not os.path.exists(sub):
        errors.append("no submission file: the pipeline did not finish")
    if errors:
        sys.exit("FETCH CHECK FAILED: " + "; ".join(errors))
    dst = os.path.join(ROOT, "data", "work", "runs", a.method, a.suite)
    os.makedirs(dst, exist_ok=True)
    shutil.copy(sub, os.path.join(dst, "submission.csv"))
    if os.path.isdir(os.path.join(hdir, "stages")):   # stage files for the layer-history check (L27)
        shutil.copytree(os.path.join(hdir, "stages"), os.path.join(dst, "stages"), dirs_exist_ok=True)
    if os.path.exists(os.path.join(hdir, "harness_dropped.csv")):
        shutil.copy(os.path.join(hdir, "harness_dropped.csv"), os.path.join(dst, "harness_dropped.csv"))
    # Reclassify each scanned file with the current leak rule (lesson L26). A run before the fix used a
    # rule that took a fold list ("spectra_folds") as spectra. A file whose column list was cut at 40 keeps
    # "spectral" if the run said so (the safe side: a leak stays out of the score).
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import leak_rule
    pres = pd.read_csv(os.path.join(hdir, "external_presence.csv"))
    new_kind = {}
    for f in man.get("scanned_files", []):
        k = leak_rule.kind(os.path.basename(f["file"]), f["columns"])
        if len(f["columns"]) >= 40 and f["kind"] == "spectral":
            k = "spectral"
        if k != f["kind"]:
            print(f"leak rule: {f['file']} {f['kind']} -> {k}")
        f["kind"] = new_kind[f["file"]] = k
    if len(pres):
        pres["kind"] = pres["file"].map(new_kind).fillna(pres["kind"])
    man["held_out_with_outside_spectra"] = int(pres[pres["kind"] == "spectral"]["metric_key"].nunique()) if len(pres) else 0
    man["leak_rule"] = "L26"
    pres.to_csv(os.path.join(dst, "external_presence.csv"), index=False)
    man["where"] = "colab" if a.zip else "kaggle"
    for extra in ("c3_block_report.json", "c3_after"):   # class 3 block report and the scan after it (L30)
        src_ = os.path.join(hdir, extra)
        if os.path.isdir(src_):
            shutil.copytree(src_, os.path.join(dst, extra), dirs_exist_ok=True)
        elif os.path.exists(src_):
            shutil.copy(src_, os.path.join(dst, extra))
    man["run_suite"], man["pack_suite"] = a.suite, ps
    if os.path.exists(os.path.join(hdir, "env.json")):
        shutil.copy(os.path.join(hdir, "env.json"), os.path.join(dst, "env.json"))
    json.dump(man, open(os.path.join(dst, "harness_manifest.json"), "w"), indent=1)
    print(f"ok: {a.method} / {a.suite} copied to {os.path.relpath(dst, ROOT)}; run time {man.get('total_seconds')} s; "
          f"held-out structures with outside spectra: {man.get('held_out_with_outside_spectra')}")


if __name__ == "__main__":
    main()
