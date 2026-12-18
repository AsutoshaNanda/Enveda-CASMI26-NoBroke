"""ICEBERG intensity fine-tune on timsTOF spectra (item C, 6 Dec 2026): code shared by the Kaggle runs.

The public package ahmedberatozer/casmi26-iceberg (ICEBERG 2.1, ms-pred MIT, MassSpecGym msg_all weights) is used
through its own runner module ice_runner.py: the same RDKit 2025.03 wheels, dgl / torch_scatter shims and speed patches
as the submission. The fragment generator (gen.pt) stays frozen. Only the intensity model (inten.pt) trains.

Training example = 1 timsTOF spectrum of the public Enveda-180 release (M0 v2 data, same split by structure).
Its fragment tree comes from gen.pt for the same input as at test time: canonical SMILES (stereo removed, InChI round
trip), adduct, instrument token 'QTOF' (the runner maps timsTOF to QTOF), CE bucket round(ce / 5) * 5 (min 5),
precursor m/z 0, threshold 0, max 100 fragments. The tree is stored once (build_dags.py), then the intensity model
trains on the stored trees (train_inten.py). rebuild() gives the intensity model exactly the input that
JointModel.predict_mol gives it; check_equal() proves this on real molecules.
"""
import glob
import os
import sys
import time

import numpy as np

COV = ('[M+H]+', '[M+Na]+')          # the spectra the ICE score uses (positive mode)
INSTR = 'QTOF'
MAX_NODES = 100


def find(pat):
    got = sorted(glob.glob(pat, recursive=True), key=len)
    assert got, f'not found: {pat}'
    return got[0]


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


class Env:
    """Loads the package runner, the RDKit 2025.03 site, and the 2 models."""

    def __init__(self, device='cuda', site='/tmp/ice_site', pkg=None, deterministic=True):
        if deterministic:                                   # = the runner's default (before torch / CUDA start)
            os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')
        pkg = pkg or os.path.dirname(find('/kaggle/input/**/casmi26-iceberg/ice_runner.py'))
        sys.path.insert(0, pkg)
        import ice_runner as R
        a = R.parse([pkg, 'in.json', 'out.json', '--device', device, '--site', site])
        self.rlog = R.Log(quiet=True)
        self.rdkit = R.setup_env(a, self.rlog)
        import torch
        if deterministic:
            torch.use_deterministic_algorithms(True, warn_only=True)
            torch.backends.cudnn.benchmark = False
        if device.startswith('cuda') and not torch.cuda.is_available():
            device = 'cpu'
        self.dev = device
        self.R, self.pkg, self.torch = R, pkg, torch
        self.ckpt = {f: torch.load(os.path.join(pkg, 'ckpt', f), map_location='cpu', weights_only=True)
                     for f in ('gen.pt', 'inten.pt')}
        self.jm = R.load_model(pkg, device, self.rlog)          # JointModel, eval mode, speed patches applied
        self.gen, self.inten = self.jm.gen_model_obj, self.jm.inten_model_obj
        # parameters that train (fixed one-hot tables and buckets stay frozen); recorded before any predict_mol call,
        # because predict_mol calls freeze()
        self.trainable = [n for n, p in self.inten.named_parameters() if p.requires_grad]
        import ms_pred.common as common
        from ms_pred import nn_utils
        from ms_pred.magma import fragmentation
        import dgl
        self.common, self.nn_utils, self.frag, self.dgl = common, nn_utils, fragmentation, dgl
        self.max_bb = fragmentation.FRAGMENT_ENGINE_PARAMS['max_broken_bonds']
        self.h_ind = common.element_to_ind['H']
        self.roots = {}

    # ------------------------------------------------------------------------------------------ inputs ----------
    def canon(self, smi):
        """-> canonical SMILES as predict_mol makes it, or None."""
        ok, _ = self.R.smiles_ok(smi)
        if not ok:
            return None
        c = self.common
        return c.smiles_from_inchi(c.inchi_from_smiles(c.rm_stereo(smi)))

    def root_graph(self, csmi):
        g = self.roots.get(csmi)
        if g is None:
            e = self.frag.FragmentEngine(csmi, mol_str_canonicalized=True)
            g = self.gen.tree_processor.featurize_frag(frag=e.get_root_frag(), engine=e, add_random_walk=False)['graph']
            # gen.predict_mol adds and then removes the random-walk columns with .float(): the root graph the
            # intensity model gets has float32 node features
            g.ndata['h'] = g.ndata['h'].float()
            self.roots[csmi] = g
        return g

    # -------------------------------------------------------------------------------------- tree step ----------
    def gen_batch(self, smis, adducts, ces):
        """gen.pt trees for 1 batch -> list of record dicts (numpy). Same call as JointModel.predict_mol."""
        torch = self.torch
        n = len(smis)
        with torch.no_grad():
            fp, _ = self.gen.predict_mol(
                root_smi=list(smis), collision_eng=[float(c) for c in ces], precursor_mz=[0.0] * n,
                instrument=[INSTR] * n if self.jm.embed_instrument else None, adduct=list(adducts), threshold=0.0,
                device=self.dev, max_nodes=MAX_NODES, canonical_root_smi=True)
        out = []
        for i in range(n):
            nf, na = int(fp['nfrags'][i]), int(fp['natoms'][i])
            ffv = fp['frag_form_vecs'][i, :nf].float().cpu().numpy()
            rfv = fp['root_form_vec'][i].float().cpu().numpy()
            assert np.allclose(ffv, np.round(ffv)) and np.allclose(rfv, np.round(rfv)), 'formula vectors not integer'
            bb = fp['brokens'][i, :nf].float().cpu().numpy()
            assert np.allclose(bb, np.round(bb)) and bb.max(initial=0) < 127
            out.append(dict(nf=nf, na=na, frags=fp['frags'][i, :nf, :na].cpu().numpy().astype(bool),
                            brokens=bb.astype(np.int8), mass=fp['masses_no_adduct'][i, :nf].float().cpu().numpy(),
                            ffv=np.round(ffv).astype(np.int16), rfv=np.round(rfv).astype(np.int16)))
        return out

    # --------------------------------------------------------------------- rebuild the intensity input ----------
    def rebuild(self, recs, smis, adducts, ces):
        """Stored trees -> the keyword inputs of IntenGNN.forward (= JointModel.predict_mol, lines 125-175)."""
        torch, common, nnu, dev = self.torch, self.common, self.nn_utils, self.dev
        B = len(recs)
        L = max(r['nf'] for r in recs)
        A = max(r['na'] for r in recs)
        F = recs[0]['ffv'].shape[1]
        frags = np.zeros((B, L, A), bool)
        brokens = np.zeros((B, L), np.float32)
        mass = np.zeros((B, L), np.float32)
        ffv = np.zeros((B, L, F), np.float32)
        for i, r in enumerate(recs):
            frags[i, :r['nf'], :r['na']] = r['frags']
            brokens[i, :r['nf']] = r['brokens']
            mass[i, :r['nf']] = r['mass']
            ffv[i, :r['nf']] = r['ffv']
        num_frags = torch.tensor([r['nf'] for r in recs], device=dev, dtype=torch.long)
        natoms = torch.tensor([r['na'] for r in recs], device=dev, dtype=torch.long)
        frags = torch.from_numpy(frags).to(dev)
        brokens = torch.from_numpy(brokens).to(dev)
        mass = torch.from_numpy(mass).to(dev)
        ffv = torch.from_numpy(ffv).to(dev)
        rfv = torch.from_numpy(np.stack([r['rfv'] for r in recs]).astype(np.float32)).to(dev)
        root_reprs = self.dgl.batch([self.root_graph(s) for s in smis]).to(dev)

        ind_maps = torch.arange(B, device=dev).repeat_interleave(num_frags)
        rep_roots, _, __ = nnu.slice_batched_graph(root_reprs, ind_maps)
        frag_mask = nnu.pack_padded_tensor(frags, num_frags)
        frag_graphs = nnu.batched_mask_subgraph(
            rep_roots, nnu.pack_padded_tensor(frag_mask, natoms.repeat_interleave(num_frags)), frag_mask.sum(dim=-1))
        nhs = ffv[:, :, self.h_ind]
        max_add_hs = brokens
        max_remove_hs = torch.min(brokens, nhs)
        mb = self.max_bb
        mass_offset = torch.tensor(
            [(common.ion2mass[a], -common.ELECTRON_MASS) if common.is_positive_adduct(a[-1]) else
             (common.ion2mass[a], common.ELECTRON_MASS) for a in adducts], device=dev)[:, :, None] + \
            (torch.arange(mb * 2 + 1, device=dev)[None, None, :] - mb) * common.CHEM_MASSES[self.h_ind].item()
        masses = mass[:, :, None, None] + mass_offset[:, None, :, :]
        f = lambda x: torch.tensor(x, device=dev, dtype=torch.float)
        inst = f([common.instrument2onehot_pos[INSTR]] * B) if self.jm.embed_instrument else None
        return dict(graphs=frag_graphs, root_repr=root_reprs, ind_maps=ind_maps, num_frags=num_frags, broken=brokens,
                    collision_engs=f([float(c) for c in ces]), precursor_mzs=f([0.0] * B),
                    adducts=f([common.ion2onehot_pos[a] for a in adducts]), instruments=inst,
                    max_add_hs=max_add_hs, max_remove_hs=max_remove_hs, masses=masses, root_forms=rfv, frag_forms=ffv)

    def peaks_out(self, out, inp):
        """IntenGNN.forward output -> per item (m/z, intensity) arrays, as predict_mol builds 'spec'."""
        masses = inp['masses']
        if not self.inten.include_unshifted_mz:
            masses = masses[:, :, :1, :]
        res = []
        o = out['output'][:, :, 0]
        for i, n in enumerate(inp['num_frags'].tolist()):
            res.append((masses[i, :n].reshape(-1).float().cpu().numpy(), o[i, :n].reshape(-1).float().cpu().numpy()))
        return res

    def check_equal(self, recs, smis, adducts, ces):
        """2 checks on 1 batch.
        exact : fresh gen.pt trees of THIS batch + rebuild + IntenGNN.forward vs JointModel.predict_mol of the same
                batch, peak by peak (must be equal: proves rebuild()).
        stored: the stored trees (made in other batches) vs the fresh trees. gen.pt sorts equal fragment scores in no
                fixed order, so this check is order-free: same fragment set? and for a same set, the max difference
                of the peak lists sorted by (m/z, intensity)."""
        torch = self.torch
        n, ces = len(smis), [float(c) for c in ces]
        with torch.no_grad():
            self.inten.eval()
            fresh = self.gen_batch(smis, adducts, ces)
            inp = self.rebuild(fresh, smis, adducts, ces)
            mine = self.peaks_out(self.inten.forward(**inp), inp)
            ref = self.jm.predict_mol(list(smis), collision_eng=ces, precursor_mz=[0.0] * n, adduct=list(adducts),
                                      threshold=0.0, device=self.dev, max_nodes=MAX_NODES, instrument=[INSTR] * n,
                                      binned_out=False, canonical_root_smi=True)
            inp2 = self.rebuild(recs, smis, adducts, ces)
            stored = self.peaks_out(self.inten.forward(**inp2), inp2)
        for nm, p in self.inten.named_parameters():    # predict_mol froze everything: restore the trainable set
            p.requires_grad = nm in self.trainable
        res = dict(n=n, exact_dmz=0.0, exact_dint=0.0, exact_len_diff=0, same_set=0, sorted_dmz=0.0, sorted_dint=0.0)
        for (m, it), s in zip(mine, ref['spec']):
            s = s.float().cpu().numpy()
            if len(m) != len(s):
                res['exact_len_diff'] += 1
                continue
            res['exact_dmz'] = max(res['exact_dmz'], float(np.abs(m - s[:, 0]).max(initial=0)))
            res['exact_dint'] = max(res['exact_dint'], float(np.abs(it - s[:, 1]).max(initial=0)))
        rows = lambda fr: {np.packbits(r).tobytes() for r in fr}
        for r, f, (m1, i1), (m2, i2) in zip(recs, fresh, stored, mine):
            if r['na'] != f['na'] or r['nf'] != f['nf'] or rows(r['frags']) != rows(f['frags']):
                continue
            res['same_set'] += 1
            o1, o2 = np.lexsort((i1, np.round(m1, 4))), np.lexsort((i2, np.round(m2, 4)))
            res['sorted_dmz'] = max(res['sorted_dmz'], float(np.abs(m1[o1] - m2[o2]).max(initial=0)))
            res['sorted_dint'] = max(res['sorted_dint'], float(np.abs(i1[o1] - i2[o2]).max(initial=0)))
        return res

    # ------------------------------------------------------------------------------------------ scores ----------
    def ice_sim(self, qmz, qit, prec, pmz, pit):
        """The runner's ICE similarity of 1 spectrum and 1 prediction (entropy similarity, 0.01 Da / 20 ppm)."""
        R = self.R
        qm, qp = R.prep_spectrum({'mz': qmz, 'it': qit, 'prec': prec})
        pm, pi = R.post(np.stack([pmz, pit], 1))
        if len(pm) == 0 or len(qm) == 0:
            return 0.0
        pm2, pp2 = R.prep_query(pm.astype(np.float64), pi.astype(np.float64), R.FLOOR, R.TOPK, R.POWER, R.ENTW)
        s = R.entropy_sim(qm, qp, pm2, pp2, R.TOL, R.PPM)
        return float(s) if np.isfinite(s) else 0.0


BINS = np.linspace(0, 1500, 15000)     # = TreeProcessor.bins and IntenGNN.inten_buckets (0.1 Da)


def bin_target(mz, it):
    """Peaks -> 15,000 bins, the max intensity in each bin (= TreeProcessor._process_tree with binned targets)."""
    out = np.zeros(len(BINS), np.float32)
    idx = np.clip(np.digitize(mz, BINS), 0, len(BINS) - 1)
    np.maximum.at(out, idx, it.astype(np.float32))
    return out


# ------------------------------------------------------------------------------------- stored tree files ----------
def save_part(path, recs, meta):
    """recs: list of record dicts (gen_batch) in job order; meta: dict of 1-D arrays, 1 row per job."""
    nf = np.array([r['nf'] for r in recs], np.int32)
    na = np.array([r['na'] for r in recs], np.int32)
    bits = [r['bits'] if 'bits' in r else np.packbits(r['frags'].reshape(-1)) for r in recs]
    nb = np.array([len(b) for b in bits], np.int64)
    np.savez_compressed(path, nf=nf, na=na, bits=np.concatenate(bits) if bits else np.zeros(0, np.uint8), nbits=nb,
                        brokens=np.concatenate([r['brokens'] for r in recs]), mass=np.concatenate([r['mass'] for r in recs]),
                        ffv=np.concatenate([r['ffv'] for r in recs]), rfv=np.stack([r['rfv'] for r in recs]),
                        **{f'meta_{k}': np.asarray(v) for k, v in meta.items()})


def load_parts(paths):
    """-> (records list, meta dict of arrays) over all parts, in file order."""
    recs, meta = [], {}
    for p in paths:
        z = np.load(p, allow_pickle=False)
        nf, na, nb = z['nf'], z['na'], z['nbits']
        ob = np.concatenate([[0], np.cumsum(nb)])
        of = np.concatenate([[0], np.cumsum(nf)])
        bits, br, ms, ffv, rfv = z['bits'], z['brokens'], z['mass'], z['ffv'], z['rfv']
        for i in range(len(nf)):
            fr = np.unpackbits(bits[ob[i]:ob[i + 1]])[:nf[i] * na[i]].astype(bool).reshape(nf[i], na[i])
            recs.append(dict(nf=int(nf[i]), na=int(na[i]), frags=fr, brokens=br[of[i]:of[i + 1]],
                             mass=ms[of[i]:of[i + 1]], ffv=ffv[of[i]:of[i + 1]], rfv=rfv[i]))
        for k in z.files:
            if k.startswith('meta_'):
                meta.setdefault(k[5:], []).append(z[k])
    return recs, {k: np.concatenate(v) for k, v in meta.items()}
