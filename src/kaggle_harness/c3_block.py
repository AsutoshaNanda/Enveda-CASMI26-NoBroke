"""Class 3 block (Q01b step 2, logs/q01b-design.md, lesson L30): remove the practice answers from the database
candidate stores in the redirect folder FARM, so that a practice molecule becomes class 3 (its answer is in no database).

The design said "set the mass to 99,999 Da". That breaks p509: it asserts that some mass arrays are sorted.
So the block keeps every row, every row count and the sort order:
  offset store (PubChem tier, supplements): the answer SMILES bytes become 'CCC...C' of the same length
                 (a valid alkane with a wrong mass, so a mass or formula check drops it; offsets stay the same).
  object, pickle and table stores: the answer row becomes an exact copy of its nearest non-answer row in mass
                 order (every row-aligned array and column), so it is only a duplicate of a real decoy.
  sibling arrays: each <prefix>*.npy (pickle store) or *.npy in the same folder (table store) with 1 row per store
                 row gets the same row copy; an offset array (rows + 1) is rebuilt with its buffer.
  MANIFEST.json: a checksum list that names a changed file gets the new checksum.
The virtual-structure table (casmi26-vt0) is not changed: it is the method under test.
Every changed file is a real copy in FARM; the original dataset files are read-only and stay unchanged.
CSV tables (lesson L33): the same row copy, with every value kept as text.
run() (lesson L33) replaces the full probe after the block (4.7 h of CPU time, and the answer list made the notebook
too large). The probe already found every answer row. So run() proves that the inputs are the probed ones (the row
count of every probed store, and a sha256 of the text of the hit rows), blocks, and then checks each hit row again.
"""
import hashlib
import json
import os
import pickle
import shutil

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq


def _real(path):
    """Replace the link at path with a real copy of its target, so that it can be changed."""
    if os.path.islink(path):
        src = os.path.realpath(path)
        tmp = path + ".c3tmp"
        shutil.copyfile(src, tmp)
        os.replace(tmp, path)
    return path


def _save_npy(path, arr):
    _real(path)
    with open(path + ".c3tmp", "wb") as f:
        np.save(f, arr, allow_pickle=arr.dtype == object)
    os.replace(path + ".c3tmp", path)


def donors(mass, rows):
    """For each blocked row: the nearest row in mass order that is not blocked (prefer the lower side)."""
    mass = np.asarray(mass, dtype=np.float64)
    order = np.argsort(np.where(np.isfinite(mass), mass, np.inf), kind="stable")
    pos = np.empty(len(order), np.int64)
    pos[order] = np.arange(len(order))
    blocked = set(int(r) for r in rows)
    out = {}
    for r in sorted(blocked):
        p = pos[r]
        cand = None
        for step in range(1, len(order)):
            for q in (p - step, p + step):
                if 0 <= q < len(order) and int(order[q]) not in blocked:
                    cand = int(order[q])
                    break
            if cand is not None:
                break
        assert cand is not None, "no donor row"
        out[r] = cand
    return out


def _copy_rows_npy(path, n, mapping, changed):
    """A sibling .npy with n rows: row r := row d. With n + 1 rows and a name *off.npy: rebuild with its buffer."""
    a = np.load(path, mmap_mode="r", allow_pickle=False)
    if a.shape[:1] == (n,):
        b = np.array(a)
        for r, d in mapping.items():
            b[r] = b[d]
        _save_npy(path, b)
        changed.append(path)
        return True
    if a.shape == (n + 1,) and path.endswith("off.npy"):
        pre = path[: -len("off.npy")]
        bufs = [os.path.join(os.path.dirname(path), f) for f in os.listdir(os.path.dirname(path))
                if os.path.join(os.path.dirname(path), f).startswith(pre) and f.endswith(".npy")
                and os.path.join(os.path.dirname(path), f) != path]
        bufs = [p for p in bufs if np.load(p, mmap_mode="r").shape[:1] == (int(a[-1]),)]
        if len(bufs) != 1:
            raise RuntimeError(f"offset array {path}: {len(bufs)} buffers of length {int(a[-1])}")
        buf = np.load(bufs[0], mmap_mode="r")
        src = [(int(a[mapping.get(i, i)]), int(a[mapping.get(i, i) + 1])) for i in range(n)]
        parts = [buf[x:y] for x, y in src]
        new_buf = np.concatenate(parts) if parts else buf[:0]
        new_off = np.zeros(n + 1, a.dtype)
        new_off[1:] = np.cumsum([y - x for x, y in src])
        _save_npy(bufs[0], np.asarray(new_buf))
        _save_npy(path, new_off)
        changed += [bufs[0], path]
        return True
    return False


def block_offset(pre, rows, changed):
    off = np.load(pre + "off.npy", mmap_mode="r")
    path = _real(pre + "smiles.npy")
    buf = np.load(path, mmap_mode="r+")
    for r in rows:
        a, b = int(off[r]), int(off[r + 1])
        buf[a:b] = np.frombuffer(b"C" * (b - a), np.uint8)
    buf.flush()
    del buf
    changed.append(path)


def block_object(pre, rows, changed):
    mass = np.load(pre + "mass.npy")
    s = np.load(pre + "smiles.npy", allow_pickle=True)
    m = donors(mass, rows)
    for r, d in m.items():
        s[r] = s[d]
        mass[r] = mass[d]
    _save_npy(pre + "smiles.npy", s)
    _save_npy(pre + "mass.npy", mass)
    changed += [pre + "smiles.npy", pre + "mass.npy"]
    return m


def block_pickle(pre, rows, changed):
    mass = np.load(pre + "mass.npy")
    n = len(mass)
    meta = pickle.load(open(pre + "meta.pkl", "rb"))
    m = donors(mass, rows)
    for k in list(meta.keys()):
        v = meta[k]
        if hasattr(v, "__len__") and not isinstance(v, (str, bytes)) and len(v) == n:
            if isinstance(v, list):
                v = list(v)
                for r, d in m.items():
                    v[r] = v[d]
            else:
                v = np.array(v, copy=True)
                for r, d in m.items():
                    v[r] = v[d]
            meta[k] = v
    _real(pre + "meta.pkl")
    with open(pre + "meta.pkl.c3tmp", "wb") as f:
        pickle.dump(meta, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(pre + "meta.pkl.c3tmp", pre + "meta.pkl")
    changed.append(pre + "meta.pkl")
    d = os.path.dirname(pre)
    for f in sorted(os.listdir(d)):
        p = os.path.join(d, f)
        if p.startswith(pre) and f.endswith(".npy") and p != pre + "meta.pkl":
            _copy_rows_npy(p, n, m, changed)
    return m


def block_csv(path, rows, changed):
    import pandas as pd
    comp = "gzip" if path.endswith(".gz") else None
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    mcol = next((c for c in df.columns for m in MASS_COLS if c.lower() == m), None)
    mass = pd.to_numeric(df[mcol], errors="coerce").values if mcol else np.arange(len(df), dtype=np.float64)
    m = donors(mass, rows)
    idx = np.arange(len(df))
    for r, d in m.items():
        idx[r] = d
    _real(path)
    df.iloc[idx].to_csv(path + ".c3tmp", index=False, compression=comp)
    os.replace(path + ".c3tmp", path)
    changed.append(path)
    d = os.path.dirname(path)
    for f in sorted(os.listdir(d)):
        if f.endswith(".npy"):
            _copy_rows_npy(os.path.join(d, f), len(df), m, changed)
    return m


def block_table(path, rows, mass_col, changed):
    t = pq.read_table(path)
    n = t.num_rows
    mass = np.asarray(t.column(mass_col).to_numpy(zero_copy_only=False), dtype=np.float64) if mass_col else np.arange(n, dtype=np.float64)
    m = donors(mass, rows)
    idx = np.arange(n)
    for r, d in m.items():
        idx[r] = d
    t2 = t.take(pa.array(idx))
    _real(path)
    pq.write_table(t2, path + ".c3tmp")
    os.replace(path + ".c3tmp", path)
    changed.append(path)
    d = os.path.dirname(path)
    for f in sorted(os.listdir(d)):
        p = os.path.join(d, f)
        if f.endswith(".npy"):
            _copy_rows_npy(p, n, m, changed)
    return m


def fix_manifests(farm, changed, report):
    """A MANIFEST.json with a 'files' map {relative path: sha256}: update the checksum of each changed file."""
    changed = [os.path.abspath(c) for c in changed]
    for d, _, fs in os.walk(farm):
        if "MANIFEST.json" not in fs:
            continue
        mp = os.path.join(d, "MANIFEST.json")
        try:
            man = json.load(open(mp))
        except Exception:
            continue
        files = man.get("files") if isinstance(man, dict) else None
        if not isinstance(files, dict):
            continue
        hit = False
        for rel_ in list(files):
            tail = rel_[len("code/"):] if rel_.startswith("code/") else rel_
            for c in changed:
                if c.endswith(os.sep + tail):
                    h = hashlib.sha256(open(c, "rb").read()).hexdigest()
                    if files[rel_] != h:
                        files[rel_] = h
                        hit = True
                        report.append(f"MANIFEST {mp}: new checksum for {rel_}")
        if hit:
            _real(mp)
            open(mp + ".c3tmp", "w").write(json.dumps(man, indent=1))
            os.replace(mp + ".c3tmp", mp)


MASS_COLS = ("monoisotopic_mass", "exact_mass", "neutral_mono_mass", "mono_mass", "neutral_mass", "mass", "exactmass")


def _mass_col(path):
    names = pq.ParquetFile(path).schema_arrow.names
    return next((c for c in names for m in MASS_COLS if c.lower() == m), None)


def apply(farm, hits):
    """hits: list of [store, kind, row] (store = path relative to /kaggle/input, as in the probe hits.csv).
    Returns a report dict."""
    by = {}
    for store, kind, row in hits:
        if "casmi26-vt" in store.lower():
            continue
        by.setdefault((store, kind), set()).add(int(row))
    changed, notes, done = [], [], {}
    for (store, kind), rows in sorted(by.items()):
        p = os.path.join(str(farm), store.lstrip("/"))
        rows = sorted(rows)
        if kind == "offset":
            block_offset(p[: -len("mass.npy")], rows, changed)
        elif kind == "object":
            block_object(p[: -len("mass.npy")], rows, changed)
        elif kind == "pickle" and p.endswith("mass.npy"):
            block_pickle(p[: -len("mass.npy")], rows, changed)
        elif kind == "table" and p.endswith(".parquet"):
            block_table(p, rows, _mass_col(p), changed)
        elif kind == "table" and (p.endswith(".csv") or p.endswith(".csv.gz")):
            block_csv(p, rows, changed)
        else:
            raise RuntimeError(f"c3 block: no method for {kind} store {store}")
        done[store] = len(rows)
    fix_manifests(str(farm), changed, notes)
    return {"stores_blocked": done, "rows_blocked": int(sum(done.values())),
            "files_changed": sorted(set(c.replace(str(farm), "") for c in changed)), "notes": notes}


def _cols(p):
    if p.endswith(".parquet"):
        return pq.ParquetFile(p).schema_arrow.names
    import pandas as pd
    return list(pd.read_csv(p, nrows=0).columns)


def _col(p, c):
    """1 column as the probe reads it: parquet values with str(), CSV values with pandas astype(str)."""
    if p.endswith(".parquet"):
        return [str(x) for x in pq.read_table(p, columns=[c]).column(c).to_pylist()]
    import pandas as pd
    return pd.read_csv(p, usecols=[c])[c].astype(str).tolist()


def store_rows(p, kind):
    """The row count of a store, counted as the probe counts it."""
    if p.endswith("mass.npy"):
        return int(np.load(p, mmap_mode="r").shape[0])
    if p.endswith(".parquet"):
        return int(pq.ParquetFile(p).metadata.num_rows)
    if p.endswith(".pkl"):
        obj = pickle.load(open(p, "rb"))
        if hasattr(obj, "columns"):
            return int(len(obj))
        return int(len(next(v for k, v in obj.items() if isinstance(k, str) and "smiles" in k.lower())))
    return int(len(_col(p, _cols(p)[0])))


def texts(p, kind, rows, ik=None):
    """The probe's view of each hit row: its SMILES text. A row that the probe found by its InChIKey gives 'IK:1'
    if its InChIKey block is the expected one, else 'IK:0:<block>'."""
    ik = {int(k): str(v) for k, v in (ik or {}).items()}
    rows = [int(r) for r in rows]
    if kind == "offset":
        pre = p[: -len("mass.npy")]
        off = np.load(pre + "off.npy", mmap_mode="r")
        buf = np.load(pre + "smiles.npy", mmap_mode="r")
        return [bytes(buf[int(off[r]):int(off[r + 1])]).decode("ascii", "replace") for r in rows]
    if kind == "object":
        sm = np.load(p[: -len("mass.npy")] + "smiles.npy", allow_pickle=True)
        return [sm[r].decode() if isinstance(sm[r], bytes) else str(sm[r]) for r in rows]
    if kind == "pickle" and p.endswith("mass.npy"):
        meta = pickle.load(open(p[: -len("mass.npy")] + "meta.pkl", "rb"))
        sm, ks = meta["smiles"], meta.get("keys", [])
    elif kind == "table":
        cols = _cols(p)
        sc = next((c for c in cols if "smiles" in c.lower()), None)
        ic = next((c for c in cols if "inchikey" in c.lower()), None)
        sm = _col(p, sc) if sc and any(r not in ik for r in rows) else []
        ks = _col(p, ic) if ic and ik else []
    else:
        raise RuntimeError(f"c3 check: no method for {kind} store {p}")
    out = []
    for r in rows:
        if r in ik:
            v = str(ks[r])[:14] if r < len(ks) else ""
            out.append("IK:1" if v == ik[r] else "IK:0:" + v)
        else:
            out.append(str(sm[r]))
    return out


def run(farm, c3):
    """c3: {"stores": [[store, kind, rows], ...] (all probed stores), "hits": {store: {"kind", "rows", "ik", "sha"}}
    (database stores only), "vt_rows": n}. Stops if the inputs differ from the probe run. Returns the report."""
    farm = str(farm)
    j = lambda st: os.path.join(farm, st.lstrip("/"))
    drift = []
    for st, kind, n in c3["stores"]:
        try:
            m = store_rows(j(st), kind)
        except Exception as e:
            m = f"error {type(e).__name__}"
        if m != int(n):
            drift.append(f"{st}: {m} rows, the probe saw {n}")
    before = {}
    for st, h in c3["hits"].items():
        try:
            before[st] = texts(j(st), h["kind"], h["rows"], h.get("ik"))
        except Exception as e:
            drift.append(f"{st}: error {type(e).__name__}: {e}"[:300])
            continue
        if hashlib.sha256("\n".join(before[st]).encode()).hexdigest() != h["sha"]:
            drift.append(f"{st}: the hit rows differ from the probe run")
    if drift:
        raise RuntimeError("c3: the inputs differ from the probe run (a new dataset version?): " + "; ".join(drift[:8]))
    rep = apply(farm, [[st, h["kind"], r] for st, h in c3["hits"].items() for r in h["rows"]])
    old = set(x for v in before.values() for x in v)
    left = []
    for st, h in c3["hits"].items():
        after = texts(j(st), h["kind"], h["rows"], h.get("ik"))
        left += [[st, int(r)] for r, x in zip(h["rows"], after) if x in old]
    rep.update(class3_candidates_left=len(left), class3_left_rows=left[:20],
               class3_hits_before=int(sum(len(h["rows"]) for h in c3["hits"].values())),
               class3_vt_rows=int(c3.get("vt_rows", 0)), stores_checked=len(c3["stores"]),
               check="L33: probed row counts and hit-row sha256 before the block; hit-row text after it")
    return rep
