"""Isomer scorer: DreaMS spectrum encoder (pretrained, last layers trained) + sparse fingerprint molecule encoder.
score(spectrum, molecule) = scale * cosine(spec_vec, mol_vec). Needs dreams_minimal_model.py on sys.path
(hengck23-dreams-enveda-casmi26 in dmitriigluzdov/casmi26-attributed-v4g-reproduction-assets).

The DreaMS forward is the released one with 2 exact rewrites for speed and memory:
  1. graphormer bias: sum_k (f_ik - f_jk) = sum_k f_ik - sum_k f_jk  (no B x N x N x 980 tensor)
  2. Fourier features and attention logits in float32 (the m/z frequencies reach 5,000 per Da: bf16 breaks them)
check_equal() compares it with the released forward.
"""
import math

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

import dreams_minimal_model as dm

N_META = 6   # mode, CE mean, CE spread, timsTOF flag, log precursor m/z, test-adduct flag


def dreams_input(mz, it, npk, prec):
    """Batch arrays (B,100) m/z, (B,100) height, (B,) peak count, (B,) precursor -> (B,101,2) DreaMS tensor.
    The stored peaks are already the pipeline-filtered top 100 in m/z order, normalised to the base peak."""
    B = mz.shape[0]
    x = torch.zeros(B, 101, 2, dtype=torch.float32, device=mz.device)
    x[:, 0, 0] = prec
    x[:, 0, 1] = dm.PRECURSOR_INTENSITY
    x[:, 1:, 0] = mz
    x[:, 1:, 1] = it.float()
    return x


class SpecEncoder(nn.Module):
    def __init__(self, dreams_state, n_adducts, n_train_layers=2, out_dim=512, drop=0.1):
        super().__init__()
        self.dreams = dm.DreaMSEmbeddingModel()
        if dreams_state is not None:
            sd = dm._clean_state_dict(dm._unwrap_state_dict(torch.load(dreams_state, map_location='cpu',
                                                                          weights_only=True)))
            missing, _ = self.dreams.load_state_dict(sd, strict=False)
            assert [k for k in missing if k != 'backbone.fourier_enc.b'] == [], missing
        self.n_frozen = dm.N_LAYERS - n_train_layers
        bb = self.dreams.backbone
        te = bb.transformer_encoder
        frozen = [bb.ff_peak, bb.fourier_enc, bb.ff_fourier]
        for i in range(self.n_frozen):
            frozen += [te.atts[i], te.ffs[i], te.scales[2 * i], te.scales[2 * i + 1]]
        for m in frozen:
            for p in m.parameters():
                p.requires_grad_(False)
        self.frozen_modules = frozen
        self.add_emb = nn.Embedding(n_adducts + 1, 64)
        self.meta = nn.Sequential(nn.Linear(64 + N_META, 128), nn.GELU())
        self.proj = nn.Sequential(nn.Linear(2 * dm.D_MODEL + 128, 1024), nn.GELU(), nn.Dropout(drop),
                                  nn.Linear(1024, out_dim))

    def dreams_params(self):
        return [p for p in self.dreams.parameters() if p.requires_grad]

    def _att(self, i, x, pad, bias, train):
        att = self.dreams.backbone.transformer_encoder.atts[i]
        bs, n, _ = x.shape
        q, k, v = att.proj_qkv(x, x, x)
        q = q.reshape(bs, n, att.n_heads, att.head_dim).transpose(1, 2)
        k = k.reshape(bs, n, att.n_heads, att.head_dim).transpose(1, 2)
        v = v.reshape(bs, n, att.n_heads, att.head_dim).transpose(1, 2)
        w = torch.matmul(q.float(), k.float().transpose(-2, -1)) * att.scale + bias
        w = w.masked_fill(pad[:, None, :, None], -1e9)          # = released masking (query rows)
        w = F.softmax(w, dim=-1)
        w = F.dropout(w, p=att.dropout, training=train)
        out = torch.matmul(w.to(v.dtype), v).transpose(1, 2).reshape(bs, n, att.d_model)
        return att.proj_o(out)

    def _layer(self, i, x, pad, bias, train):
        te = self.dreams.backbone.transformer_encoder
        r = x
        x = r + F.dropout(self._att(i, te.scales[2 * i](x), pad, bias, train), p=dm.RESIDUAL_DROPOUT, training=train)
        r = x
        return r + F.dropout(te.ffs[i](te.scales[2 * i + 1](x)), p=dm.RESIDUAL_DROPOUT, training=train)

    def backbone(self, spec):
        """spec (B,101,2) float32 -> token states (B,101,1024) after the final norm, and the pad mask."""
        bb = self.dreams.backbone
        te = bb.transformer_encoder
        train = self.training
        pad = spec[:, :, 0] == 0
        with torch.no_grad():
            with torch.autocast(device_type=spec.device.type, enabled=False):
                four = bb.fourier_enc(spec[..., [0]].float())
            ffour = bb.ff_fourier(four)
            peak = bb.ff_peak(spec / spec.new_tensor([dm.MAX_MZ, 1.0]))
            x = torch.cat([peak, ffour], dim=-1)
            s = ffour.float().sum(-1)
            bias = (s[:, :, None] - s[:, None, :]).unsqueeze(1)
            for i in range(self.n_frozen):
                x = self._layer(i, x, pad, bias, False)
        x = x.detach()
        for i in range(self.n_frozen, dm.N_LAYERS):
            x = self._layer(i, x, pad, bias, train)
        return te.scales[-1](x), pad

    def forward(self, spec, add, meta):
        x, pad = self.backbone(spec)
        cls = self.dreams.head(x[:, 0])                                   # the DreaMS embedding
        msk = (~pad[:, 1:]).unsqueeze(-1).to(x.dtype)
        mean = (x[:, 1:] * msk).sum(1) / msk.sum(1).clamp(min=1)
        m = self.meta(torch.cat([self.add_emb(add), meta], dim=-1))
        return self.proj(torch.cat([cls, mean, m], dim=-1))


class MolEncoder(nn.Module):
    def __init__(self, n_feat, d=1024, out_dim=512, drop=0.1):
        super().__init__()
        self.bag = nn.EmbeddingBag(n_feat, d, mode='sum')
        nn.init.normal_(self.bag.weight, std=0.02)
        self.mlp = nn.Sequential(nn.LayerNorm(d), nn.GELU(), nn.Linear(d, d), nn.GELU(), nn.Dropout(drop),
                                 nn.Linear(d, out_dim))

    def forward(self, idx, w, offsets):
        return self.mlp(self.bag(idx, offsets, per_sample_weights=w))


class Scorer(nn.Module):
    def __init__(self, dreams_state, n_adducts, n_feat, n_train_layers=2):
        super().__init__()
        self.spec = SpecEncoder(dreams_state, n_adducts, n_train_layers)
        self.mol = MolEncoder(n_feat)
        self.log_scale = nn.Parameter(torch.tensor(math.log(10.0)))

    def scale(self):
        return self.log_scale.exp().clamp(max=50.0)


class FpTable:
    """Sparse molecule features on the device; gather(sids) -> EmbeddingBag inputs."""

    def __init__(self, off, idx, val, device):
        self.off = torch.as_tensor(off, dtype=torch.int64, device=device)
        self.idx = torch.as_tensor(idx.astype(np.int32), device=device)
        self.w = torch.log1p(torch.as_tensor(val, device=device).float()).to(torch.float16)
        self.device = device

    def gather(self, sids):
        sids = torch.as_tensor(sids, dtype=torch.int64, device=self.device).reshape(-1)
        st = self.off[sids]
        ln = self.off[sids + 1] - st
        offs = torch.cumsum(ln, 0) - ln
        tot = int(ln.sum().item())
        pos = torch.repeat_interleave(st - offs, ln, output_size=tot) + torch.arange(tot, device=self.device)
        return self.idx[pos].long(), self.w[pos].float(), offs


def check_equal(state_path, n=4, seed=0):
    """Max |difference| between the released DreaMS embedding and SpecEncoder's DreaMS head output (float32, CPU)."""
    torch.manual_seed(seed)
    ref = dm.DreaMSEmbeddingModel()
    sd = dm._clean_state_dict(dm._unwrap_state_dict(torch.load(state_path, map_location='cpu', weights_only=True)))
    ref.load_state_dict(sd, strict=False)
    ref.eval()
    enc = SpecEncoder(state_path, 17)
    enc.eval()
    rng = np.random.default_rng(seed)
    specs = []
    for _ in range(n):
        k = int(rng.integers(5, 100))
        mz = np.sort(rng.uniform(50, 500, k)).astype(np.float32)
        it = rng.uniform(0.01, 1, k).astype(np.float32)
        specs.append(dm.preprocess_spectrum(mz, it, 520.0))
    x = torch.as_tensor(np.stack(specs))
    with torch.no_grad():
        a = ref(x)
        h, _ = enc.backbone(x)
        b = enc.dreams.head(h[:, 0])
    return float((a - b).abs().max()), float(a.abs().mean())
