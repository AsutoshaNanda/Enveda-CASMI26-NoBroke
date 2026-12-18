"""Build the Google Colab runner for the harness notebooks (notebooks/colab-harness/colab_harness.ipynb).

  /opt/anaconda3/envs/casmi/bin/python src/kaggle_harness/build_colab.py

Why: on 28 Nov the Kaggle T4 queue held our GPU runs for hours. Colab (H100 or A100) runs the SAME harness
notebooks. The runner copies the Kaggle input set of each method exactly (no extra datasets are visible), and it
installs the package versions of the pinned Kaggle image (read by the env probes, notebooks/env-probe/).
Torch stays the Colab version: an H100 needs a recent CUDA build. The run records every difference in env.json.

It also builds the private Kaggle dataset data/work/export/casmi-colab-harness/ (the 2 fixed harness notebooks
and the version pins). Colab downloads the notebooks from there.
"""
import json
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
METHODS = ["p509", "p505"]
SUITE = "slow0"
PIN_FROM = {}          # method -> method whose env probe gives the pins (same docker image); set by --pins-from
OUT_NAME = "colab_harness.ipynb"
OWNER = "itsasup"
HARNESS_DS = f"{OWNER}/casmi-colab-harness"
WANT = ("lightgbm", "matplotlib", "numpy", "pandas", "papermill", "psutil", "pyarrow", "scikit-learn", "scipy")


def load_sources_and_pins():
    sources, pins = {}, {}
    for m in METHODS:
        meta = json.load(open(os.path.join(ROOT, f"notebooks/casmi-harness-{m}-{SUITE}/kernel-metadata.json")))
        env = json.load(open(os.path.join(ROOT, f"notebooks/env-probe/casmi-envprobe-{PIN_FROM.get(m, m)}/out/env.json")))
        assert meta["machine_shape"] == "NvidiaTeslaT4" and meta["docker_image"], "harness metadata is not pinned"
        sources[m] = {"datasets": meta["dataset_sources"], "competitions": meta["competition_sources"],
                      "kernels": meta["kernel_sources"]}
        pins[m] = {"python": env["python"], "torch": env["torch"],
                   "pins": [p for p in env["pins"] if p.split("==")[0].lower() in WANT]}
        assert len(pins[m]["pins"]) == len(WANT), f"{m}: missing pins {pins[m]['pins']}"
    return sources, pins


def build_dataset(pins):
    d = os.path.join(ROOT, "data/work/export/casmi-colab-harness")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    for m in METHODS:
        src = os.path.join(ROOT, f"notebooks/casmi-harness-{m}-{SUITE}/casmi-harness-{m}-{SUITE}.ipynb")
        shutil.copy(src, os.path.join(d, f"casmi-harness-{m}-{SUITE}.ipynb"))
    json.dump(pins, open(os.path.join(d, "pins.json"), "w"), indent=1)
    json.dump({"title": "casmi-colab-harness", "id": HARNESS_DS, "licenses": [{"name": "CC0-1.0"}]},
              open(os.path.join(d, "dataset-metadata.json"), "w"), indent=1)
    return d


def md(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip("\n").splitlines(True)}


def code(text):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": text.strip("\n").splitlines(True)}


def build_notebook(sources, pins):
    cells = [
        md(f"""
# CASMI harness runs on Colab ({' and '.join(METHODS)}, practice suite {SUITE})

**What it does:** it downloads the inputs of each Kaggle harness notebook, installs the package versions of the
pinned Kaggle image, runs the notebook unchanged, and saves the result zip to Google Drive.

**Before you start:**
1. Select *Runtime > Change runtime type > H100 GPU* (or A100). Check the compute units for each hour.
2. Open the key icon (Secrets) on the left. Add `KAGGLE_USERNAME` and `KAGGLE_KEY` (from kaggle.com > Settings > API).
   Turn on *Notebook access* for both.
3. Click *Runtime > Run all*. Keep this tab open and the computer awake until the last cell ends.

Do not change the cells. Every run writes `env.json`, which lists each difference from the Kaggle image.
"""),
        code(f"""
# 1. Settings and machine check
import json, os, shutil, subprocess, sys, time, pathlib
METHODS = {METHODS!r}          # p509 first. Remove one to run only the other.
SUITE = {SUITE!r}
SOURCES = {json.dumps(sources)}
PINS = {json.dumps(pins)}
HARNESS_DS = {HARNESS_DS!r}
STORE = pathlib.Path('/kaggle/store')     # every download lands here; /kaggle/input gets only the inputs of 1 method
INPUT = pathlib.Path('/kaggle/input')
WORK = pathlib.Path('/kaggle/working')
DRIVE_DIR = '/content/drive/MyDrive/enveda/harness_runs'
for p in (STORE, INPUT, WORK):
    p.mkdir(parents=True, exist_ok=True)
print(subprocess.run(['nvidia-smi', '--query-gpu=name,memory.total', '--format=csv,noheader'],
                     capture_output=True, text=True).stdout or 'NO GPU')
free_gb = shutil.disk_usage('/kaggle').free / 1e9
print(f'Python {{sys.version.split()[0]}}; CPUs {{os.cpu_count()}}; free disk {{free_gb:.0f}} GB')
assert free_gb >= 140, 'Less than 140 GB free disk: the inputs need about 90 GB unzipped (80 GB in the popularity prior), and its unzip needs its 44 GB zip at the same time. Use an H100 or A100 runtime.'
"""),
        code("""
# 2. Google Drive (the results are saved there) and the Kaggle key (from Colab Secrets)
from google.colab import drive, userdata
drive.mount('/content/drive')
os.makedirs(DRIVE_DIR, exist_ok=True)
os.environ['KAGGLE_USERNAME'] = userdata.get('KAGGLE_USERNAME')
os.environ['KAGGLE_KEY'] = userdata.get('KAGGLE_KEY')
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'kaggle'], check=True)
KAGGLE = shutil.which('kaggle') or '/usr/local/bin/kaggle'
def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f'{cmd[:4]} failed: {(r.stdout + r.stderr)[-800:]}')
    return r.stdout
print('Kaggle user:', os.environ['KAGGLE_USERNAME'])
"""),
        code("""
# 3. Download every input once (about 90 GB unzipped; 15 to 40 minutes). A finished download is not repeated.
def fetch(kind, ref):
    dest = STORE / kind / ref
    done = dest / '.done'
    if done.exists():
        return dest
    shutil.rmtree(dest, ignore_errors=True); dest.mkdir(parents=True)
    t = time.time()
    if kind == 'datasets':
        sh([KAGGLE, 'datasets', 'download', ref, '-p', str(dest), '--unzip', '-q'])
    elif kind == 'competitions':
        sh([KAGGLE, 'competitions', 'download', '-c', ref, '-p', str(dest), '-q'])
        for z in dest.glob('*.zip'):
            shutil.unpack_archive(z, dest); z.unlink()
    else:
        sh([KAGGLE, 'kernels', 'output', ref, '-p', str(dest)])
    gb = sum(f.stat().st_size for f in dest.rglob('*') if f.is_file()) / 1e9
    done.write_text(json.dumps({'gb': gb, 'seconds': round(time.time() - t)}))
    print(f'{kind}/{ref}: {gb:.2f} GB in {time.time() - t:.0f} s', flush=True)
    return dest

BIG_FIRST = ['dmitriigluzdov/casmi26-pubchem-popularity-prior', 'dmitriigluzdov/casmi26-attributed-v4g-reproduction-assets']
todo = [('datasets', r) for r in BIG_FIRST if any(r in SOURCES[m]['datasets'] for m in METHODS)]
for m in METHODS:
    for kind in ('competitions', 'datasets', 'kernels'):
        todo += [(kind, r) for r in SOURCES[m][kind] if (kind, r) not in todo]
for kind, ref in todo:       # the largest first: its unzip needs double space while the disk is still empty
    fetch(kind, ref)
NB = fetch('datasets', HARNESS_DS)
print('free disk now', round(shutil.disk_usage('/kaggle').free / 1e9), 'GB')
"""),
        code("""
# 4. The run of 1 method: exactly its Kaggle inputs in /kaggle/input, the pinned packages, then the notebook.
def stage(m):
    for kind in ('competitions', 'datasets', 'kernels'):
        (INPUT / kind).mkdir(exist_ok=True)
    for kind in ('competitions', 'datasets', 'kernels'):
        for ref in SOURCES[m][kind]:
            src, dst = STORE / kind / ref, INPUT / kind / ref
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))          # same disk: a rename, no copy
    # the Kaggle mount names: competitions/<slug>, datasets/<owner>/<slug>, notebooks/<owner>/<slug>
    if (INPUT / 'kernels').exists():
        (INPUT / 'notebooks').mkdir(exist_ok=True)
        for d in (INPUT / 'kernels').glob('*/*'):
            (INPUT / 'notebooks' / d.parent.name).mkdir(exist_ok=True)
            shutil.move(str(d), str(INPUT / 'notebooks' / d.parent.name / d.name))
        shutil.rmtree(INPUT / 'kernels')
    visible = sorted(str(p.relative_to(INPUT)) for p in INPUT.glob('*/*/*')) + \\
              sorted(str(p.relative_to(INPUT)) for p in (INPUT / 'competitions').glob('*'))
    print(m, 'inputs:', visible)

def unstage():
    if (INPUT / 'notebooks').exists():
        for d in (INPUT / 'notebooks').glob('*/*'):
            dst = STORE / 'kernels' / d.parent.name / d.name
            dst.parent.mkdir(parents=True, exist_ok=True); shutil.move(str(d), str(dst))
        shutil.rmtree(INPUT / 'notebooks')
    for kind in ('competitions', 'datasets'):
        for d in sorted((INPUT / kind).glob('*/*' if kind == 'datasets' else '*')):
            dst = STORE / kind / d.relative_to(INPUT / kind)
            dst.parent.mkdir(parents=True, exist_ok=True); shutil.move(str(d), str(dst))

def preflight(m):
    need = {'competition train.parquet': list((INPUT / 'competitions').rglob('train.parquet')),
            'model final_model.pt': list(INPUT.rglob('final_model.pt')) + list(INPUT.rglob('casmi_spectrum_model_v1.zip')),
            f'pack {SUITE}/suite_test.parquet': [p for p in INPUT.rglob('suite_test.parquet') if p.parent.name == SUITE],
            'pack holdout_inchikey14.csv': list(INPUT.rglob('holdout_inchikey14.csv')),
            'rdkit wheel for this Python': list(INPUT.rglob(f'rdkit-*-cp{sys.version_info.major}{sys.version_info.minor}-*.whl'))}
    for name, hits in need.items():
        print(('ok  ' if hits else 'MISSING ') + name, [str(h)[:120] for h in hits[:2]])
    assert all(need.values()), 'a needed input is missing: the run would fail. See the MISSING lines.'

def pin(m):
    want = PINS[m]['pins']
    # a preinstalled RDKit would stop the pipeline from installing the official 2026.03.3 wheel
    subprocess.run([sys.executable, '-m', 'pip', 'uninstall', '-q', '-y', 'rdkit', 'rdkit-pypi'], check=False)
    subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', *want], check=True)
    freeze = subprocess.run([sys.executable, '-m', 'pip', 'freeze'], capture_output=True, text=True).stdout
    have = {l.split('==')[0].lower(): l for l in freeze.splitlines() if '==' in l}
    bad = [w for w in want if have.get(w.split('==')[0].lower()) != w]
    assert not bad, f'pins not installed: {bad}'
    return freeze

def run(m):
    t0 = time.time()
    unstage(); stage(m); preflight(m)
    freeze = pin(m)
    for p in WORK.iterdir():          # a clean working folder, as on Kaggle
        shutil.rmtree(p) if p.is_dir() else p.unlink()
    nb_in = NB / f'casmi-harness-{m}-{SUITE}.ipynb'
    nb_out = WORK / '__notebook__.ipynb'
    from importlib.metadata import version as _ver
    env = {'where': 'colab', 'method': m, 'suite': SUITE, 'python': sys.version.split()[0],
           'kaggle_python': PINS[m]['python'], 'torch': _ver('torch'), 'kaggle_torch': PINS[m]['torch'],
           'gpu': subprocess.run(['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'],
                                 capture_output=True, text=True).stdout.strip(),
           'cpus': os.cpu_count(), 'pins': PINS[m]['pins'], 'started': time.strftime('%Y-%m-%d %H:%M:%S')}
    print(json.dumps(env, indent=1), flush=True)
    with open(WORK / 'papermill.log', 'w') as log:
        r = subprocess.run([sys.executable, '-m', 'papermill', str(nb_in), str(nb_out), '-k', 'python3',
                            '--log-output', '--cwd', str(WORK)], stdout=log, stderr=subprocess.STDOUT)
    env.update({'exit': r.returncode, 'run_seconds': round(time.time() - t0)})
    (WORK / 'harness').mkdir(exist_ok=True)
    (WORK / 'harness' / 'env.json').write_text(json.dumps(env, indent=1))
    (WORK / 'harness' / 'pip_freeze.txt').write_text(freeze)
    shutil.copy(WORK / 'papermill.log', WORK / 'harness' / 'papermill.log')
    if nb_out.exists():
        shutil.copy(nb_out, WORK / 'harness' / '__notebook__.ipynb')
    for f in WORK.glob('*.log'):
        shutil.copy(f, WORK / 'harness' / f.name)
    zip_base = f'/content/{m}_{SUITE}_colab'
    shutil.make_archive(zip_base, 'zip', WORK, 'harness')
    shutil.copy(zip_base + '.zip', DRIVE_DIR)
    print(f'{m}: exit {r.returncode}, {env["run_seconds"] / 3600:.1f} h, saved {DRIVE_DIR}/{m}_{SUITE}_colab.zip', flush=True)
    if r.returncode != 0:
        print(open(WORK / 'papermill.log').read()[-3000:])
    return r.returncode
"""),
        code("""
# 5. Run each method in turn. Each result goes to Google Drive as soon as it ends.
results = {m: run(m) for m in METHODS}
print('RESULTS', results)
"""),
        code("""
# 6. (optional) Also download the zips to this computer
from google.colab import files
for m in METHODS:
    files.download(f'/content/{m}_{SUITE}_colab.zip')
"""),
    ]
    nb = {"cells": cells, "metadata": {"accelerator": "GPU", "colab": {"gpuType": "H100", "provenance": []},
                                       "kernelspec": {"display_name": "Python 3", "name": "python3"},
                                       "language_info": {"name": "python"}},
          "nbformat": 4, "nbformat_minor": 5}
    d = os.path.join(ROOT, "notebooks/colab-harness")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, OUT_NAME)
    json.dump(nb, open(path, "w"), indent=1)
    return path


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--methods", nargs="+", default=METHODS)
    ap.add_argument("--suite", default=SUITE)
    ap.add_argument("--pins-from", default=None, help="env probe to use for every method (same docker image)")
    ap.add_argument("--out", default=OUT_NAME)
    a = ap.parse_args()
    METHODS, SUITE, OUT_NAME = a.methods, a.suite, a.out
    if a.pins_from:
        PIN_FROM = {m: a.pins_from for m in METHODS}
    s, p = load_sources_and_pins()
    print("dataset folder:", build_dataset(p))
    print("notebook:", build_notebook(s, p))
