"""ICEBERG fine-tune, training step (item C): train the intensity model (inten.pt) on the stored gen.pt trees.

  python train_inten.py --dags DIR --out DIR [--hours 4] [--lr 1e-4] [--bs 32] [--loss ckpt] [--max-steps 0]

Start: the public MassSpecGym inten.pt of ahmedberatozer/casmi26-iceberg. gen.pt is not changed.
Loss: the checkpoint's own loss on the 0.1 Da binned spectrum ('ckpt'), or cosine / entropy / wentropy.
Scores (val for the model choice, test only before and after):
  bcos = cosine of the binned prediction and the binned spectrum (0.1 Da bins)
  ice  = the runner's ICE similarity (entropy similarity, 0.01 Da / 20 ppm) = what the isomer re-rank uses
Model choice: the best val ice. Stop: --hours, or --patience evaluations without a val gain.
Output: inten.pt (same format as the package checkpoint: hyper_parameters + state_dict), report.json, train.log.
"""
import argparse
import glob
import json
import math
import os
import time

import numpy as np

import ice_common as C


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dags', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--device', default='cuda')
    ap.add_argument('--hours', type=float, default=4.0)
    ap.add_argument('--max-steps', type=int, default=0)
    ap.add_argument('--lr', type=float, default=1e-4)
    ap.add_argument('--wd', type=float, default=0.0)
    ap.add_argument('--bs', type=int, default=32)
    ap.add_argument('--warmup', type=int, default=200)
    ap.add_argument('--clip', type=float, default=1.0)
    ap.add_argument('--loss', default='ckpt', choices=['ckpt', 'cosine', 'entropy', 'wentropy'])
    ap.add_argument('--eval-every', type=int, default=1000)
    ap.add_argument('--val-eval-max', type=int, default=2000)
    ap.add_argument('--patience', type=int, default=5)
    ap.add_argument('--seed', type=int, default=42)
    a = ap.parse_args()
    t0 = time.time()
    deadline = t0 + a.hours * 3600
    os.makedirs(a.out, exist_ok=True)
    E = C.Env(device=a.device, deterministic=False)       # training speed; the tree step stays deterministic
    torch, inten, dev = E.torch, E.inten, E.dev
    F = torch.nn.functional
    torch.manual_seed(a.seed)
    rng = np.random.default_rng(a.seed)
    hp = E.ckpt['inten.pt']['hyper_parameters']
    kind = a.loss if a.loss != 'ckpt' else {'cosine': 'cosine', 'entropy': 'entropy',
                                            'weighted_entropy': 'wentropy'}[hp.get('loss_fn', 'cosine')]
    C.log(f'env: rdkit {E.rdkit}, torch {torch.__version__}, device {dev}; checkpoint loss {hp.get("loss_fn")} '
          f'-> training loss {kind}; trainable tensors {len(E.trainable)}')

    recs, meta = C.load_parts(sorted(glob.glob(os.path.join(a.dags, 'part_*.npz'))))
    key2rec = {(str(s), str(ad), float(ce)): i for i, (s, ad, ce) in enumerate(zip(meta['smi'], meta['adduct'], meta['ce']))}
    S = dict(np.load(os.path.join(a.dags, 'spectra.npz'), allow_pickle=False))
    off = S['off']
    rows = {'train': [], 'val': [], 'test': []}
    for j in range(len(S['spec'])):
        r = key2rec.get((str(S['csmi'][j]), str(S['adduct'][j]), float(S['ceb'][j])))
        if r is not None:
            rows[str(S['split'][j])].append((j, r))
    C.log('spectra with a tree: ' + json.dumps({k: len(v) for k, v in rows.items()}) + f'; trees {len(recs):,}')
    val_eval = rows['val'] if len(rows['val']) <= a.val_eval_max else \
        [rows['val'][k] for k in sorted(rng.choice(len(rows['val']), a.val_eval_max, replace=False))]

    def peaks(j):
        return S['mz'][off[j]:off[j + 1]], S['it'][off[j]:off[j + 1]]

    def inputs(batch):
        js = [j for j, _ in batch]
        inp = E.rebuild([recs[r] for _, r in batch], [str(S['csmi'][j]) for j in js], [str(S['adduct'][j]) for j in js],
                        [float(S['ceb'][j]) for j in js])
        targ = torch.from_numpy(np.stack([C.bin_target(*peaks(j)) for j in js])).to(dev)
        return inp, targ

    def loss_of(pred, targ):
        if kind == 'cosine':
            return 1 - F.cosine_similarity(pred, targ, dim=-1)
        pn = pred / (pred.sum(-1, keepdim=True) + 1e-22)
        tn = targ / (targ.sum(-1, keepdim=True) + 1e-22)
        ent = lambda p: -(p * torch.log(p + 1e-22)).sum(-1) / math.log(4)
        if kind == 'wentropy':
            def rw(p):
                e = ent(p)
                w = torch.where(e < 3, 0.25 + 0.25 * e, torch.ones_like(e))
                q = p ** w.unsqueeze(-1)
                return q / (q.sum(-1, keepdim=True) + 1e-22)
            pn, tn = rw(pn), rw(tn)
        return 2 * ent((pn + tn) / 2) - ent(pn) - ent(tn)

    def evaluate(subset, ebs=64):
        inten.eval()
        cos, sim, add = [], [], []
        with torch.no_grad():
            for b in range(0, len(subset), ebs):
                batch = subset[b:b + ebs]
                inp, targ = inputs(batch)
                out = inten.forward(**inp)
                cos += F.cosine_similarity(out['output_binned'][:, 0, :], targ, dim=-1).tolist()
                for (pm, pi), (j, _) in zip(E.peaks_out(out, inp), batch):
                    sim.append(E.ice_sim(*peaks(j), float(S['prec'][j]), pm, pi))
                    add.append(str(S['adduct'][j]))
        sim, add = np.array(sim), np.array(add)
        res = dict(n=len(subset), bcos=round(float(np.mean(cos)), 4) if cos else None,
                   ice=round(float(np.mean(sim)), 4) if len(sim) else None)
        for ad in sorted(set(add)):
            res[f'ice {ad}'] = round(float(sim[add == ad].mean()), 4)
        return res

    rep = dict(loss=kind, lr=a.lr, bs=a.bs, warmup=a.warmup, wd=a.wd, clip=a.clip, seed=a.seed,
               train_spectra=len(rows['train']), val_spectra=len(rows['val']), test_spectra=len(rows['test']),
               trees=len(recs), rdkit=E.rdkit, torch=torch.__version__, device=dev, start='casmi26-iceberg ckpt/inten.pt')
    t = time.time()
    rep['val_before'] = evaluate(val_eval)
    rep['test_before'] = evaluate(rows['test'])
    rep['eval_seconds'] = round(time.time() - t, 1)
    C.log('before: val ' + json.dumps(rep['val_before']) + ' test ' + json.dumps(rep['test_before']))
    json.dump(rep, open(os.path.join(a.out, 'report.json'), 'w'), indent=1)

    names = set(E.trainable)
    for n, p in inten.named_parameters():
        p.requires_grad = n in names
    params = [p for n, p in inten.named_parameters() if n in names]
    opt = torch.optim.Adam(params, lr=a.lr, weight_decay=a.wd)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / max(1, a.warmup)))
    snap = lambda: {k: v.detach().cpu().clone() for k, v in inten.state_dict().items()}
    best_ice, best_sd, best_step, bad = rep['val_before']['ice'], snap(), 0, 0
    step, run_loss, t1, stop, curve = 0, [], time.time(), None, []
    tr = rows['train']
    bs = min(a.bs, len(tr))
    if bs == 0:
        stop = 'no train data'
    while stop is None:
        perm = rng.permutation(len(tr))
        for b in range(0, len(perm) - bs + 1, bs):
            if time.time() > deadline - 2 * rep['eval_seconds'] - 120:
                stop = 'time'
                break
            if a.max_steps and step >= a.max_steps:
                stop = 'max steps'
                break
            inten.train()
            inp, targ = inputs([tr[k] for k in perm[b:b + bs]])
            out = inten.forward(**inp)
            loss = loss_of(out['output_binned'][:, 0, :], targ).mean()
            opt.zero_grad(set_to_none=True)
            loss.backward()
            if a.clip > 0:
                torch.nn.utils.clip_grad_norm_(params, a.clip)
            opt.step()
            sched.step()
            step += 1
            run_loss.append(float(loss.detach()))
            if step % 50 == 0:
                C.log(f'step {step} loss {np.mean(run_loss[-50:]):.4f} ({(time.time() - t1) / step:.2f} s per step)')
            if step % a.eval_every == 0 or (a.max_steps and step == a.max_steps):
                v = evaluate(val_eval)
                curve.append(dict(step=step, train_loss=round(float(np.mean(run_loss[-a.eval_every:])), 4), **v))
                if v['ice'] > best_ice + 1e-4:
                    best_ice, best_sd, best_step, bad = v['ice'], snap(), step, 0
                    torch.save({'hyper_parameters': hp, 'state_dict': best_sd}, os.path.join(a.out, 'inten.pt'))
                else:
                    bad += 1
                C.log(f'eval step {step}: val {json.dumps(v)}; best val ice {best_ice} at step {best_step}')
                rep.update(curve=curve, best_step=best_step, steps=step)
                json.dump(rep, open(os.path.join(a.out, 'report.json'), 'w'), indent=1)
                if bad >= a.patience:
                    stop = 'patience'
                    break

    inten.load_state_dict(best_sd, strict=True)
    torch.save({'hyper_parameters': hp, 'state_dict': best_sd}, os.path.join(a.out, 'inten.pt'))
    rep.update(stop=stop, steps=step, best_step=best_step, train_seconds=round(time.time() - t1),
               sec_per_step=round((time.time() - t1) / max(step, 1), 3))
    rep['val_after'] = evaluate(val_eval)
    rep['test_after'] = evaluate(rows['test'])
    rep['test_gain'] = {k: round(rep['test_after'][k] - rep['test_before'][k], 4) for k in ('bcos', 'ice')}
    # the runner loads the file like this (strict, weights only)
    ck = torch.load(os.path.join(a.out, 'inten.pt'), map_location='cpu', weights_only=True)
    m = type(inten)(**ck['hyper_parameters'])
    m.load_state_dict(ck['state_dict'], strict=True)
    rep['saved_file_loads'] = True
    rep['seconds'] = round(time.time() - t0)
    json.dump(rep, open(os.path.join(a.out, 'report.json'), 'w'), indent=1)
    C.log('after: val ' + json.dumps(rep['val_after']) + ' test ' + json.dumps(rep['test_after']))
    C.log('TEST GAIN ' + json.dumps(rep['test_gain']) + f' (stop: {stop}, best step {best_step} of {step})')


if __name__ == '__main__':
    main()
