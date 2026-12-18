import sys, json, subprocess, platform
out = {"python": sys.version.split()[0], "platform": platform.platform()}
try:
    import torch; out["torch"]=torch.__version__; out["cuda"]=torch.version.cuda
except Exception as e: out["torch"]=repr(e)
freeze = subprocess.run([sys.executable,"-m","pip","freeze"],capture_output=True,text=True).stdout
open("/kaggle/working/pip_freeze.txt","w").write(freeze)
want = ("lightgbm","scikit-learn","pandas","numpy","pyarrow","scipy","psutil","matplotlib","papermill","rdkit","torch")
out["pins"] = [l for l in freeze.splitlines() if l.split("==")[0].lower() in want]
json.dump(out, open("/kaggle/working/env.json","w"), indent=1); print(json.dumps(out, indent=1))
