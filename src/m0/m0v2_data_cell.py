# M0 v2 data step (3 Dec 2026; built by src/m0/build_m0v2.py). Runs on Kaggle, CPU, internet on.
# Source: the PUBLIC Enveda-180 release (Zenodo 20436851, enveda-180-filtered.parquet, CC-BY-4.0; the host allowed this
# release for training, thread 743569). No competition file is attached.
# Plan: e180-glacier-plan-v2/m0v2_plan.csv (spectrum title, split, metric key), made by src/m0/build_m0v2_plan.py.
# Output: /kaggle/working/glacier_tims_v2/{labels.tsv, spec_files.hdf5, splits/split.tsv, audit.json} in the ms-pred
# format of src/06_glacier_dataset.py (peaks above precursor + 2.2 Da removed, intensities scaled to max 1).
import os, glob, gzip, json, shutil, time, hashlib, urllib.request
import numpy as np, pandas as pd, pyarrow as pa, pyarrow.parquet as pq, pyarrow.compute as pc, h5py
URL = "https://zenodo.org/records/20436851/files/enveda-180-filtered.parquet.gz?download=1"
MD5 = "5a46d40040ac7aad5c879c70cf73f103"
GZ, PQ, OUT = "/tmp/e180f.parquet.gz", "/tmp/e180f.parquet", "/kaggle/working/glacier_tims_v2"
ADDUCT_MAP = {"[M+H]+": "[M+H]+", "[M+NH4]+": "[M+NH4]+", "[M+Na]+": "[M+Na]+", "[M+K]+": "[M+K]+",
              "[M-H]-": "[M-H]-", "[M+FA-H]-": "[M+CHO2]-", "[M+Cl]-": "[M+Cl]-"}
PEAK_LIMIT_DA = 2.2
T0 = time.time()
for attempt in range(200):
    have = os.path.getsize(GZ) if os.path.exists(GZ) else 0
    req = urllib.request.Request(URL, headers={"Range": f"bytes={have}-", "User-Agent": "research-download"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r, open(GZ, "ab") as f:
            if have and r.status != 206:
                f.truncate(0)
            shutil.copyfileobj(r, f, 8 << 20)
        break
    except Exception as e:
        print(f"try {attempt}: {type(e).__name__}", flush=True); time.sleep(10)
h = hashlib.md5()
with open(GZ, "rb") as f:
    for b in iter(lambda: f.read(16 << 20), b""):
        h.update(b)
assert h.hexdigest() == MD5, "the Zenodo file checksum differs"
with gzip.open(GZ, "rb") as fi, open(PQ, "wb") as fo:
    shutil.copyfileobj(fi, fo, 16 << 20)
os.remove(GZ)
print(f"downloaded and checked in {time.time() - T0:.0f} s", flush=True)

plan = pd.read_csv(sorted(glob.glob("/kaggle/input/**/m0v2_plan.csv", recursive=True), key=len)[0])
want = pa.array(plan["title"].tolist())
split_of = dict(zip(plan["title"], plan["split"])); key_of = dict(zip(plan["title"], plan["metric_key"]))
cols = ["title", "adduct", "collision_energies", "inchikey", "smiles", "formula", "pepmass", "mzs", "intensities"]
os.makedirs(f"{OUT}/splits", exist_ok=True)
lab, n_empty, seen = [], 0, set()
f = pq.ParquetFile(PQ)
with h5py.File(f"{OUT}/spec_files.hdf5", "w", libver="latest") as h5:
    for batch in f.iter_batches(batch_size=5000, columns=cols):
        t = pa.Table.from_batches([batch])
        t = t.filter(pc.is_in(t["title"], value_set=want))
        for r in t.to_pylist():
            ce = abs(float(r["collision_energies"]))
            cel = str(int(ce)) if ce.is_integer() else str(ce)
            prec = float(r["pepmass"])
            mz = np.asarray(r["mzs"], float); it = np.asarray(r["intensities"], float)
            keep = (mz <= prec + PEAK_LIMIT_DA) & (it > 0)       # no zero peaks (the release rounds to 2 decimals)
            if keep.sum() == 0 or it[keep].max() <= 0:
                n_empty += 1; continue
            mz, it = mz[keep], it[keep] / it[keep].max()
            spec = "e180_" + r["title"]
            ion = ADDUCT_MAP[r["adduct"]]
            header = "\n".join([f"#compound {spec}", f"#formula {r['formula']}", f"#parentmass {prec}",
                                f"#ionization {ion}", f"#InChiKey {r['inchikey']}", f"#smiles {r['smiles']}",
                                "#instrumentation QTOF"])
            peaks = "\n".join(f"{m} {i}" for m, i in zip(mz, it))
            ds = h5.create_dataset(f"{spec}.ms", (1,), dtype=h5py.string_dtype("utf-8"))
            ds[0] = f"{header}\n\n>collision {cel} eV\n{peaks}\n"
            seen.add(r["title"])
            lab.append({"dataset": "enveda_tims", "spec": spec, "ionization": ion, "formula": r["formula"],
                        "smiles": r["smiles"], "inchikey": r["inchikey"], "instrument": "QTOF",
                        "collision_energies": f"['{cel}']", "precursor": prec, "collision_imputed": False,
                        "instrument_orig": "timsTOF", "ingest_lib": "zenodo-e180-filtered",
                        "metric_key": key_of[r["title"]], "split": split_of[r["title"]]})
os.remove(PQ)
lab = pd.DataFrame(lab)
lab.drop(columns="split").to_csv(f"{OUT}/labels.tsv", sep="\t", index=False)
pd.DataFrame({"name": lab["spec"], "split": lab["split"]}).to_csv(f"{OUT}/splits/split.tsv", sep="\t", index=False)
audit = {"plan_rows": int(len(plan)), "spectra": int(len(lab)), "missing_in_release": int(len(plan) - len(seen) - n_empty),
         "empty_after_peak_filter": n_empty, "structures": int(lab["metric_key"].nunique()),
         "split_spectra": lab["split"].value_counts().to_dict(), "adducts": lab["ionization"].value_counts().to_dict(),
         "collision_energies": lab["collision_energies"].value_counts().head(10).to_dict(),
         "hdf5_mb": round(os.path.getsize(f"{OUT}/spec_files.hdf5") / 1e6, 1), "seconds": round(time.time() - T0)}
json.dump(audit, open(f"{OUT}/audit.json", "w"), indent=1)
print(json.dumps(audit, indent=1))
assert audit["missing_in_release"] == 0 and len(lab) > 300000, "the plan and the release do not match"
