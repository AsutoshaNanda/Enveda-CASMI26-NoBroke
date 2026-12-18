"""Q04: write practice submissions of p509 with other VT merge settings, from a finished harness run (no GPU).

  /opt/anaconda3/envs/casmi/bin/python src/valid/vt_variants.py --suite clean0c3 --kmax 1 0 25
It replays the VT merge (vt_replay.merge) on the run's own pre-VT lists (stages/vt_lists.json) and writes
data/work/runs/p509_kmax<K>/<suite>/submission.csv. A molecule whose final list equals its pre-VT list keeps the
run's own list (outside the stratum, see vt_replay.py). A key without SMILES gets a unique dummy structure, so
each item keeps its rank; the truth key gets the truth SMILES. The harness side files are copied, so the
scorer drops the same molecules as for p509.
This is the same code that wrote the clean0 files on 1 Dec (saved here so that it can run again).
"""
import argparse
import json
import os
import shutil
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "src", "valid"))
from vt_replay import merge, rr  # noqa: E402
from valid.keys import metric_key, save_cache  # noqa: E402

BASE = dict(mode="score", c=1.0, c1=1.5, pmin=1, kmax=10, strat="notrestpos", fill=[3, 8], cmp1=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suite", required=True)
    ap.add_argument("--kmax", type=int, nargs="+", default=[1, 0])
    a = ap.parse_args()
    run = os.path.join(ROOT, "data", "work", "runs", "p509", a.suite)
    V = json.load(open(os.path.join(run, "stages", "vt_lists.json")))
    truth = pd.read_csv(os.path.join(ROOT, "data", "work", "practice", a.suite, "truth.csv"))
    T, TS = dict(zip(truth.molecule_id, truth.metric_key)), dict(zip(truth.metric_key, truth.smiles))
    sub = pd.read_csv(os.path.join(run, "submission.csv"), dtype=str, keep_default_na=False)
    for kmax in a.kmax:
        rows, s_key, dummies, fills = [], [], 0, 0
        for m, x in zip(sub.molecule_id, sub.smiles):
            fs = [s for s in x.split(";") if s][:25]
            fk = [metric_key(s) for s in fs]
            d = V.get(m)
            if d is None or fk == list(d["tower_keys"])[:25]:
                rows.append((m, x)); s_key.append(rr(fk, T[m])); continue
            k2s = {k: s for k, s in zip(d["keys"], d["smiles"])}
            for k, s in zip(fk, fs):
                k2s[k] = s
            new = merge(list(d["tower_keys"]), d, dict(BASE, kmax=kmax))[:25]
            lst = []
            for i, k in enumerate(new):
                if k in k2s:
                    lst.append(k2s[k])
                elif k == T[m]:
                    lst.append(TS[k]); fills += 1
                else:
                    lst.append("C" * (40 + i)); dummies += 1  # a unique wrong structure keeps the rank of each item
            rows.append((m, ";".join(lst))); s_key.append(rr(new, T[m]))
        out = os.path.join(ROOT, "data", "work", "runs", f"p509_kmax{kmax}", a.suite)
        os.makedirs(out, exist_ok=True)
        pd.DataFrame(rows, columns=["molecule_id", "smiles"]).to_csv(os.path.join(out, "submission.csv"), index=False)
        for f in ("harness_dropped.csv", "external_presence.csv", "harness_manifest.json"):
            if os.path.exists(os.path.join(run, f)):
                shutil.copyfile(os.path.join(run, f), os.path.join(out, f))
        print(f"p509_kmax{kmax} / {a.suite}: key-level MRR {sum(s_key) / len(s_key):.4f}; "
              f"dummy items {dummies}; true-answer fills {fills}")
    save_cache()


if __name__ == "__main__":
    main()
