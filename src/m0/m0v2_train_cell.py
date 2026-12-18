# M0 v2 GLACIER fine-tune on timsTOF spectra (3 Dec 2026; built by src/m0/build_m0v2.py). Public data only.
# Data: 340,118 spectra of 100,000 structures of the public Zenodo Enveda-180 release (m0v2-data output); val and
# test are the M0 val and test structures. MAGMa trees from the __N__ shard runs m0v2-magma-s*-of__N__.
# Data: all 135,754 spectra of itsasup/casmi-glacier-tims (train 121,953 / val 6,982 / test 6,819 by structure),
# MAGMa trees from the 5 shard runs m0-magma-s{0..4}-of5 (merged here into 1 hdf5). Start: public MassSpecGym GLACIER
# weights of ahmedberatozer/casmi26-glacier. Stop after __HOURS__ h (about 3 passes over the data at 0.78 s per step).
# Output /kaggle/working/m0: m0_glacier.pt (same format as ckpt/glacier.pt), best.ckpt, m0_report.json (val and
# test loss before and after; test = held out from training and from model choice), train.log.
import os, sys, time, json, glob, subprocess, shutil
import pandas as pd
COMMIT = "e2fc3a95022b585bc372f4e5b63ae3a2ca3b97c6"
R = "/tmp/ms-pred"; W = "/kaggle/working"; OUT = f"{W}/m0v2"; os.makedirs(OUT, exist_ok=True); rep = {"steps": {}}
LOG = open(f"{OUT}/train.log", "a")
def sh(cmd, name, check=True):
    t = time.time()
    p = subprocess.Popen(cmd, shell=True, cwd=R if os.path.isdir(R) else None, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    tail = []
    for line in p.stdout:
        LOG.write(line); LOG.flush(); tail.append(line); tail = tail[-80:]
    p.wait()
    rep["steps"][name] = {"rc": p.returncode, "sec": round(time.time() - t, 1), "tail": "".join(tail)[-3000:]}
    print(f"== {name}: rc {p.returncode}, {time.time()-t:.0f} s\n{''.join(tail)[-2000:]}", flush=True)
    json.dump(rep, open(f"{OUT}/m0_train_full.json", "w"), indent=1)
    assert not check or p.returncode == 0, f"step {name} failed"
sh(f"git clone -q https://github.com/coleygroup/ms-pred.git {R} && cd {R} && git checkout -q {COMMIT}", "clone")
sh(f"{sys.executable} -m pip install -q 'rdkit==2025.03.*' pytorch-lightning einops pathos omegaconf pubchempy cairosvg pygmtools linsatnet h5py", "pip")
find = lambda pat: sorted(glob.glob(pat, recursive=True), key=len)[0]
SHIM0 = os.path.dirname(os.path.dirname(find("/kaggle/input/**/shim/dgl/__init__.py")))
SHIM = "/tmp/shim"; os.makedirs(SHIM, exist_ok=True)
[shutil.copytree(f"{SHIM0}/{m}", f"{SHIM}/{m}", dirs_exist_ok=True) for m in ("dgl", "torch_scatter")]
CKPT = os.environ.get("M0V2_INIT") or find("/kaggle/input/**/casmi26-glacier/**/ckpt/glacier.pt")
D = os.path.dirname(find("/kaggle/input/**/glacier_tims_v2/labels.tsv"))
SHARDS = sorted(glob.glob("/kaggle/input/**/magma_tree_with_inten_shard*.hdf5", recursive=True))
assert len(SHARDS) == __N__, SHARDS
dst = f"{R}/data/spec_datasets/tims"; os.makedirs(f"{dst}/splits", exist_ok=True); os.makedirs(f"{dst}/magma_outputs", exist_ok=True)
import h5py
t = time.time(); n = 0
with h5py.File(f"{dst}/magma_outputs/magma_tree_with_inten.hdf5", "w") as fo:
    for s in SHARDS:
        with h5py.File(s, "r") as fi:
            for k in fi.keys():
                assert k not in fo, f"name in 2 shards: {k}"
                fi.copy(fi[k], fo, name=k); n += 1
rep.update(shards=SHARDS, merged_top_keys=n, merge_sec=round(time.time() - t, 1))
shutil.copy(f"{D}/labels.tsv", f"{dst}/labels.tsv")
os.symlink(f"{D}/splits/split.tsv", f"{dst}/splits/split.tsv")
open(f"{R}/glacier_finetune.py", "w").write(FINETUNE_SRC)
os.environ["PYTHONPATH"] = f"{SHIM}:{R}/src"
sh(f"{sys.executable} -c 'import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0))'", "gpu")
ADD = '"[M+H]+" "[M-H]-" "[M+CHO2]-" "[M+Na]+" "[M+NH4]+" "[M+Cl]-" "[M+K]+"'
sh(f"{sys.executable} glacier_finetune.py --dataset-name tims --split-name split.tsv --init-ckpt {CKPT} --gpu "
   f"--batch-size 16 --max-epochs 20 --time-limit-h __HOURS__ --val-every 2500 --limit-val 0.3 --num-workers 3 "
   f"--learning-rate 0.0001 --warmup 500 --eval-test "
   f"--supported-adducts {ADD} --supported-instruments QTOF --out {OUT}", "finetune", check=False)
print(json.dumps({k: v for k, v in rep.items() if k != "steps"}, indent=1))
r = f"{OUT}/m0_report.json"
if os.path.exists(r):
    print(open(r).read()[-3000:])
