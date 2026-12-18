# M0 v2 data step, shard __I__ of __N__ (built by src/m0/build_m0v2.py, 3 Dec 2026; the same steps as M0 shards, tested 1 Dec).
# Input: the output of the m0v2-data notebook (public Zenodo Enveda-180 spectra only; no competition file, lesson L42).
# ms-pred data chain on the timsTOF training set: MAGMa fragment step -> subformula step
# -> add_dag_intens. Output: magma_tree_with_inten_shard__I__.hdf5 (ms-pred PredSpecDB reads all *_shard*.hdf5 files
# together, so no merge is needed) and m0_shard__I__.json (counts and times).
# Environment: Kaggle torch + PyPI packages + the pure-torch dgl / torch_scatter shims of ahmedberatozer/casmi26-glacier
# (data.dgl.ai was down on 1 Dec 2026).
import os, sys, time, json, glob, subprocess, shutil
import pandas as pd, h5py
I, N = __I__, __N__
COMMIT = "e2fc3a95022b585bc372f4e5b63ae3a2ca3b97c6"
R = "/tmp/ms-pred"; W = "/kaggle/working"; T0 = time.time(); rep = {"shard": I, "of": N, "cpus": os.cpu_count(), "steps": {}}
def sh(cmd, name):
    t = time.time(); p = subprocess.run(cmd, shell=True, cwd=R if os.path.isdir(R) else None, text=True,
                                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    rep["steps"][name] = {"rc": p.returncode, "sec": round(time.time() - t, 1), "tail": p.stdout[-800:]}
    print(f"== {name}: rc {p.returncode}, {time.time()-t:.0f} s\n{p.stdout[-800:]}", flush=True)
    json.dump(rep, open(f"{W}/m0_shard{I}.json", "w"), indent=1)
    assert p.returncode == 0, f"step {name} failed"
sh(f"git clone -q https://github.com/coleygroup/ms-pred.git {R} && cd {R} && git checkout -q {COMMIT} && git log -1 --format=%H", "clone")
sh(f"{sys.executable} -m pip install -q 'rdkit==2025.03.*' pytorch-lightning einops pathos omegaconf pubchempy cairosvg", "pip")
SHIM = os.path.dirname(os.path.dirname(sorted(glob.glob("/kaggle/input/**/shim/dgl/__init__.py", recursive=True), key=len)[0]))
os.environ["PYTHONPATH"] = f"{SHIM}:{R}/src"; PY = sys.executable
D = os.path.dirname(sorted(glob.glob("/kaggle/input/**/glacier_tims_v2/labels.tsv", recursive=True), key=len)[0])
lab = pd.read_csv(f"{D}/labels.tsv", sep="\t")
sub = lab.iloc[I::N]                      # every N-th row: the shards are disjoint and cover all rows
rep["rows"] = len(sub); rep["labels_rows"] = len(lab)
dst = f"{R}/data/spec_datasets/tims_s{I}"; os.makedirs(dst, exist_ok=True)
sub.to_csv(f"{dst}/labels.tsv", sep="\t", index=False)
with h5py.File(f"{D}/spec_files.hdf5", "r") as fi, h5py.File(f"{dst}/spec_files.hdf5", "w") as fo:
    for s in sub["spec"]:
        fi.copy(fi[f"{s}.ms"], fo, name=f"{s}.ms")
w = os.cpu_count()
sh(f"{PY} src/ms_pred/magma/run_magma.py --spectra-dir {dst}/spec_files.hdf5 --output-dir {dst}/magma_outputs "
   f"--spec-labels {dst}/labels.tsv --max-peaks 50 --ppm-diff 20 --workers {w}", "magma")
sh(f"{PY} data_scripts/forms/01_assign_subformulae.py --data-dir {dst} --labels-file {dst}/labels.tsv --use-all "
   f"--output-dir-name no_subform.hdf5 --num-workers {w}", "subform")
out = f"{W}/magma_tree_with_inten_shard{I}.hdf5"
sh(f"{PY} data_scripts/dag/add_dag_intens.py --pred-dag-path {dst}/magma_outputs/magma_tree.hdf5 "
   f"--true-dag-path {dst}/subformulae/no_subform.hdf5 --out-dag-path {out} --num-workers {w} --magma-output", "inten")
with h5py.File(out, "r") as f:
    rep["out_keys"] = len(list(f.keys()))
rep["out_mb"] = round(os.path.getsize(out) / 1e6, 1); rep["total_sec"] = round(time.time() - T0, 1)
json.dump(rep, open(f"{W}/m0_shard{I}.json", "w"), indent=1); print({k: v for k, v in rep.items() if k != "steps"})
