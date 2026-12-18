"""Test the class 3 probe and block inside the harness cell, on a fake Kaggle input folder (lesson L30).
Run: /opt/anaconda3/envs/casmi/bin/python src/kaggle_harness/test_c3.py   (needs RDKit 2026.03.3)
Prints C3_TEST_OK and exits 0 only if every check passes.

Checks:
 0. negative controls (lesson L33): with no block, the harness stops (the answers are still in the stores);
    with a changed row count or a changed hit row (a new dataset version), the harness stops before the block
 1. the probe finds each planted answer: PubChem-like offset store (2, 1 as a random SMILES), COCONUT-like
    pickle store, DreaMS-like object store, LOTUS-like table, a sorted pool table with fp and fragment arrays
    and a MANIFEST checksum, a CSV table (1 answer by SMILES, 1 only by its InChIKey), and the VT table
 2. after the block: class3_candidates_left = 0, the VT answer stays, the original files are unchanged
 3. the sort order, the offsets, the fragment offsets and the MANIFEST checksum stay correct
"""
import hashlib
import json
import os
import pickle
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from rdkit import Chem
from rdkit.Chem import Descriptors

ROOT = Path(__file__).resolve().parents[2]
PACK = ROOT / "data/work/export/casmi-valid-pack"
RAW = ROOT / "data/raw"
SLUG = "enveda-CASMI26-molecule-id-mass-spectra"
fails = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


def mass(s):
    return Descriptors.ExactMolWt(Chem.MolFromSmiles(s))


def offstore(d, pre, smis):
    d.mkdir(parents=True, exist_ok=True)
    smis = sorted(smis, key=mass)
    b = [s.encode() for s in smis]
    np.save(d / f"{pre}mass.npy", np.array([mass(s) for s in smis]))
    np.save(d / f"{pre}off.npy", np.concatenate([[0], np.cumsum([len(x) for x in b])]).astype(np.int64))
    np.save(d / f"{pre}smiles.npy", np.frombuffer(b"".join(b), dtype=np.uint8))


def digests(folder):
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(folder).rglob("*") if p.is_file()}


tmp = Path(tempfile.mkdtemp(prefix="c3_test_"))
try:
    inp, work, farm, real = tmp / "input", tmp / "working", tmp / "farm", tmp / "real"
    comp = inp / "competitions" / SLUG
    comp.mkdir(parents=True)
    for f in ("train.parquet", "test.parquet", "sample_submission.csv"):
        (comp / f).symlink_to(RAW / f)
    (inp / "datasets" / "me").mkdir(parents=True)
    (inp / "datasets" / "me" / "casmi-valid-pack").symlink_to(PACK)
    t = pd.read_csv(ROOT / "data/work/practice/clean0/truth.csv")
    h = pd.read_csv(PACK / "holdout_inchikey14.csv").drop_duplicates("metric_key")
    tr = t.merge(h, on="metric_key").iloc[:7].reset_index(drop=True)
    dec = ["CCO", "c1ccccc1", "CC(=O)O", "CCCCCCCCCCCC", "OCC(O)CO"]
    ds = real / "datasets"   # the real data; inp/datasets/x links to it (Kaggle mounts can be links)
    s1 = Chem.MolToSmiles(Chem.MolFromSmiles(tr.smiles[1]), doRandom=True)
    offstore(ds / "a" / "pop", "pc_", dec + [tr.smiles[0], s1])
    offstore(ds / "x" / "casmi26-vt0", "vt_", dec + [tr.smiles[2]])
    d = ds / "b" / "coco"; d.mkdir(parents=True)
    cs = dec + [tr.smiles[3]]
    np.save(d / "coco_mass.npy", np.array([mass(s) for s in cs]))
    np.save(d / "coco_fp.npy", np.arange(len(cs) * 4, dtype=np.uint8).reshape(len(cs), 4))
    pickle.dump({"smiles": cs, "keys": [f"K{i}" for i in range(len(cs))]}, open(d / "coco_meta.pkl", "wb"))
    d = ds / "c" / "dr"; d.mkdir(parents=True)
    dsm = dec + [tr.smiles[4]]
    np.save(d / "dreams_np_mass.npy", np.array([mass(s) for s in dsm]))
    np.save(d / "dreams_np_smiles.npy", np.array(dsm, dtype=object))
    d = ds / "d" / "tab"; d.mkdir(parents=True)
    ls = dec + [tr.smiles[5]]
    pd.DataFrame({"smiles": ls, "monoisotopic_mass": [mass(s) for s in ls]}).to_parquet(d / "candidates_lotus.parquet")
    d = ds / "e" / "models" / "pool"; d.mkdir(parents=True)
    ps = sorted(dec + [tr.smiles[6]], key=mass)
    pd.DataFrame({"key": [f"P{i}" for i in range(len(ps))], "smiles": ps, "mass": [mass(s) for s in ps]}).to_parquet(d / "pool_meta.parquet")
    np.save(d / "pool_fp.npy", np.arange(len(ps) * 3, dtype=np.uint8).reshape(len(ps), 3))
    fl = list(range(1, len(ps) + 1))
    np.save(d / "pool_frag_off.npy", np.concatenate([[0], np.cumsum(fl)]).astype(np.int64))
    np.save(d / "pool_frag_mass.npy", np.arange(sum(fl), dtype=np.float32))
    dc = ds / "f" / "csvtab"; dc.mkdir(parents=True)
    cv = pd.DataFrame({"smiles": dec + [tr.smiles[5], "CCN"],
                       "inchikey": [f"{c * 14}-AAAAAAAAAA-N" for c in "ABDEF"] + [tr.inchikey14[5] + "-UHFFFAOYSA-N",
                                                                               tr.inchikey14[6] + "-UHFFFAOYSA-N"]})
    cv["exact_mass"] = [mass(x) for x in cv.smiles]
    cv.to_csv(dc / "tier_sample.csv", index=False)
    json.dump({"files": {"pool/pool_meta.parquet": hashlib.sha256((d / "pool_meta.parquet").read_bytes()).hexdigest()}},
              open(ds / "e" / "models" / "MANIFEST.json", "w"))
    (inp / "datasets" / "x").symlink_to(ds)
    before = digests(real)

    code = (ROOT / "src/kaggle_harness/c3_probe.py").read_text()
    probe_src = code.replace("__TRUTH__", json.dumps(tr[["metric_key", "inchikey14", "smiles"]].values.tolist()))
    (tmp / "probe.py").write_text(probe_src)
    r = subprocess.run([sys.executable, str(tmp / "probe.py")], capture_output=True, text=True,
                       env=dict(os.environ, C3_INPUT=str(inp), C3_OUT=str(tmp / "probe0")))
    check(r.returncode == 0, "the probe runs on the input folder")
    hits = pd.read_csv(tmp / "probe0" / "hits.csv")
    man0 = json.loads((tmp / "probe0" / "probe_manifest.json").read_text())
    print(hits[["store", "kind", "row", "by"]].to_string())
    check(man0["truths_in_db"] == 6 and man0["truths_only_vt"] == 1, f"1. probe: 6 answers in the databases, 1 only in VT ({man0})")
    check(len(hits[hits.store.str.contains("pc_mass")]) == 2, "1. both PubChem-like answers found (1 as a random SMILES)")
    check(not hits.store.str.contains("competitions|casmi-valid-pack").any(), "1. the probe skips the competition data and the pack")

    check(len(hits[hits.store.str.contains("tier_sample")]) == 3, "1. the CSV answers found (1 by SMILES and InChIKey, 1 by InChIKey only)")
    harness = (ROOT / "src/kaggle_harness/harness_cell.py").read_text()
    sys.path.insert(0, str(ROOT / "src/kaggle_harness"))
    import c3_payload
    block_src = (ROOT / "src/kaggle_harness/c3_block.py").read_text()
    ikcsv = str(PACK / "holdout_inchikey14.csv")

    def run_harness(payload):
        c = harness.replace("__SUITE__", "clean0").replace("__FARM__", str(farm)).replace("__C3__", repr(payload))
        c = c.replace("/kaggle/input", str(inp)).replace("/kaggle/working", str(work))
        exec(compile(c, "harness_cell", "exec"), {})

    def stops(payload, text, exc):
        try:
            run_harness(payload)
            return False
        except exc as e:
            return text in str(e)

    good = c3_payload.make(str(tmp / "probe0" / "hits.csv"), ikcsv, block_src)
    print(f"payload {len(good):,} characters")
    obj = c3_payload.load(good)
    check("smiles" not in good and all(t not in json.dumps(obj["hits"]) for t in tr.smiles), "0. the payload holds no answer SMILES")
    # 0a. nothing blocked -> the harness must stop
    nob = c3_payload.make(str(tmp / "probe0" / "hits.csv"), ikcsv,
                          block_src + "\n\ndef apply(farm, hits):\n    return {}\n")
    check(stops(nob, "still in a database store", AssertionError), "0a. control: with no block, the harness stops at the class 3 check")
    # 0b. a store with another row count (a new dataset version) -> stop before the block
    import base64, lzma
    enc = lambda o: base64.b85encode(lzma.compress(json.dumps(o).encode())).decode()
    o2 = c3_payload.load(good)
    o2["stores"][0][2] = int(o2["stores"][0][2]) + 1
    check(stops(enc(o2), "differ from the probe run", RuntimeError), "0b. control: a changed row count stops the harness")
    # 0c. a hit row with other text -> stop before the block
    o3 = c3_payload.load(good)
    st0 = sorted(o3["hits"])[0]
    o3["hits"][st0]["sha"] = "0" * 64
    check(stops(enc(o3), "differ from the probe run", RuntimeError), "0c. control: changed hit rows stop the harness")
    check(digests(real) == before, "0. the controls change no original file")

    run_harness(good)
    man = json.loads((work / "harness" / "harness_manifest.json").read_text())
    rep = man["class3_block"]
    check(man["class3_candidates_left"] == 0, f"2. class3_candidates_left = {man['class3_candidates_left']}")
    check(rep["class3_vt_rows"] == 1, f"2. the VT answer stays ({rep['class3_vt_rows']})")
    check(digests(real) == before, "2. the original files are unchanged")
    pm = pd.read_parquet(farm / "datasets/x/e/models/pool/pool_meta.parquet")
    check(bool(np.all(np.diff(pm["mass"]) >= 0)), "3. the pool stays sorted by mass")
    fo = np.load(farm / "datasets/x/e/models/pool/pool_frag_off.npy")
    fm = np.load(farm / "datasets/x/e/models/pool/pool_frag_mass.npy")
    check(int(fo[-1]) == len(fm) and len(fo) == len(pm) + 1, "3. the fragment offsets match the rebuilt buffer")
    off = np.load(farm / "datasets/x/a/pop/pc_off.npy")
    buf = np.load(farm / "datasets/x/a/pop/pc_smiles.npy")
    check(int(off[-1]) == len(buf) and bool(np.all(np.diff(np.load(farm / "datasets/x/a/pop/pc_mass.npy")) >= 0)),
          "3. the PubChem-like store keeps its offsets and its sort order")
    mf = json.load(open(farm / "datasets/x/e/models/MANIFEST.json"))["files"]["pool/pool_meta.parquet"]
    check(mf == hashlib.sha256((farm / "datasets/x/e/models/pool/pool_meta.parquet").read_bytes()).hexdigest(),
          "3. MANIFEST.json has the checksum of the changed pool table")
    meta = pickle.load(open(farm / "datasets/x/b/coco/coco_meta.pkl", "rb"))
    fp = np.load(farm / "datasets/x/b/coco/coco_fp.npy")
    check(len(meta["smiles"]) == len(fp) == len(np.load(farm / "datasets/x/b/coco/coco_mass.npy")),
          "3. the COCONUT-like arrays keep 1 row per structure")
    cv2 = pd.read_csv(farm / "datasets/x/f/csvtab/tier_sample.csv", dtype=str, keep_default_na=False)
    check(len(cv2) == len(cv) and list(cv2.columns) == list(cv.columns)
          and not cv2.inchikey.str[:14].isin([tr.inchikey14[5], tr.inchikey14[6]]).any()
          and tr.smiles[5] not in set(cv2.smiles), "3. the CSV table keeps its rows and columns, and both answers are gone")
    check(rep["rows_blocked"] == len(hits[~hits.store.str.contains("casmi26-vt")].drop_duplicates(["store", "row"])),
          f"2. every database hit row is blocked ({rep['rows_blocked']})")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

if fails:
    print(f"C3_TEST_FAILED ({len(fails)})")
    sys.exit(1)
print("C3_TEST_OK")
