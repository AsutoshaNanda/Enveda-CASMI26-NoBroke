"""Q04: replay the VT merge of a finished p509 harness run offline, with other merge settings (no GPU, no Kaggle).

  /opt/anaconda3/envs/casmi/bin/python src/valid/vt_replay.py --run data/work/runs/p509/clean0
It reads stages/vt_lists.json (the VT record of each molecule, with the pipeline list keys before the merge),
the final submission and the truth keys. It works on metric keys, so it needs no chemistry.
Stratum: the run did not save the files that decide which molecules VT may change. A molecule whose final list
differs from its pre-VT list is surely in it. A molecule that the replay of the run's own rule changes, but the
run did not change, is surely out. The rest are "unknown"; the report shows both choices for them.
Check: the replay of the run's own rule must give the final list of every molecule that is surely in.
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))


def merge(tower, d, rule):
    """vt_core.merge of p509 (copied unchanged in logic), on keys in place of SMILES."""
    tk = d.get("tower_keys") or []
    have = set(k for k in tk if k)
    new = [(k, sc) for k, sc in zip(d["keys"], d["s"]) if k not in have]
    L = list(tower)
    if not new or len(tk) != len(L):
        return L[:25]
    sd = d["fz_sd"] or 1.0
    tz = [((f - d["fz_mean"]) / sd if f is not None else -50.0) for f in d["tower_fz"]]
    out = []
    i = j = n = 0
    while (i < len(L) or j < len(new)) and len(out) < 25:
        c = rule.get("c1", rule["c"]) if not out else rule["c"]
        if j < len(new) and n < rule["kmax"] and len(out) + 1 >= rule["pmin"] and (i >= len(L) or new[j][1] > tz[i] + c):
            out.append(new[j][0]); j += 1; n += 1
        elif i < len(L):
            out.append(L[i]); i += 1
        else:
            break
    if rule.get("fill"):
        f0, fn = rule["fill"]
        cut = f0 - 1
        for x in L[:2]:
            if x in out:
                cut = max(cut, out.index(x) + 1)
        head = out[:cut]
        hs = set(head)
        block = [x for x, _ in new[:fn] if x not in hs]
        bs = set(block)
        out = head + block + [x for x in out[cut:] + L if x not in bs and x not in hs]
        seen = set()
        out = [x for x in out if not (x in seen or seen.add(x))][:25]
    return out


def rr(lst, key):
    lst = [k for k in lst if k][:25]
    return 1.0 / (lst.index(key) + 1) if key in lst else 0.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="data/work/runs/p509/clean0")
    ap.add_argument("--practice", default="data/work/practice/clean0")
    ap.add_argument("--out", default="logs/validation/vt_replay_clean0.csv")
    a = ap.parse_args()
    run = os.path.join(ROOT, a.run)
    V = json.load(open(os.path.join(run, "stages", "vt_lists.json")))
    truth = dict(pd.read_csv(os.path.join(ROOT, a.practice, "truth.csv"))[["molecule_id", "metric_key"]].values)
    from valid.keys import metric_key, save_cache
    sub = pd.read_csv(os.path.join(run, "submission.csv"), dtype=str, keep_default_na=False)
    final = {m: [metric_key(s) for s in x.split(";") if s][:25] for m, x in zip(sub.molecule_id, sub.smiles)}
    save_cache()
    base = dict(mode="score", c=1.0, c1=1.5, pmin=1, kmax=10, strat="notrestpos", fill=[3, 8], cmp1=True)
    ids = sorted(truth)
    sure_in, sure_out, unknown, bad = set(), set(), set(), []
    for m in ids:
        d = V.get(m)
        if d is None:
            sure_out.add(m); continue
        tower = list(d["tower_keys"])
        rep = merge(tower, d, base)
        if final[m] != tower[:25]:
            sure_in.add(m)
            if rep != final[m]:
                bad.append(m)
        elif rep != tower[:25]:
            sure_out.add(m)
        else:
            unknown.add(m)
    print(f"molecules {len(ids)}: in the stratum {len(sure_in)}, out {len(sure_out)}, unknown {len(unknown)}; "
          f"replay differs from the run for {len(bad)} of the {len(sure_in)} sure molecules")
    if bad:
        print("REPLAY_MISMATCH", bad[:10])
    grid = []
    for kmax in (0, 1, 2, 3, 5, 10, 25):
        for c in (0.5, 1.0, 1.5):
            for c1 in (1.0, 1.5, 2.0, 3.0):
                for fill in (None, [3, 8]):
                    grid.append(dict(base, kmax=kmax, c=c, c1=c1, fill=fill))
    rows = []
    for g in grid:
        for unk_in in (True, False):
            s = []
            for m in ids:
                d = V.get(m)
                tower = list(d["tower_keys"])[:25] if d else final[m]
                inside = m in sure_in or (unk_in and m in unknown)
                lst = merge(list(d["tower_keys"]), d, g) if (d and inside) else (final[m] if m in sure_out else tower)
                s.append(rr(lst, truth[m]))
            rows.append(dict(kmax=g["kmax"], c=g["c"], c1=g["c1"], fill=str(g["fill"]), unknown_in=unk_in,
                             mrr=float(np.mean(s)), per_mol=s))
    R = pd.DataFrame(rows)
    ref = R[(R.kmax == 10) & (R.c == 1.0) & (R.c1 == 1.5) & (R.fill == "[3, 8]") & R.unknown_in].iloc[0]
    print(f"replay of the run's rule: MRR {ref.mrr:.4f} (run: {np.mean([rr(final[m], truth[m]) for m in ids]):.4f})")
    R["gain"] = R.mrr - ref.mrr
    R["wins"] = [int(sum(x > y for x, y in zip(p, ref.per_mol))) for p in R.per_mol]
    R["losses"] = [int(sum(x < y for x, y in zip(p, ref.per_mol))) for p in R.per_mol]
    R.drop(columns=["per_mol"]).to_csv(os.path.join(ROOT, a.out), index=False)
    show = R[R.unknown_in].sort_values("mrr", ascending=False)
    print(show.drop(columns=["per_mol", "unknown_in"]).head(12).to_string(index=False))
    print("kmax only (c 1.0, c1 1.5, fill [3, 8]), unknown in / out:")
    k = R[(R.c == 1.0) & (R.c1 == 1.5) & (R.fill == "[3, 8]")]
    print(k.pivot(index="kmax", columns="unknown_in", values="mrr").round(4).to_string())


if __name__ == "__main__":
    main()
