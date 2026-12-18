"""What each pipeline layer adds on a clean practice suite (the user's rule of 1 Dec: keep a risky input only if a
test shows that it helps).

  cd src && /opt/anaconda3/envs/casmi/bin/python -m valid.layer_effects --method p512icegl --suite clean0

A harness run saves the answer list before each layer (stages/submission_pre_<layer>.csv) and the lists before
the VT merge (stages/vt_lists.json, "tower_keys"). The effect of a layer is the list after it minus the list
before it, for each molecule. The layer order is the order of the notebook cells. The weights are the board
weights of the suite (with the L35 rare-adduct share for clean suites). Writes logs/validation/layer_effects_<method>_<suite>.csv.
Limits: a layer that 2 inputs feed cannot be split; a layer that runs inside the base pipeline has no stage file.
"""
import argparse
import json
import os
import re

import numpy as np
import pandas as pd

from valid import config as C
from valid.keys import metric_key, save_cache
from valid.scoring import board_scores, cluster_bootstrap, molecule_features
from valid.suites import boards_for, load_suite, molecule_weights

NOTEBOOK = {"p512icegl": "notebooks/p512icegl/p512icegl.ipynb", "p509": "notebooks/p509/casmi26-lb-0-509-47-7m-virtual-natural-products.ipynb",
            "p512icegl_novt": "notebooks/p512icegl-novt/p512icegl-novt.ipynb"}
# layer -> the risk inputs (logs/origin-list.csv) that feed it; read from the notebook cells on 1 Dec
INPUTS = {
    "n1c": "-", "n1c_dl1": "-", "dualsync": "-", "n035net": "-",
    "apex_extlib": "casmi26-extlib-gnps-full",
    "p5tail": "casmi26-pubchem-popularity-prior (+ Engine 1)",
    "fr325": "casmi26-fr3to25-clean",
    "aprior": "-", "uniq": "-", "npx": "-", "npf": "-", "e180x": "-",
    "VT": "casmi26-vt0, casmi26-vtlp, casmi26-vtpid (p512), casmi26-scorer-v2",
    "icegl2": "casmi26-glacier, casmi26-iceberg",
}


def stage_order(method):
    nb = json.load(open(os.path.join(C.ROOT, NOTEBOOK[method])))
    seen = []
    for c in nb["cells"]:
        if c["cell_type"] != "code":
            continue
        for n in re.findall(r"submission_pre_(\w+?)\.csv", "".join(c["source"])):
            if n not in seen and n != "icegl2":
                seen.append(n)
    return seen


def rr_of(lists, truth):
    """lists: molecule_id -> list of metric keys (already keys)."""
    t = dict(zip(truth["molecule_id"], truth["metric_key"]))
    out = {}
    for m, k in t.items():
        ks = lists.get(m, [])[:25]
        out[m] = 1.0 / (ks.index(k) + 1) if k in ks else 0.0
    return pd.Series(out)


def key_lists(path):
    sub = pd.read_csv(path, dtype=str, keep_default_na=False)
    return {m: [metric_key(s) for s in x.split(";") if s][:25] for m, x in zip(sub["molecule_id"], sub["smiles"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--method", default="p512icegl")
    ap.add_argument("--suite", default="clean0")
    a = ap.parse_args()
    run = os.path.join(C.RUNS, a.method, a.suite)
    st = os.path.join(run, "stages")
    truth = load_suite(a.suite)["truth"]
    feat = molecule_features(a.suite)
    b = boards_for(a.suite)["private"]

    order = [n for n in stage_order(a.method) if os.path.exists(os.path.join(st, f"submission_pre_{n}.csv"))]
    files = [("base (public0466)", os.path.join(st, "submission_public0466.csv"))]
    files += [(n, os.path.join(st, f"submission_pre_{n}.csv")) for n in order]
    lists = [(name, key_lists(p)) for name, p in files]
    final = key_lists(os.path.join(run, "submission.csv"))
    pre_ice = key_lists(os.path.join(st, "submission_pre_icegl2.csv")) if os.path.exists(os.path.join(st, "submission_pre_icegl2.csv")) else final
    if os.path.exists(os.path.join(st, "vt_lists.json")):     # a run without the VT cell (Q14) has no VT layer
        vt = json.load(open(os.path.join(st, "vt_lists.json")))
        # the list before the VT merge: tower_keys; a molecule without a VT entry keeps its post-VT list
        pre_vt = {m: (list(vt[m]["tower_keys"])[:25] if m in vt else pre_ice.get(m, [])) for m in pre_ice}
        lists.append(("VT", pre_vt))
    if pre_ice is not final:
        lists.append(("icegl2", pre_ice))
    lists.append(("final", final))

    rrs = [(n, rr_of(l, truth)) for n, l in lists]
    w = molecule_weights(feat)
    rows = []
    for (layer, before), (_, after) in zip(rrs[:-1], rrs[1:]):
        if layer.startswith("base"):
            layer_name = "stages 5 and 6 (DocPrior, mass prior, dedup; base pipeline)"
        else:
            layer_name = layer
        d = (after - before).reindex(feat.index).fillna(0)
        bt = cluster_bootstrap(d, feat)
        bd = board_scores(after, b) - board_scores(before, b)
        rows.append({"layer": layer_name, "inputs": INPUTS.get(layer, "-" if not layer.startswith("base") else
                                                              "casmi26-pubchem-popularity-prior, v4g bundle"),
                     "gain_weighted": round(float((w * d).sum()), 4), "gain_boards": round(float(bd.mean()), 4),
                     "p_positive": round(bt["p_positive"], 3), "up": int((d > 0).sum()), "down": int((d < 0).sum()),
                     "level_after": round(float((w * after.reindex(feat.index).fillna(0)).sum()), 4)})
    out = pd.DataFrame(rows)
    path = os.path.join(C.REPORTS, f"layer_effects_{a.method}_{a.suite}.csv")
    out.to_csv(path, index=False)
    save_cache()
    pd.set_option("display.width", 250)
    pd.set_option("display.max_colwidth", 60)
    print(out.to_string(index=False))
    print(f"start level {float((w * rrs[0][1].reindex(feat.index).fillna(0)).sum()):.4f}; written {os.path.relpath(path, C.ROOT)}")


if __name__ == "__main__":
    main()
