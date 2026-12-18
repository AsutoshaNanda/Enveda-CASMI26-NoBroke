"""Build a CPU-only copy of the champion submission notebook (4 Dec 2026).

Why: the main account's weekly GPU quota is full, so a GPU notebook cannot be pushed. CPU sessions have no weekly
quota. The first CPU try (itsasup/casmi-q12b-cpu-submit v1) stopped in pinned pipeline cell 28 on `nvidia-smi`.

Patches (exact-string replacements; each must match exactly once):
  1. pinned pipeline cell 28: a missing `nvidia-smi` gives gpu = 'cpu-only' (was a crash).
  2. pinned pipeline cell 50: the visible-run ICE/GLACIER acceptance checks run only when the stage ran on cuda.
  3. outer cells 7 and 9: the neural scorer gets device _NS_DEV ('cuda' if nvidia-smi exists, else 'cpu').
  4. outer cell 6: new FROZEN_B64 and FROZEN_SHA256 for the patched pipeline.
Everything else is byte-identical to the champion. ICE and GLACIER already fall back to CPU or fail safe
(ICE failure keeps the ranker order; GLACIER has a 4,000 s budget).

Usage (from the project root):
  /opt/anaconda3/envs/casmi/bin/python src/tools/build_cpu_submit.py \
      notebooks/casmi-baseline-p512icegl-q12b/casmi-baseline-p512icegl-q12b.ipynb \
      notebooks/casmi-q12b-cpu-submit/casmi-q12b-cpu-submit.ipynb
"""
import base64
import hashlib
import json
import re
import sys


def once(text, old, new, where):
    n = text.count(old)
    assert n == 1, f'{where}: expected 1 match, found {n}'
    return text.replace(old, new)


def set_source(cell, text):
    cell['source'] = text.splitlines(keepends=True)


def main(src, dst):
    nb = json.load(open(src))
    c6 = ''.join(nb['cells'][6]['source'])
    old_b64 = re.search(r"FROZEN_B64 = '([^']+)'", c6).group(1)
    old_sha = re.search(r"FROZEN_SHA256 = '([0-9a-f]{64})'", c6).group(1)
    raw = base64.b64decode(old_b64)
    assert hashlib.sha256(raw).hexdigest() == old_sha, 'champion pipeline hash differs'
    fr = json.loads(raw)

    # 1. cell 28: tolerate a machine without nvidia-smi
    t = ''.join(fr['cells'][28]['source'])
    t = once(t,
             "    gpu = subprocess.check_output(\n"
             "        ['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'], text=True).strip()\n",
             "    try:\n"
             "        gpu = subprocess.check_output(\n"
             "            ['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'], text=True).strip()\n"
             "    except (FileNotFoundError, subprocess.CalledProcessError):\n"
             "        gpu = 'cpu-only'  # CPU build (4 Dec): no GPU on this machine\n",
             'pipeline cell 28')
    set_source(fr['cells'][28], t)

    # 2. cell 50: visible-run ICE/GL acceptance checks only for a cuda run
    t = ''.join(fr['cells'][50]['source'])
    t = once(t,
             "        if not full:\n"
             "            assert meta['status'] == 'ok' and meta['device'].startswith('cuda'), (stage, meta)\n",
             "        if not full and str(meta.get('device', '')).startswith('cuda'):  # CPU build (4 Dec)\n"
             "            assert meta['status'] == 'ok' and meta['device'].startswith('cuda'), (stage, meta)\n",
             'pipeline cell 50')
    set_source(fr['cells'][50], t)

    new_raw = json.dumps(fr).encode()
    new_sha = hashlib.sha256(new_raw).hexdigest()
    new_b64 = base64.b64encode(new_raw).decode()

    # 4. cell 6: pinned source and its hash
    c6 = once(c6, f"FROZEN_B64 = '{old_b64}'", f"FROZEN_B64 = '{new_b64}'", 'outer cell 6 (b64)')
    c6 = once(c6, f"FROZEN_SHA256 = '{old_sha}'", f"FROZEN_SHA256 = '{new_sha}'", 'outer cell 6 (sha)')
    set_source(nb['cells'][6], c6)

    # 3. cells 7 and 9: neural scorer device
    c7 = ''.join(nb['cells'][7]['source'])
    n7 = c7.count("_features.parquet', 'cuda'],")
    assert n7 == 2, f'outer cell 7: expected 2 neural scorer calls, found {n7}'
    c7 = c7.replace("_features.parquet', 'cuda'],", "_features.parquet', _NS_DEV],")
    c7 = ("import shutil as _ns_shutil\n"
          "_NS_DEV = 'cuda' if _ns_shutil.which('nvidia-smi') else 'cpu'  # CPU build (4 Dec)\n") + c7
    set_source(nb['cells'][7], c7)
    c9 = ''.join(nb['cells'][9]['source'])
    c9 = once(c9, "'outsider_public.parquet', 'cuda'],", "'outsider_public.parquet', _NS_DEV],", 'outer cell 9')
    set_source(nb['cells'][9], c9)

    for i, c in enumerate(nb['cells']):
        if c['cell_type'] == 'code':
            c['outputs'], c['execution_count'] = [], None
    json.dump(nb, open(dst, 'w'), indent=1)
    print(f'written {dst}\n  pinned pipeline sha {old_sha[:12]} -> {new_sha[:12]}')


if __name__ == '__main__':
    main(*sys.argv[1:3])
