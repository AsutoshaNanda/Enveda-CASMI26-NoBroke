"""M0: fine-tune GLACIER (ms-pred) on timsTOF spectra, starting from the public MassSpecGym weights.

Why a new script: ms-pred train_joint.py always trains from zero (guide 06, fix A). This script builds the data
exactly as train_joint.py does (commit e2fc3a9), but it starts from the weights of ckpt/glacier.pt of the public
dataset ahmedberatozer/casmi26-glacier ({hyper_parameters, state_dict}; the same weights as our ICE/GL cell).
It runs on 1 GPU without DDP, and it writes a checkpoint in the same format, so the ICE/GL cell can load it.

Run (cwd = the ms-pred folder, PYTHONPATH = shims:src):
  python glacier_finetune.py --dataset-name tims --split-name split.tsv --init-ckpt glacier.pt --gpu \
      --supported-adducts "[M+H]+" ... --supported-instruments QTOF --max-steps 200 --out /kaggle/working/m0
Output: <out>/m0_glacier.pt, <out>/m0_report.json (val loss before and after, steps, time, GPU memory).
"""
import argparse
import json
import logging
import os
import time
from pathlib import Path

import pandas as pd
import pytorch_lightning as pl
import torch
from pytorch_lightning.callbacks import ModelCheckpoint
from torch.utils.data import DataLoader

import ms_pred.common as common
from ms_pred.glacier.dataset import IntenDataset, TreeProcessor
from ms_pred.glacier.joint_model import JointModel
from ms_pred.glacier.train_joint import add_joint_train_args

# hyper-parameters that a fine-tune may change; all others come from the checkpoint (the architecture)
TRAIN_HP = {"lr": "learning_rate", "lr_decay_rate": "lr_decay_rate", "weight_decay": "weight_decay",
            "warmup": "warmup"}


def main():
    ap = argparse.ArgumentParser()
    add_joint_train_args(ap)
    ap.add_argument("--init-ckpt", required=True)
    ap.add_argument("--max-steps", type=int, default=-1)
    ap.add_argument("--val-every", type=int, default=1000, help="validate every N training steps")
    ap.add_argument("--limit-val", type=float, default=1.0)
    ap.add_argument("--precision", default="32-true")
    ap.add_argument("--time-limit-h", type=float, default=0, help="stop training after this many hours (0 = no limit)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--eval-test", action="store_true", help="also score the test split before and after (gate P4:G3)")
    a = ap.parse_args()
    k = a.__dict__
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO)
    pl.seed_everything(a.seed)
    rep = {"args": {x: (v if isinstance(v, (int, float, str, bool, type(None), list)) else str(v)) for x, v in k.items()}}
    t0 = time.time()

    # ---- data (as train_joint.py)
    data_dir = common.get_data_dir(a.dataset_name)
    df = pd.read_csv(data_dir / a.dataset_labels, sep="\t")
    magma_h5_path = data_dir / a.magma_folder / "magma_tree_with_inten.hdf5"
    magma_h5 = common.HDF5Dataset(magma_h5_path)
    name_to_json = {Path(i).stem: i for i in magma_h5.get_all_names()}
    magma_h5.close() if hasattr(magma_h5, "close") else None
    train_inds, val_inds, test_inds = common.get_splits(df["spec"].values, data_dir / "splits" / a.split_name)
    rep["rows"] = {"labels": len(df), "train": len(train_inds), "val": len(val_inds), "test": len(test_inds),
                   "magma_entries": len(name_to_json)}
    tp = TreeProcessor(pe_embed_k=a.pe_embed_k, root_encode="graphormer", embed_elem_group=a.embed_elem_group,
                       multi_hop_max_dist=a.multi_hop_max_dist)
    mk = lambda d: IntenDataset(d, magma_h5=magma_h5_path, magma_map=name_to_json, num_workers=a.num_workers,
                                root_encode="graphormer", embed_elem_group=a.embed_elem_group, tree_processor=tp,
                                datatype="HDF5")
    tr, va = mk(df.iloc[train_inds]), mk(df.iloc[val_inds])
    te_ds = mk(df.iloc[test_inds]) if a.eval_test and len(test_inds) else None   # held out: no training, no model choice
    rep["rows"]["train_ds"], rep["rows"]["val_ds"] = len(tr), len(va)
    rep["rows"]["test_ds"] = len(te_ds) if te_ds is not None else 0
    cf = tr.get_collate_fn()
    pw = a.num_workers > 0
    ctx = "spawn" if a.num_workers > 0 else None
    tl = DataLoader(tr, num_workers=a.num_workers, collate_fn=cf, shuffle=True, batch_size=a.batch_size,
                    persistent_workers=pw, multiprocessing_context=ctx)
    vl = DataLoader(va, num_workers=a.num_workers, collate_fn=cf, shuffle=False, batch_size=a.batch_size,
                    persistent_workers=pw, multiprocessing_context=ctx)
    tel = DataLoader(te_ds, num_workers=a.num_workers, collate_fn=cf, shuffle=False, batch_size=a.batch_size,
                     persistent_workers=pw, multiprocessing_context=ctx) if te_ds is not None else None

    # ---- model from the public weights
    ck = torch.load(a.init_ckpt, map_location="cpu", weights_only=False)
    hp = dict(ck["hyper_parameters"])
    rep["ckpt_feats"] = {"node_feats": hp.get("node_feats"), "edge_feats": hp.get("edge_feats"),
                         "data_node_feats": tr.get_node_feats(), "data_edge_feats": tp.get_edge_feats()}
    assert hp.get("node_feats") == tr.get_node_feats() and hp.get("edge_feats") == tp.get_edge_feats(), \
        f"feature sizes differ: {rep['ckpt_feats']}"
    for h, arg in TRAIN_HP.items():
        if h in hp:
            hp[h] = k[arg]
    known = set(JointModel.__init__.__code__.co_varnames)
    dropped = sorted(x for x in hp if x not in known)
    model = JointModel(**{x: v for x, v in hp.items() if x in known})
    res = model.load_state_dict(ck["state_dict"], strict=False)
    rep["load"] = {"missing": list(res.missing_keys), "unexpected": list(res.unexpected_keys), "hp_dropped": dropped}
    assert len(res.missing_keys) == 0, f"missing weights: {res.missing_keys[:10]}"
    model.set_supported_conditions(a.supported_adducts, a.supported_instruments)

    # ---- trainer: 1 device, no DDP
    ckcb = ModelCheckpoint(monitor="val_loss", dirpath=str(out), filename="best", save_weights_only=True)
    tr_kw = dict(accelerator="gpu" if a.gpu else "cpu", devices=1, callbacks=[ckcb], gradient_clip_val=5,
                 gradient_clip_algorithm="value", max_epochs=a.max_epochs, max_steps=a.max_steps,
                 val_check_interval=min(a.val_every, max(1, len(tl))), limit_val_batches=a.limit_val,
                 num_sanity_val_steps=0, precision=a.precision, logger=False, enable_progress_bar=False)
    if a.time_limit_h:
        tr_kw["max_time"] = {"hours": a.time_limit_h}
    trainer = pl.Trainer(**tr_kw)
    v0 = trainer.validate(model, vl, verbose=False)
    rep["val_before"] = v0[0] if v0 else None
    if tel is not None:
        rep["test_before"] = trainer.validate(model, tel, verbose=False)[0]
    json.dump(rep, open(out / "m0_report.json", "w"), indent=1, default=str)
    t1 = time.time()
    trainer.fit(model, tl, vl)
    rep["fit_sec"] = round(time.time() - t1, 1)
    rep["steps"] = int(trainer.global_step)
    rep["sec_per_step"] = round(rep["fit_sec"] / max(1, rep["steps"]), 3)
    if torch.cuda.is_available():
        rep["gpu_max_mem_gb"] = round(torch.cuda.max_memory_allocated() / 1e9, 2)
        rep["gpu"] = torch.cuda.get_device_name(0)
    best = ckcb.best_model_path
    if best:
        sd = torch.load(best, map_location="cpu", weights_only=False)["state_dict"]
        model.load_state_dict(sd)
    rep["best_ckpt"] = best
    rep["val_after"] = trainer.validate(model, vl, verbose=False)[0]
    if tel is not None:
        rep["test_after"] = trainer.validate(model, tel, verbose=False)[0]
    # same format as ckpt/glacier.pt of casmi26-glacier: {hyper_parameters, state_dict}, fp32
    hp_out = dict(ck["hyper_parameters"])
    torch.save({"hyper_parameters": hp_out, "state_dict": {x: v.detach().cpu() for x, v in model.state_dict().items()}},
               out / "m0_glacier.pt")
    rep["total_sec"] = round(time.time() - t0, 1)
    json.dump(rep, open(out / "m0_report.json", "w"), indent=1, default=str)
    print(json.dumps({x: rep[x] for x in rep if x != "args"}, indent=1, default=str))


if __name__ == "__main__":
    main()
