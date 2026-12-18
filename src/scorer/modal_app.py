"""Modal jobs of the isomer scorer (volume ai4s-data, folder /enveda-scorer). No token is in this file.

  modal run --detach src/scorer/modal_app.py::train --name smoke1 --extra "--steps 600 --eval_every 300"
  modal run --detach src/scorer/modal_app.py::fpnet --name smoke1

Volume layout: data/ (build_data + build_fps + build_eval_peaks outputs), dreams/ (dreams_minimal_model.py,
embedding_model_state_dict.pt), fpnet/ (casmi/ code, fpnet_fold0.pt, pool_fp.npy), runs/<name>/ (outputs + log.txt).
"""
import os
import shlex
import subprocess

import modal

HERE = os.path.dirname(os.path.abspath(__file__))
V = '/vol/enveda-scorer'
app = modal.App('enveda-isomer-scorer')
vol = modal.Volume.from_name('ai4s-data')
image = (modal.Image.debian_slim(python_version='3.11')
         .pip_install('torch==2.5.1', 'numpy==2.0.2', 'pandas==2.2.3', 'pyarrow==18.1.0', 'numba==0.60.0')
         .add_local_dir(HERE, '/root/scorer', ignore=['__pycache__']))
GPU = os.environ.get('SCORER_GPU', 'A100-80GB')


def _run(cmd, logfile):
    os.makedirs(os.path.dirname(logfile), exist_ok=True)
    with open(logfile, 'a') as f:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in p.stdout:
            print(line, end='', flush=True)
            f.write(line)
            f.flush()
        return p.wait()


@app.function(image=image, gpu=GPU, volumes={'/vol': vol}, timeout=12 * 3600, cpu=8.0, memory=65536)
def train_job(name: str, extra: str = ''):
    out = f'{V}/runs/{name}'
    cmd = ['python', '/root/scorer/train.py', '--data', f'{V}/data', '--dreams_dir', f'{V}/dreams', '--out', out] \
        + shlex.split(extra)
    rc = _run(['nvidia-smi', '--query-gpu=name,memory.total', '--format=csv'], f'{out}/log.txt')
    rc = _run(cmd, f'{out}/log.txt')
    vol.commit()
    return rc


@app.function(image=image, gpu=GPU, volumes={'/vol': vol}, timeout=2 * 3600, cpu=8.0, memory=65536)
def fpnet_job(name: str):
    out = f'{V}/runs/{name}'
    cmd = ['python', '/root/scorer/fpnet_eval.py', '--run', out, '--data', f'{V}/data', '--code', f'{V}/fpnet',
           '--ckpt', f'{V}/fpnet/fpnet_fold0.pt', '--pool_fp', f'{V}/fpnet/pool_fp.npy']
    rc = _run(cmd, f'{out}/fpnet_log.txt')
    vol.commit()
    return rc


@app.local_entrypoint()
def train(name: str, extra: str = ''):
    print('exit code', train_job.remote(name, extra))


@app.local_entrypoint()
def fpnet(name: str):
    print('exit code', fpnet_job.remote(name))
