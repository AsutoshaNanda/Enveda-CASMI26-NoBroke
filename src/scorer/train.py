"""Train the isomer scorer: softmax over the true molecule and its same-formula isomers (+ a small in-batch term).

Inputs (--data): spectra.npz, groups.npz, fps.npz, structs.parquet, split.csv from build_data.py / build_fps.py.
DreaMS: --dreams_dir holds dreams_minimal_model.py and embedding_model_state_dict.pt.
Outputs (--out): eval_groups.npz (fixed val/test groups, also used by fpnet_eval.py), history.jsonl, best.pt,
test_scores.npz (per-candidate scores of the best model on val and test), run.json.

Evaluation unit (like FPNet's own evaluation): one structure x one polarity, its timsTOF spectra with a test adduct
(at most 8). Candidates: the true structure + its isomers (same formula) in the evaluation table (no practice or
sealed structure). Protocol 'c25' = truth + at most 24 isomers (fixed random draw), like a same-formula group inside
the final 25; protocol 'all' = truth + at most 255 isomers. Only groups with >= 2 candidates count.
"""
import argparse, json, math, os, sys, time

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F

N_TEST_ADDUCTS = 10


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def load(data):
    S = dict(np.load(os.path.join(data, 'spectra.npz')))
    G = dict(np.load(os.path.join(data, 'groups.npz')))
    P = dict(np.load(os.path.join(data, 'fps.npz')))
    st = pd.read_parquet(os.path.join(data, 'structs.parquet'), columns=['sid', 'metric_key', 'src'])
    sp = pd.read_csv(os.path.join(data, 'split.csv'))
    split_of = dict(zip(sp.metric_key, sp.split))
    s_split = np.array([split_of.get(k, 'none') for k in st.metric_key])
    return S, G, P, st, s_split


def make_eval_groups(S, G, P, s_split, which, rng, max_spec=8):
    """Groups of one structure x one polarity (test adducts). val / test: timsTOF spectra only. hval / htest (heavy
    molecules, 6 Dec): any instrument, because no timsTOF spectrum of a molecule above 500 Da exists in train."""
    sid, pos = S['sid'], S['pos']
    ok = (s_split[sid] == which) & (S['add'] < N_TEST_ADDUCTS)
    if which in ('val', 'test'):
        ok &= S['tims'] == 1
    groups = {}
    for i in np.where(ok)[0]:
        groups.setdefault((int(sid[i]), int(pos[i])), []).append(int(i))
    out = dict(spec=[], truth=[], c25=[], call=[])
    for (s, p), idx in sorted(groups.items()):
        f = G['struct_form'][s]
        if f < 0 or not P['ok'][s]:
            continue
        cands = G['ev_sid'][G['ev_off'][f]:G['ev_off'][f + 1]]
        cands = cands[(cands != s) & P['ok'][cands]]
        if len(cands) == 0:
            continue
        idx = list(rng.permutation(idx)[:max_spec])
        perm = rng.permutation(cands)
        out['spec'].append(idx)
        out['truth'].append(s)
        out['c25'].append(np.concatenate([[s], perm[:24]]))
        out['call'].append(np.concatenate([[s], perm[:255]]))
    return out


def pack(groups):
    def csr(lists):
        off = np.concatenate([[0], np.cumsum([len(x) for x in lists])]).astype(np.int64)
        return np.concatenate(lists).astype(np.int64), off
    a, ao = csr(groups['spec'])
    b, bo = csr(groups['c25'])
    c, co = csr(groups['call'])
    return dict(spec=a, spec_off=ao, truth=np.array(groups['truth']), c25=b, c25_off=bo, call=c, call_off=co)


def unpack(E, prefix):
    g = {k[len(prefix):]: v for k, v in E.items() if k.startswith(prefix)}
    return g


class Batcher:
    def __init__(self, S, device):
        self.S = S
        self.device = device
        ce = S['ce']
        self.ce_pool = ce[np.isfinite(ce)]
        self.ce_pool = self.ce_pool if len(self.ce_pool) else np.array([40.0], np.float32)

    def spectra(self, idx, rng, aug=0.0):
        S, dev = self.S, self.device
        import model as M
        mz = torch.as_tensor(S['mz'][idx], device=dev)
        it = torch.as_tensor(S['it'][idx].astype(np.float32), device=dev)
        if aug > 0:   # arXiv 2610.37979 App. D: drop peaks (p), intensity x e^(0.3 eps), m/z x (1 + 5e-6 eps), renorm
            valid = mz > 0
            drop = (torch.rand_like(it) < aug) & valid
            none_left = (valid & ~drop).sum(1) == 0
            if none_left.any():
                top = it.argmax(1)
                drop[none_left, top[none_left]] = False
            it = it * torch.exp(0.3 * torch.randn_like(it))
            mz = mz * (1 + 5e-6 * torch.randn_like(mz))
            gone = drop | ~valid
            it = it.masked_fill(gone, 0.0)
            mz = mz.masked_fill(gone, 0.0)
            it = it / it.amax(1, keepdim=True).clamp(min=1e-12)
        prec = torch.as_tensor(S['prec'][idx], device=dev)
        spec = M.dreams_input(mz, it, None, prec)
        ce = S['ce'][idx].copy()
        miss = ~np.isfinite(ce)
        if miss.any():                      # data lesson 5: missing energy gets a random real value, no flag
            ce[miss] = rng.choice(self.ce_pool, size=int(miss.sum()))
        cesp = np.nan_to_num(S['cesp'][idx], nan=0.0)
        add = S['add'][idx].astype(np.int64)
        meta = np.stack([S['pos'][idx] * 2.0 - 1.0, ce / 100.0, cesp / 100.0, S['tims'][idx].astype(np.float64),
                         np.log(np.maximum(S['prec'][idx], 1.0)) / 7.0, (add < N_TEST_ADDUCTS).astype(np.float64)],
                        axis=1).astype(np.float32)
        return spec, torch.as_tensor(add, device=dev), torch.as_tensor(meta, device=dev)


@torch.no_grad()
def evaluate(net, fpt, batcher, E, protocol, device, amp, bs=512, return_scores=False, tta=0, tta_p=0.2):
    """Mean of per-spectrum scores over the group's spectra -> rank of the truth (position 0).
    tta > 0: each spectrum vector = mean of the clean vector and tta augmented copies (then normalised)."""
    net.eval()
    spec, soff = E['spec'], E['spec_off']
    cand, coff = E[protocol], E[protocol + '_off']
    n = len(soff) - 1
    vec = {}
    uniq = np.unique(spec)
    rng = np.random.default_rng(0)
    if tta:
        torch.manual_seed(1234)
    for s in range(0, len(uniq), bs):
        idx = uniq[s:s + bs]
        x, a, m = batcher.spectra(idx, rng)
        with torch.autocast(device_type=device.type, dtype=torch.bfloat16, enabled=amp):
            v = F.normalize(net.spec(x, a, m).float(), dim=-1)
            for _ in range(tta):
                xa, _a, _m = batcher.spectra(idx, np.random.default_rng(0), aug=tta_p)
                v = v + F.normalize(net.spec(xa, a, m).float(), dim=-1)
        v = F.normalize(v, dim=-1)
        for i, j in enumerate(idx):
            vec[int(j)] = v[i]
    us = np.unique(cand)
    mvec = {}
    for s in range(0, len(us), 4096):
        sids = us[s:s + 4096]
        ii, ww, oo = fpt.gather(sids)
        with torch.autocast(device_type=device.type, dtype=torch.bfloat16, enabled=amp):
            mv = F.normalize(net.mol(ii, ww, oo).float(), dim=-1)
        for i, j in enumerate(sids):
            mvec[int(j)] = mv[i]
    ranks, scores = [], []
    for g in range(n):
        sv = torch.stack([vec[int(j)] for j in spec[soff[g]:soff[g + 1]]])
        cv = torch.stack([mvec[int(j)] for j in cand[coff[g]:coff[g + 1]]])
        sc = (sv @ cv.T).mean(0)
        ranks.append(int((sc > sc[0]).sum().item()) + 1)
        if return_scores:
            scores.append(sc.cpu().numpy())
    ranks = np.array(ranks)
    res = dict(n=int(n), top1=float((ranks == 1).mean()), mrr=float((1.0 / ranks).mean()),
               mean_cands=float(np.mean(np.diff(coff))))
    net.train()
    return (res, ranks, scores) if return_scores else res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', required=True)
    ap.add_argument('--dreams_dir', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--steps', type=int, default=30000)
    ap.add_argument('--bs', type=int, default=256)
    ap.add_argument('--k', type=int, default=64, help='candidates per spectrum (truth + K-1 isomers)')
    ap.add_argument('--train_layers', type=int, default=2)
    ap.add_argument('--lr', type=float, default=5e-4)
    ap.add_argument('--lr_dreams', type=float, default=3e-5)
    ap.add_argument('--wd', type=float, default=0.01)
    ap.add_argument('--warmup', type=int, default=500)
    ap.add_argument('--inbatch', type=float, default=0.2)
    ap.add_argument('--tims_w', type=float, default=3.0)
    ap.add_argument('--eval_every', type=int, default=2000)
    ap.add_argument('--patience', type=int, default=4, help='evaluations without a better val score -> stop')
    ap.add_argument('--max_eval_groups', type=int, default=0, help='0 = all')
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--device', default='')
    ap.add_argument('--max_hours', type=float, default=10.0)
    ap.add_argument('--aug', type=float, default=0.0, help='training peak-drop probability (0 = no augmentation)')
    ap.add_argument('--tta', type=int, default=0, help='final eval: also score with this many augmented copies')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    sys.path.insert(0, a.dreams_dir)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import model as M

    dev = torch.device(a.device or ('cuda' if torch.cuda.is_available() else
                                    'mps' if torch.backends.mps.is_available() else 'cpu'))
    amp = dev.type == 'cuda'
    torch.manual_seed(a.seed)
    rng = np.random.default_rng(a.seed)
    if dev.type == 'cuda':
        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.allow_tf32 = True

    S, G, P, st, s_split = load(a.data)
    log('spectra', len(S['sid']), 'structures', len(st), 'device', dev)

    # ---------------------------------------------------------------- fixed evaluation groups
    eg_path = os.path.join(a.out, 'eval_groups.npz')
    erng = np.random.default_rng(12345)
    E = {}
    for which in ('val', 'test', 'hval', 'htest'):
        if which.startswith('h') and not (s_split == which).any():
            continue
        g = make_eval_groups(S, G, P, s_split, which, erng)
        if a.max_eval_groups and len(g['truth']) > a.max_eval_groups:
            keep = sorted(erng.choice(len(g['truth']), a.max_eval_groups, replace=False))
            g = {k: [v[i] for i in keep] for k, v in g.items()}
        E[which] = pack(g)
        log(which, 'groups', len(E[which]['truth']))
    np.savez(eg_path, **{f'{w}_{k}': v for w in E for k, v in E[w].items()})

    # ---------------------------------------------------------------- training spectra and sampling weights
    sid = S['sid']
    tr = np.where(s_split[sid] == 'train')[0]
    f_of = G['struct_form'][sid[tr]]
    n_neg = np.where(f_of >= 0, G['tr_off'][f_of + 1] - G['tr_off'][f_of], 0) - 1
    n_neg = np.maximum(n_neg, 0)
    _, inv, cnt = np.unique(sid[tr], return_inverse=True, return_counts=True)
    w = np.where(S['tims'][tr] == 1, a.tims_w, 1.0) * np.where(S['add'][tr] < N_TEST_ADDUCTS, 1.0, 0.5) \
        * np.where(n_neg > 0, 1.0, 0.25) / np.sqrt(cnt[inv])
    w = w / w.sum()
    log('train spectra', len(tr), 'with >= 1 isomer negative', int((n_neg > 0).sum()),
        'median negatives', float(np.median(n_neg[n_neg > 0])) if (n_neg > 0).any() else 0)

    # ---------------------------------------------------------------- model
    net = M.Scorer(os.path.join(a.dreams_dir, 'embedding_model_state_dict.pt'), int(S['adducts'].shape[0]),
                   int(P['n_feat']), a.train_layers).to(dev)
    fpt = M.FpTable(P['off'], P['idx'], P['val'], dev)
    dparams = net.spec.dreams_params()
    dids = {id(p) for p in dparams}
    other = [p for p in net.parameters() if p.requires_grad and id(p) not in dids]
    opt = torch.optim.AdamW([{'params': other, 'lr': a.lr}, {'params': dparams, 'lr': a.lr_dreams}],
                            weight_decay=a.wd)
    base_lr = [a.lr, a.lr_dreams]
    batcher = Batcher(S, dev)
    log('trainable params', sum(p.numel() for p in net.parameters() if p.requires_grad),
        'dreams trainable', sum(p.numel() for p in dparams))

    hist = open(os.path.join(a.out, 'history.jsonl'), 'a')
    best, best_step, bad, t0 = -1.0, 0, 0, time.time()
    run = dict(args=vars(a), started=time.strftime('%Y-%m-%dT%H:%M:%S'))
    run_l, run_n = 0.0, 0
    for step in range(1, a.steps + 1):
        lr_f = min(1.0, step / a.warmup) * 0.5 * (1 + math.cos(math.pi * min(1.0, step / a.steps)))
        for gi, g in enumerate(opt.param_groups):
            g['lr'] = base_lr[gi] * lr_f
        bi = tr[rng.choice(len(tr), size=a.bs, p=w)]
        cand = np.full((a.bs, a.k), -1, dtype=np.int64)
        for r, i in enumerate(bi):
            s = int(sid[i])
            cand[r, 0] = s
            f = G['struct_form'][s]
            if f >= 0:
                grp = G['tr_sid'][G['tr_off'][f]:G['tr_off'][f + 1]]
                grp = grp[grp != s]
                if len(grp):
                    pick = grp if len(grp) <= a.k - 1 else rng.choice(grp, a.k - 1, replace=False)
                    cand[r, 1:1 + len(pick)] = pick
        cand[cand >= 0] = np.where(P['ok'][cand[cand >= 0]], cand[cand >= 0], -1)
        valid = cand >= 0
        x, ad, meta = batcher.spectra(bi, rng, aug=a.aug)
        with torch.autocast(device_type=dev.type, dtype=torch.bfloat16, enabled=amp):
            sv = F.normalize(net.spec(x, ad, meta).float(), dim=-1)
            ii, ww, oo = fpt.gather(cand[valid])
            mv = F.normalize(net.mol(ii, ww, oo).float(), dim=-1)
        D = sv.shape[1]
        vt = torch.as_tensor(valid, device=dev)
        mm = torch.zeros(a.bs, a.k, D, device=dev)
        mm[vt] = mv
        sc = net.scale()
        logits = sc * torch.einsum('bd,bkd->bk', sv, mm)
        logits = logits.masked_fill(~vt, -1e4)
        has = vt.sum(1) >= 2
        loss = F.cross_entropy(logits[has], torch.zeros(int(has.sum()), dtype=torch.long, device=dev)) \
            if has.any() else logits.sum() * 0
        if a.inbatch > 0:
            tv = mm[:, 0]
            lib = sc * sv @ tv.T
            same = torch.as_tensor(sid[bi][:, None] == sid[bi][None, :], device=dev)
            lib = lib.masked_fill(same & ~torch.eye(a.bs, dtype=torch.bool, device=dev), -1e4)
            loss = loss + a.inbatch * F.cross_entropy(lib, torch.arange(a.bs, device=dev))
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_([p for p in net.parameters() if p.requires_grad], 1.0)
        opt.step()
        run_l += float(loss.item())
        run_n += 1
        if step % 100 == 0:
            log(f'step {step} loss {run_l / run_n:.4f} scale {float(sc):.2f} '
                f'{(time.time() - t0) / step:.3f}s/step')
            run_l, run_n = 0.0, 0
        last = step == a.steps or (time.time() - t0) / 3600 > a.max_hours
        if step % a.eval_every == 0 or last:
            v25 = evaluate(net, fpt, batcher, E['val'], 'c25', dev, amp)
            vall = evaluate(net, fpt, batcher, E['val'], 'call', dev, amp)
            rec = dict(step=step, hours=round((time.time() - t0) / 3600, 3), val_c25=v25, val_all=vall)
            hist.write(json.dumps(rec) + '\n')
            hist.flush()
            log('EVAL', json.dumps(rec))
            if v25['mrr'] > best:
                best, best_step, bad = v25['mrr'], step, 0
                # full fp32: fp16 breaks the DreaMS Fourier frequencies (up to 5,000; fp16 error 0.33; smoke1 6 Dec)
                torch.save({k: v.detach().clone() for k, v in net.state_dict().items()},
                           os.path.join(a.out, 'best.pt'))
            else:
                bad += 1
            if bad >= a.patience:
                log('early stop at', step)
                break
        if last:
            break

    # ---------------------------------------------------------------- final: best model on val and test
    sd = torch.load(os.path.join(a.out, 'best.pt'), map_location=dev)
    net.load_state_dict({k: v.float() if v.is_floating_point() else v for k, v in sd.items()})
    out, res = {}, {}
    for which in E:
        for proto in ('c25', 'call'):
            for tag, k in (('', 0), ('_tta', a.tta)):
                if tag and not k:
                    continue
                r, ranks, scores = evaluate(net, fpt, batcher, E[which], proto, dev, amp, return_scores=True, tta=k)
                res[f'{which}_{proto}{tag}'] = r
                out[f'{which}_{proto}{tag}_ranks'] = ranks
                out[f'{which}_{proto}{tag}_scores'] = np.concatenate(scores) if scores else np.zeros(0)
    np.savez(os.path.join(a.out, 'test_scores.npz'), **out)
    run.update(best_val_c25_mrr=best, best_step=best_step, final=res, ended=time.strftime('%Y-%m-%dT%H:%M:%S'),
               hours=round((time.time() - t0) / 3600, 3))
    json.dump(run, open(os.path.join(a.out, 'run.json'), 'w'), indent=1)
    log('FINAL', json.dumps(res))


if __name__ == '__main__':
    main()
