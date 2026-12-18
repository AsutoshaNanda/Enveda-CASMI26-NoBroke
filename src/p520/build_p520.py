"""Build our copies of the public 0.520 notebook (kozykappa/casmi26-lb-0-520-v66ag-overlay-ice-gl), 3 Dec.

Why: the public base moved from 0.513 (p512icegl) to 0.520. Our own gain (lever B, +0.022 on practice) sits on the
old base. The 0.520 notebook runs the SAME pinned 0.465 inner pipeline (FROZEN sha d1e757c2b71b), so lever B is the
same 2-anchor patch as in src/q12/build_q12.py (cell 34 with remap 'none', cell 43 with the library gate on).

Steps:
  1. plain : unpack the lzma/base85 cells of the public notebook into plain code (same code, byte for byte).
             Optional --libgate gentle: apply lever B inside the pinned inner pipeline and re-pin its SHA-256.
  2. (then) src/kaggle_harness/build_harness.py --source notebooks/<name> --suite clean0 --owner itsasup
  3. pack  : pack the large code cells of a built notebook again (lzma + base85 + SHA-256 check), so that Kaggle
             accepts it (source limit about 1 MB). Colab runs the notebook as it is; packing changes no code.

  python src/p520/build_p520.py plain --src notebooks/p520 --libgate none   --name p520
  python src/p520/build_p520.py plain --src notebooks/p520 --libgate gentle --name p520-q12b
  python src/p520/build_p520.py pack  --nb notebooks/casmi-harness-p520-clean0
"""
import argparse
import base64
import hashlib
import json
import lzma
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src", "q12"))
import build_q12 as q12  # noqa: E402  (the lever anchors of 2 Dec, reused unchanged)

PACKED = re.compile(r"b85decode\('([^']+)'\)")
PACK_HEAD = "# Code cell stored losslessly (lzma + base85) to fit the Kaggle source-size limit.\n"


def unpack(src):
    if "_v66ag_body" not in src:
        return src
    body = lzma.decompress(base64.b85decode(PACKED.search(src).group(1)))
    want = re.search(r"hexdigest\(\) == '([0-9a-f]{64})'", src).group(1)
    assert hashlib.sha256(body).hexdigest() == want, "packed cell checksum differs"
    return body.decode("utf-8")


def pack(src, tag):
    body = src.encode("utf-8")
    blob = base64.b85encode(lzma.compress(body, preset=9 | lzma.PRESET_EXTREME)).decode("ascii")
    h = hashlib.sha256(body).hexdigest()
    return (PACK_HEAD + "import base64 as _pk_b64, lzma as _pk_lz, hashlib as _pk_hash\n"
            f"_pk_body = _pk_lz.decompress(_pk_b64.b85decode('{blob}'))\n"
            f"assert _pk_hash.sha256(_pk_body).hexdigest() == '{h}'\n"
            f"exec(compile(_pk_body, '{tag}', 'exec'), globals())\n")


def lever_b(src):
    m_b64 = re.search(r"^FROZEN_B64 = '([A-Za-z0-9+/=]+)'$", src, re.M)
    m_sha = re.search(r"^FROZEN_SHA256 = '([0-9a-f]{64})'$", src, re.M)
    raw = base64.b64decode(m_b64.group(1))
    assert hashlib.sha256(raw).hexdigest() == m_sha.group(1) == "d1e757c2b71b46e6e8a5777f14302a4737d0fdbcd56d8365093c039b93c5fd88"
    fz = json.loads(raw)
    s34, s43 = "".join(fz["cells"][34]["source"]), "".join(fz["cells"][43]["source"])
    assert s34.count(q12.OLD_34) == 1 and s43.count(q12.OLD_43) == 1, "anchors changed"
    s34 = q12.REMAP_FN.replace("__MODE__", repr("none")) + s34.replace(q12.OLD_34, q12.NEW_34)
    s43 = "Q12_LIBGATE = True\n" + s43.replace(q12.OLD_43, q12.NEW_43)
    compile(s34, "cell34", "exec"); compile(s43, "cell43", "exec")
    fz["cells"][34]["source"], fz["cells"][43]["source"] = s34, s43
    new_raw = json.dumps(fz).encode("utf-8")
    new_sha = hashlib.sha256(new_raw).hexdigest()
    src = src.replace(m_b64.group(0), "FROZEN_B64 = '" + base64.b64encode(new_raw).decode() + "'")
    src = src.replace(m_sha.group(0), f"FROZEN_SHA256 = '{new_sha}'")
    assert src.count(new_sha) == 1
    return src, new_sha


def cmd_plain(a):
    src_dir = os.path.join(ROOT, a.src)
    meta = json.load(open(os.path.join(src_dir, "kernel-metadata.json")))
    nb = json.load(open(os.path.join(src_dir, meta["code_file"])))
    n_unpacked, fsha = 0, None
    for c in nb["cells"]:
        if c["cell_type"] != "code":
            continue
        s = "".join(c["source"])
        u = unpack(s)
        n_unpacked += u != s
        if a.libgate == "gentle" and "FROZEN_B64 = '" in u:
            u, fsha = lever_b(u)
        compile(u, "cell", "exec")
        c["source"], c["outputs"], c["execution_count"] = u, [], None
    if a.libgate == "gentle":
        assert fsha, "no pinned inner pipeline found"
    note = (f"**Our copy ({a.name}) of {meta['id']}**: packed cells unpacked ({n_unpacked}); lever B = `{a.libgate}`"
            + (f" (inner pipeline re-pinned to {fsha[:12]})" if fsha else "") + ". See src/p520/build_p520.py.")
    nb["cells"].insert(0, {"cell_type": "markdown", "metadata": {}, "source": note})
    out = os.path.join(ROOT, "notebooks", a.name)
    os.makedirs(out, exist_ok=True)
    fn = f"{a.name}.ipynb"
    json.dump(nb, open(os.path.join(out, fn), "w"), separators=(",", ":"))
    meta.update(id=f"itsasup/{a.name}-source", title=f"{a.name}-source", code_file=fn, is_private=True)
    meta.pop("id_no", None)
    json.dump(meta, open(os.path.join(out, "kernel-metadata.json"), "w"), indent=1)
    print(f"wrote notebooks/{a.name}/{fn}: {os.path.getsize(os.path.join(out, fn)):,} bytes, "
          f"{n_unpacked} cells unpacked, lever B {a.libgate}" + (f", inner sha {fsha[:12]}" if fsha else ""))


def cmd_pack(a):
    d = os.path.join(ROOT, a.nb)
    meta = json.load(open(os.path.join(d, "kernel-metadata.json")))
    p = os.path.join(d, meta["code_file"])
    nb = json.load(open(p))
    n = 0
    for i, c in enumerate(nb["cells"]):
        s = "".join(c["source"])
        if c["cell_type"] == "code" and len(s) > a.min_bytes and not s.startswith(PACK_HEAD):
            c["source"] = pack(s, f"cell_{i}")
            ns = {}
            exec(compile(c["source"].replace("exec(compile(", "_chk = (("), "chk", "exec"), ns)  # decode + checksum
            n += 1
    json.dump(nb, open(p, "w"), separators=(",", ":"))
    size = os.path.getsize(p)
    print(f"packed {n} cells: {a.nb} is {size:,} bytes")
    sys.exit(0 if size < 1_000_000 else 1)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("plain")
    p1.add_argument("--src", required=True)
    p1.add_argument("--libgate", choices=["none", "gentle"], required=True)
    p1.add_argument("--name", required=True)
    p2 = sub.add_parser("pack")
    p2.add_argument("--nb", required=True)
    p2.add_argument("--min-bytes", type=int, default=20000)
    a = ap.parse_args()
    cmd_plain(a) if a.cmd == "plain" else cmd_pack(a)


if __name__ == "__main__":
    main()
