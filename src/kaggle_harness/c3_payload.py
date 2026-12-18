"""Build the class 3 block data for the harness cell from a probe run (lesson L33).

The data is small and compressed, so the harness notebook stays below 1 MB. It holds no answer structure:
only store paths, row numbers, row counts, sha256 values and, for a row found by InChIKey, its 14-letter block.
Used by build_harness.py (--c3-hits) and test_c3.py.
"""
import base64
import hashlib
import json
import lzma
import os

import pandas as pd


def make(hits_csv, ik_csv, block_src, attached=None):
    """hits_csv: hits.csv of the probe (stores.csv must be in the same folder).
    ik_csv: metric_key -> inchikey14 list; the first row of each key is used, as build_c3_probe.py does.
    attached: the dataset_sources of the notebook ("owner/slug"). A store of a dataset that the notebook does not
    attach is left out (Q14: the no-VT notebook has no casmi26-vt0), because the notebook cannot read it and the
    store check would stop the run. A left-out store with database hits is an error (the block would be incomplete)."""
    h = pd.read_csv(hits_csv, dtype=str, keep_default_na=False)
    s = pd.read_csv(os.path.join(os.path.dirname(hits_csv), "stores.csv"))
    if attached is not None:
        ds = lambda st: "/".join(st.strip("/").split("/")[1:3]) if st.startswith("/datasets/") else None
        keep = set(attached)
        s = s[s["store"].map(lambda st: ds(st) is None or ds(st) in keep)]
        gone = h[h["store"].map(lambda st: ds(st) is not None and ds(st) not in keep)]
        bad = gone[~gone["store"].str.contains("casmi26-vt", case=False)]
        assert bad.empty, f"database hits in stores the notebook does not attach: {sorted(set(bad['store']))}"
        h = h[~h.index.isin(gone.index)]
    ikm = dict(pd.read_csv(ik_csv).drop_duplicates("metric_key")[["metric_key", "inchikey14"]].values)
    vt = h["store"].str.contains("casmi26-vt", case=False)
    hits = {}
    for st, d in h[~vt].groupby("store", sort=True):
        d = d.assign(row=d["row"].astype(int))
        # 1 row can be found twice (by SMILES and by InChIKey): keep the SMILES record
        d = d.sort_values(["row", "by"], ascending=[True, False]).drop_duplicates("row")
        ik = {str(r): ikm[k] for r, k, b in zip(d["row"], d["metric_key"], d["by"]) if b == "inchikey14"}
        tx = ["IK:1" if b == "inchikey14" else x for b, x in zip(d["by"], d["smiles"])]
        assert all(t for t in tx), f"{st}: a hit row without text"
        hits[st] = {"kind": d["kind"].iloc[0], "rows": d["row"].tolist(), "ik": ik,
                    "sha": hashlib.sha256("\n".join(tx).encode()).hexdigest()}
    obj = {"stores": s[["store", "kind", "rows"]].values.tolist(), "hits": hits,
           "vt_rows": int(vt.sum()), "block_src": block_src}
    raw = json.dumps(obj, separators=(",", ":"), default=int).encode()
    return base64.b85encode(lzma.compress(raw, preset=9 | lzma.PRESET_EXTREME)).decode()


def load(text):
    """The inverse of make (the harness cell does the same in 1 line)."""
    return json.loads(lzma.decompress(base64.b85decode(text)))
