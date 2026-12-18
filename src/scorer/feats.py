"""Molecule features of the isomer scorer (shared by training and the Kaggle step; RDKit 2026.03.3 on both sides).

A molecule becomes a sparse count vector (indices, counts) over 7,335 features:
  0..4095     Morgan count fingerprint, radius 3 (substructures up to 3 bonds from an atom)
  4096..6143  atom-pair count fingerprint (pairs of atoms and their bond distance)
  6144..7167  topological-torsion count fingerprint (chains of 4 atoms)
  7168..7334  MACCS keys (167 fixed substructure questions)
Stereo is ignored (the metric removes it).
"""
import numpy as np
from rdkit import Chem, RDLogger
from rdkit.Chem import MACCSkeys, rdFingerprintGenerator

RDLogger.DisableLog('rdApp.*')
N_FEAT = 4096 + 2048 + 1024 + 167
_MG = rdFingerprintGenerator.GetMorganGenerator(radius=3, fpSize=4096)
_AP = rdFingerprintGenerator.GetAtomPairGenerator(fpSize=2048)
_TT = rdFingerprintGenerator.GetTopologicalTorsionGenerator(fpSize=1024)


def mol_feats(smiles):
    """(int16 indices, uint8 counts) or None for a bad SMILES."""
    try:
        m = Chem.MolFromSmiles(smiles)
        if m is None:
            return None
        parts = []
        for base, gen in ((0, _MG), (4096, _AP), (6144, _TT)):
            d = gen.GetCountFingerprint(m).GetNonzeroElements()
            if d:
                k = np.fromiter(d.keys(), dtype=np.int64)
                v = np.fromiter(d.values(), dtype=np.int64)
                parts.append((k + base, v))
        mk = np.array(list(MACCSkeys.GenMACCSKeys(m).GetOnBits()), dtype=np.int64)
        if len(mk):
            parts.append((mk + 7168, np.ones(len(mk), dtype=np.int64)))
        idx = np.concatenate([p[0] for p in parts]) if parts else np.zeros(0, np.int64)
        val = np.concatenate([p[1] for p in parts]) if parts else np.zeros(0, np.int64)
        o = np.argsort(idx, kind='stable')
        return idx[o].astype(np.int16), np.clip(val[o], 1, 255).astype(np.uint8)
    except Exception:
        return None
