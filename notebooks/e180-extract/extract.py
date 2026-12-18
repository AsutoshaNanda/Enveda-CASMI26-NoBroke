"""Download the public Enveda-180 release (Zenodo 20436851) inside Kaggle and keep only the structures that are
NOT in train.parquet. Output: e180_not_in_train.parquet (practice use only, lessons L27 and L28)."""
import glob, gzip, os, shutil, time, urllib.request
import pyarrow as pa, pyarrow.parquet as pq, pyarrow.compute as pc

URL = "https://zenodo.org/records/20436851/files/enveda-180.parquet.gz?download=1"
GZ, PQ = "/tmp/e180.parquet.gz", "/tmp/e180.parquet"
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
        print(f"try {attempt}: {type(e).__name__} at {os.path.getsize(GZ) if os.path.exists(GZ) else 0:,} bytes", flush=True)
        time.sleep(10)
print("downloaded", os.path.getsize(GZ), flush=True)
with gzip.open(GZ, "rb") as fi, open(PQ, "wb") as fo:
    shutil.copyfileobj(fi, fo, 16 << 20)
os.remove(GZ)
train = glob.glob("/kaggle/input/**/train.parquet", recursive=True)[0]
tr14 = set(pq.read_table(train, columns=["inchikey14"]).column(0).to_pylist())
f = pq.ParquetFile(PQ)
print("release rows", f.metadata.num_rows, flush=True)
w = None
kept = 0
for batch in f.iter_batches(batch_size=5000):   # small batches: big nested peak lists (fix of version 1)
    t = pa.Table.from_batches([batch])
    ik = pc.utf8_slice_codeunits(t["inchikey"], 0, 14)
    mask = pa.array([x not in tr14 for x in ik.to_pylist()])
    t = t.filter(mask)
    if t.num_rows:
        w = w or pq.ParquetWriter("/kaggle/working/e180_not_in_train.parquet", t.schema)
        w.write_table(t); kept += t.num_rows
if w: w.close()
os.remove(PQ)
print("kept rows", kept, flush=True)
