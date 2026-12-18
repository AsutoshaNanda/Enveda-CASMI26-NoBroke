"""The official metric key, with a disk cache (the tautomer step is slow)."""
import os

import pandas as pd
from rdkit import Chem, RDLogger
from rdkit.Chem.MolStandardize import rdMolStandardize

from . import config as C

RDLogger.DisableLog("rdApp.*")
_ENUM = rdMolStandardize.TautomerEnumerator()
_CACHE = None
_NEW = {}


def _key(smiles):
    try:
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            return None
        Chem.RemoveStereochemistry(mol)
        return Chem.MolToInchiKey(_ENUM.Canonicalize(mol))[:14]
    except Exception:
        return None


def _load():
    global _CACHE
    if _CACHE is None:
        k = pd.read_parquet(C.KEYS, columns=["normalized_smiles", "metric_key"])
        _CACHE = dict(zip(k["normalized_smiles"], k["metric_key"]))
        if os.path.exists(C.KEY_CACHE):
            c = pd.read_parquet(C.KEY_CACHE)
            _CACHE.update(zip(c["smiles"], c["metric_key"]))
    return _CACHE


def metric_key(smiles):
    """Official key: stereo removed, canonical tautomer, InChIKey first 14 characters."""
    cache = _load()
    if smiles in cache:
        return cache[smiles]
    k = _key(smiles)
    cache[smiles] = k
    _NEW[smiles] = k
    return k


def save_cache():
    if not _NEW:
        return
    new = pd.DataFrame({"smiles": list(_NEW), "metric_key": list(_NEW.values())})
    if os.path.exists(C.KEY_CACHE):
        new = pd.concat([pd.read_parquet(C.KEY_CACHE), new]).drop_duplicates("smiles")
    new.to_parquet(C.KEY_CACHE, index=False)
    _NEW.clear()
