"""Build a Kaggle harness notebook that runs a public pipeline notebook on 1 practice suite.

What it changes in OUR copy of the public notebook (the original stays unchanged):
  1. It puts the harness cell (harness_cell.py) in front.
  2. It rewrites every '/kaggle/input' to the redirect folder FARM, in all code layers: the cells,
     the code strings inside the cells, and the embedded base64 notebook (FROZEN_B64).
  3. The notebook pins its code with SHA-256 checksums. For each changed piece of code, it replaces the
     old checksum with the new one. Then it CHECKS that no old checksum is left, and that each pinned
     checksum matches a piece of code again.
  4. It adds a last cell that copies submission.csv to /kaggle/working/harness/.
Run: python src/kaggle_harness/build_harness.py --source notebooks/p509 --suite slow0 --owner USER
"""
import argparse
import ast
import base64
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.abspath(__file__))
OLD = "/kaggle/input"
FARM = "/tmp/inp"
HEX = re.compile(r"\b[0-9a-f]{64}\b")
COMPETITION = "enveda-CASMI26-molecule-id-mass-spectra"
PACK = "casmi-valid-pack"


def sha(s):
    return hashlib.sha256(s.encode("utf-8") if isinstance(s, str) else s).hexdigest()


def code_strings(code, depth=0):
    """All string constants in a piece of Python code, and in code strings inside them (recursive)."""
    out = []
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return out
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and len(node.value) > 20:
            out.append(node.value)
            if depth < 3 and "\n" in node.value:
                out += code_strings(node.value, depth + 1)
    return out


def frozen_literal(cell_src):
    tree = ast.parse(cell_src)
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "FROZEN_B64":
            return node.value.value
    return None


def rewrite(text, hexmap):
    text = text.replace(OLD, FARM)
    for o, n in hexmap.items():
        text = text.replace(o, n)
    return text


def build_hexmap(strings, hexmap):
    """Old checksum -> new checksum for each code string that the rewrite changes. Iterate to a fixed point,
    because a string can hold the checksum of another string."""
    for _ in range(5):
        changed = False
        for s in strings:
            n = rewrite(s, hexmap)
            if n != s:
                for o_h, n_h in ((sha(s), sha(n)), (sha(s + "\n"), sha(n + "\n"))):
                    if hexmap.get(o_h) != n_h:
                        hexmap[o_h] = n_h
                        changed = True
        if not changed:
            break
    return hexmap


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, help="folder with the public notebook and kernel-metadata.json")
    ap.add_argument("--suite", required=True)
    ap.add_argument("--owner", required=True, help="your Kaggle user name (the owner of the private pack)")
    ap.add_argument("--name", default=None)
    ap.add_argument("--c3-hits", default=None, help="hits.csv of the class 3 probe (stores.csv in the same folder): "
                    "block these rows (class 3 suite, lessons L30, L33)")
    a = ap.parse_args()

    src_dir = os.path.join(ROOT, a.source) if not os.path.isabs(a.source) else a.source
    meta = json.load(open(os.path.join(src_dir, "kernel-metadata.json")))
    nb_path = os.path.join(src_dir, meta["code_file"])
    nb = json.load(open(nb_path))
    cells = [c for c in nb["cells"] if c["cell_type"] == "code"]
    srcs = ["".join(c["source"]) for c in cells]

    # ---- the embedded notebook (FROZEN_B64)
    hexmap = {}
    fi = next((i for i, s in enumerate(srcs) if "FROZEN_B64" in s and frozen_literal(s)), None)
    frozen_old_b64 = frozen_literal(srcs[fi]) if fi is not None else None
    if frozen_old_b64:
        f_bytes = base64.b64decode(frozen_old_b64)
        f_nb = json.loads(f_bytes)
        f_strings = []
        for c in f_nb["cells"]:
            if c["cell_type"] == "code":
                f_strings += code_strings("".join(c["source"]))
        build_hexmap(f_strings, hexmap)
        f_new_text = rewrite(f_bytes.decode("utf-8"), hexmap)
        f_new_bytes = f_new_text.encode("utf-8")
        hexmap[sha(f_bytes)] = sha(f_new_bytes)
        frozen_new_b64 = base64.b64encode(f_new_bytes).decode("ascii")
    # ---- the outer cells
    o_strings = []
    for s in srcs:
        o_strings += [x for x in code_strings(s) if x != frozen_old_b64]
    build_hexmap(o_strings, hexmap)
    new_srcs = []
    for s in srcs:
        if frozen_old_b64 and frozen_old_b64 in s:
            s = s.replace(frozen_old_b64, "@@FROZEN@@")
        s = rewrite(s, hexmap)
        if frozen_old_b64:
            s = s.replace("@@FROZEN@@", frozen_new_b64)
        new_srcs.append(s)

    # ---- checks
    all_new = "\n".join(new_srcs) + (base64.b64decode(frozen_new_b64).decode() if frozen_old_b64 else "")
    problems = []
    left = [h for h in hexmap if h in all_new and hexmap[h] != h]
    if left:
        problems.append(f"{len(left)} old checksums are still in the notebook")
    if OLD in all_new:
        problems.append(f"'{OLD}' is still in the notebook ({all_new.count(OLD)} times)")
    old_all = "\n".join(srcs) + (base64.b64decode(frozen_old_b64).decode() if frozen_old_b64 else "")
    pinned_old = set(HEX.findall(old_all))
    known_old = {sha(x) for x in o_strings} | {sha(x + "\n") for x in o_strings}
    if frozen_old_b64:
        known_old |= {sha(base64.b64decode(frozen_old_b64))} | {sha(x) for x in f_strings} | {sha(x + "\n") for x in f_strings}
    pinned_code_old = pinned_old & known_old          # checksums in the notebook that pin a piece of its own code
    n_strings = o_strings + (f_strings if frozen_old_b64 else [])
    new_strings_hash = set()
    for s in new_srcs:
        for x in code_strings(s):
            new_strings_hash |= {sha(x), sha(x + "\n")}
    if frozen_old_b64:
        fb = base64.b64decode(frozen_new_b64)
        new_strings_hash.add(sha(fb))
        for c in json.loads(fb)["cells"]:
            if c["cell_type"] == "code":
                for x in code_strings("".join(c["source"])):
                    new_strings_hash |= {sha(x), sha(x + "\n")}
    pinned_new = {hexmap.get(h, h) for h in pinned_code_old}
    unmatched = pinned_new - new_strings_hash
    if unmatched:
        problems.append(f"{len(unmatched)} code checksums match no code after the rewrite")

    # ---- harness cells
    c3 = None
    if a.c3_hits:
        sys.path.insert(0, HERE)
        import c3_payload
        c3 = c3_payload.make(a.c3_hits, os.path.join(ROOT, "data/work/export/casmi-valid-pack/holdout_inchikey14.csv"),
                             open(os.path.join(HERE, "c3_block.py")).read(),
                             attached=meta.get("dataset_sources"))
    hcell = open(os.path.join(HERE, "harness_cell.py")).read().replace("__SUITE__", a.suite).replace("__FARM__", FARM)
    hcell = hcell.replace("__C3__", repr(c3))
    last = ("# ── HARNESS: copy the answers of the practice suite ──\n"
            "import shutil as _h_sh, json as _h_js, time as _h_tm\n"
            "from pathlib import Path as _H_P\n"
            "_h_o = _H_P('/kaggle/working/harness'); _h_s = _H_P('/kaggle/working/submission.csv')\n"
            "if _h_s.exists(): _h_sh.copy(_h_s, _h_o / f'submission_{SUITE}.csv')\n"
            "# stage files (answer lists before each layer) and VT lists, for the layer-history check (lesson L27)\n"
            "(_h_o / 'stages').mkdir(exist_ok=True)\n"
            "for _h_f in list(_H_P('/kaggle/working').glob('submission_pre_*.csv')) + [_H_P('/kaggle/working') / n for n in ('submission_reference.csv', 'submission_public0466.csv', 'baseline_submission.csv', 'vt_lists.json')]:\n"
            "    if _h_f.exists(): _h_sh.copy(_h_f, _h_o / 'stages' / _h_f.name)\n"
            "_h_m = _h_js.loads((_h_o / 'harness_manifest.json').read_text())\n"
            "_h_m['total_seconds'] = round(_h_tm.time() - _H_T0, 1); _h_m['submission_found'] = _h_s.exists()\n"
            "(_h_o / 'harness_manifest.json').write_text(_h_js.dumps(_h_m, indent=1)); print(_h_m)\n")
    k = 0
    for c in nb["cells"]:
        if c["cell_type"] == "code":
            c["source"] = new_srcs[k]
            c["outputs"], c["execution_count"] = [], None
            k += 1
    mk = lambda s: {"cell_type": "code", "metadata": {}, "source": s, "outputs": [], "execution_count": None}
    # Kaggle refuses a notebook source of about 1 MB or more: keep only the code cells (the text cells
    # explain the method, the original notebook keeps them) and write the file in compact form.
    note = {"cell_type": "markdown", "metadata": {}, "source":
            f"Validation harness copy of {meta.get('id', 'the public notebook')} for practice suite {a.suite}. "
            "The text cells are removed (size limit); read the original notebook for the method."}
    nb["cells"] = [note, mk(hcell)] + [c for c in nb["cells"] if c["cell_type"] == "code"] + [mk(last)]

    name = a.name or f"casmi-harness-{os.path.basename(src_dir.rstrip('/'))}-{a.suite}"
    out_dir = os.path.join(ROOT, "notebooks", name)
    os.makedirs(out_dir, exist_ok=True)
    code_file = f"{name}.ipynb"
    json.dump(nb, open(os.path.join(out_dir, code_file), "w"), separators=(",", ":"))
    size = os.path.getsize(os.path.join(out_dir, code_file))
    if size >= 1_000_000:
        problems.append(f"the notebook is {size:,} bytes; Kaggle can refuse 1 MB or more")
    new_meta = {"id": f"{a.owner}/{name}", "title": name, "code_file": code_file, "language": "python",
                "kernel_type": "notebook", "is_private": True, "enable_gpu": True, "enable_tpu": False,
                "enable_internet": False,
                "dataset_sources": list(meta.get("dataset_sources", [])) + [f"{a.owner}/{PACK}"],
                "competition_sources": [COMPETITION], "kernel_sources": list(meta.get("kernel_sources", [])),
                "model_sources": list(meta.get("model_sources", []))}
    # keep the software image and the machine of the original run (the pipeline expects them; audit 28 Nov)
    for key in ("docker_image", "machine_shape", "keywords"):
        if key in meta:
            new_meta[key] = meta[key]
    json.dump(new_meta, open(os.path.join(out_dir, "kernel-metadata.json"), "w"), indent=1)
    report = {"notebook": os.path.relpath(os.path.join(out_dir, code_file), ROOT), "suite": a.suite,
              "path_rewrites": old_all.count(OLD), "checksums_replaced": sum(1 for h in hexmap if h in old_all),
              "code_checksums_pinned": len(pinned_code_old), "bytes": size, "problems": problems}
    print(json.dumps(report, indent=1))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
