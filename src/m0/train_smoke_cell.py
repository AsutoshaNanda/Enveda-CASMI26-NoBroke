# M0 training smoke test v2 (1 Dec 2026; v1: no pygmtools): does the GLACIER fine-tune (src/m0/glacier_finetune.py) run on a Kaggle GPU
# with the pure-torch shims, starting from the public MassSpecGym weights? Data: the 1,000 spectra of the m0-magma-smoke
# output. Output: m0_smoke_train/m0_report.json (weight load, val loss before and after, s/step, GPU memory).
import os, sys, time, json, glob, subprocess
import pandas as pd
COMMIT = "e2fc3a95022b585bc372f4e5b63ae3a2ca3b97c6"
R = "/tmp/ms-pred"; W = "/kaggle/working"; rep = {"steps": {}}
def sh(cmd, name, check=True):
    t = time.time(); p = subprocess.run(cmd, shell=True, cwd=R if os.path.isdir(R) else None, text=True,
                                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    rep["steps"][name] = {"rc": p.returncode, "sec": round(time.time() - t, 1), "tail": p.stdout[-3000:]}
    print(f"== {name}: rc {p.returncode}, {time.time()-t:.0f} s\n{p.stdout[-3000:]}", flush=True)
    json.dump(rep, open(f"{W}/m0_train_smoke.json", "w"), indent=1)
    assert not check or p.returncode == 0, f"step {name} failed"
sh(f"git clone -q https://github.com/coleygroup/ms-pred.git {R} && cd {R} && git checkout -q {COMMIT}", "clone")
sh(f"{sys.executable} -m pip install -q 'rdkit==2025.03.*' pytorch-lightning einops pathos omegaconf pubchempy cairosvg pygmtools linsatnet", "pip")
find = lambda pat: sorted(glob.glob(pat, recursive=True), key=len)[0]
SHIM0 = os.path.dirname(os.path.dirname(find("/kaggle/input/**/shim/dgl/__init__.py")))
# v2: only the dgl and torch_scatter shims (training needs LinSATNet.init_constraints: use the real PyPI linsatnet)
SHIM = "/tmp/shim"; os.makedirs(SHIM, exist_ok=True)
import shutil; [shutil.copytree(f"{SHIM0}/{m}", f"{SHIM}/{m}") for m in ("dgl", "torch_scatter")]
CKPT = find("/kaggle/input/**/casmi26-glacier/**/ckpt/glacier.pt")
D = os.path.dirname(find("/kaggle/input/**/casmi-glacier-tims/**/labels.tsv"))
MAG = find("/kaggle/input/**/magma_tree_with_inten.hdf5")
rep.update(shim=SHIM, ckpt=CKPT, data=D, magma=MAG)
dst = f"{R}/data/spec_datasets/tims_smoke"; os.makedirs(f"{dst}/splits", exist_ok=True); os.makedirs(f"{dst}/magma_outputs", exist_ok=True)
lab = pd.read_csv(f"{D}/labels.tsv", sep="\t")
lab.sample(1000, random_state=0).to_csv(f"{dst}/labels.tsv", sep="\t", index=False)   # the same 1,000 rows as m0-magma-smoke
os.symlink(f"{D}/splits/split.tsv", f"{dst}/splits/split.tsv")
os.symlink(MAG, f"{dst}/magma_outputs/magma_tree_with_inten.hdf5")
open(f"{R}/glacier_finetune.py", "w").write(FINETUNE_SRC)
os.environ["PYTHONPATH"] = f"{SHIM}:{R}/src"
sh(f"{sys.executable} -c 'import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.device_count(), torch.cuda.get_device_name(0))'", "gpu")
ADD = '"[M+H]+" "[M-H]-" "[M+CHO2]-" "[M+Na]+" "[M+NH4]+" "[M+Cl]-" "[M+K]+"'
sh(f"{sys.executable} glacier_finetune.py --dataset-name tims_smoke --split-name split.tsv --init-ckpt {CKPT} --gpu "
   f"--batch-size 16 --max-steps 120 --val-every 40 --num-workers 2 --learning-rate 0.0001 --warmup 20 "
   f"--supported-adducts {ADD} --supported-instruments QTOF --out {W}/m0_smoke_train", "finetune", check=False)
print(json.dumps({k: v for k, v in rep.items() if k != "steps"}, indent=1))
