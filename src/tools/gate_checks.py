"""Checks for GATES.md. Each check prints 1 success token and exits 0, or prints why and exits 1.
Run from the project folder: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py NAME
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))
SLUG = "enveda-CASMI26-molecule-id-mass-spectra"
KAGGLE = "/opt/anaconda3/bin/kaggle"


def ok(token):
    print(token)
    sys.exit(0)


def fail(msg):
    print("FAIL:", msg)
    sys.exit(1)


def owner():
    out = subprocess.run([KAGGLE, "config", "view"], capture_output=True, text=True).stdout
    m = re.search(r"username:\s*(\S+)", out)
    return m.group(1) if m else fail("no Kaggle user name")


def api():
    from kaggle.api.kaggle_api_extended import KaggleApi
    a = KaggleApi()
    a.authenticate()
    return a


# ---------------------------------------------------------------- phase 0
def rows():
    import pyarrow.parquet as pq
    n = pq.ParquetFile(os.path.join(ROOT, "data/raw/train.parquet")).metadata.num_rows
    ok("ROWS_OK") if n == 2539608 else fail(f"{n} rows")


def rdkit():
    import rdkit as r
    ok("RDKIT_OK") if r.__version__ == "2026.03.3" else fail(r.__version__)


def start_here():
    t = open(os.path.join(ROOT, "START-HERE.html")).read()
    need = [f"guides/0{i}" for i in range(4, 10)]
    miss = [n for n in need if n not in t]
    ok("DOCS_OK") if not miss else fail(f"START-HERE.html has no link to {miss}")


# ---------------------------------------------------------------- phase 1
def submissions():
    subs = api().competition_submissions(SLUG)
    scored = [s for s in subs if str(getattr(s, "public_score", "") or "").strip() not in ("", "None")]
    ok("SUBMISSIONS_OK") if len(scored) >= 2 else fail(f"{len(scored)} scored submissions (need 2)")


def baseline_copies():
    errs = []
    for n in ("p509", "p505"):
        om = json.load(open(os.path.join(ROOT, "notebooks", n, "kernel-metadata.json")))
        orig = ["".join(c["source"]) for c in json.load(open(os.path.join(ROOT, "notebooks", n, om["code_file"])))["cells"]
                if c["cell_type"] == "code"]
        d = os.path.join(ROOT, "notebooks", f"casmi-baseline-{n}")
        m = json.load(open(os.path.join(d, "kernel-metadata.json")))
        new = [c["source"] if isinstance(c["source"], str) else "".join(c["source"])
               for c in json.load(open(os.path.join(d, m["code_file"])))["cells"] if c["cell_type"] == "code"]
        if orig != new:
            errs.append(f"{n}: code differs")
        for k in ("docker_image", "machine_shape", "dataset_sources", "kernel_sources", "competition_sources"):
            if m.get(k) != om.get(k):
                errs.append(f"{n}: {k} differs")
        if not m.get("is_private"):
            errs.append(f"{n}: not private")
    ok("BASELINE_COPIES_OK") if not errs else fail("; ".join(errs))


def commit_complete(name):
    o = owner()
    r = subprocess.run([KAGGLE, "kernels", "status", f"{o}/{name}"], capture_output=True, text=True)
    out = (r.stdout + r.stderr).lower()
    ok("COMMIT_OK") if "complete" in out else fail(out.strip().split("\n")[-1].replace(o, "OWNER")[:120])


def submissions_made():
    subs = api().competition_submissions(SLUG)
    ours = [s for s in subs if "baseline" in str(getattr(s, "description", "")).lower()]
    ok(f"SUBMITTED_OK {len(ours)}") if len(ours) >= 2 else fail(f"{len(ours)} baseline submissions made (need 2)")


# ---------------------------------------------------------------- phase 2
def leaks():
    from valid import config as C
    from valid.run import ensure_built
    from valid.scoring import leak_checks
    from valid.suites import suite_dir
    ensure_built()
    suites = C.BASE_SUITES + list(C.EDGE_SUITES) + C.SEALED_SUITES + list(C.SLOW_SUITES)
    bad = [(s, c[0]) for s in suites for c in leak_checks(s) if not c[1]]
    if bad:
        fail(f"{len(bad)} leak checks fail, first: {bad[0]}")
    # negative control: a copy of draw0 with NO library exclusion must FAIL the leak check
    ctrl = suite_dir("ctrl_leak")
    shutil.rmtree(ctrl, ignore_errors=True)
    shutil.copytree(suite_dir("draw0"), ctrl)
    import numpy as np
    np.save(os.path.join(ctrl, "library_exclude.npy"), np.array([], dtype=np.int64))
    try:
        ctrl_fails = any(not c[1] for c in leak_checks("ctrl_leak"))
    finally:
        shutil.rmtree(ctrl, ignore_errors=True)
    ok(f"LEAKS_OK {len(suites)} suites, control fails as expected") if ctrl_fails else fail("the control did not fail")


def rule():
    from valid.run import evaluate
    worse = evaluate("libsearch3", "libsearch10", "full")["decision"]
    better = evaluate("libsearch10", "libsearch3", "full")["decision"]
    if worse["accept"] or not better["accept"]:
        fail(f"worse accepted={worse['accept']} better accepted={better['accept']}")
    ok("RULE_OK reject worse, accept better")


def harness():
    errs = []
    for n in ("casmi-harness-p509-slow0", "casmi-harness-p505-slow0"):
        d = os.path.join(ROOT, "notebooks", n)
        m = json.load(open(os.path.join(d, "kernel-metadata.json")))
        size = os.path.getsize(os.path.join(d, m["code_file"]))
        if not (m.get("is_private") and m.get("docker_image") and m.get("machine_shape") == "NvidiaTeslaT4"):
            errs.append(f"{n}: metadata")
        if size >= 1_000_000:
            errs.append(f"{n}: {size} bytes")
        if not any(s.endswith("/casmi-valid-pack") for s in m["dataset_sources"]):
            errs.append(f"{n}: no pack")
        nb = json.load(open(os.path.join(d, m["code_file"])))
        code_cells = [c["source"] for c in nb["cells"] if c["cell_type"] == "code"]
        code = "\n".join(code_cells[1:])  # the first code cell is the harness; it must read the real input
        if "/kaggle/input" in code:
            errs.append(f"{n}: /kaggle/input left outside the harness cell")
    ok("HARNESS_OK") if not errs else fail("; ".join(errs))


def pack_uploaded():
    o = owner()
    found = [d for d in api().dataset_list(mine=True, search="casmi-valid-pack") if str(d.ref).endswith("/casmi-valid-pack")]
    if not found:
        fail("the pack is not on Kaggle")
    d = found[0]
    priv = getattr(d, "is_private", None)
    if priv is None:
        priv = getattr(d, "isPrivate", None)
    ok("PACK_OK private") if priv is True else fail(f"pack found, private = {priv}")


def run_started(name):
    m = re.match(r"casmi-harness-(p\d+)-(slow\d)$", name)
    if m and os.path.exists(os.path.join(ROOT, f"data/work/runs/{m.group(1)}/{m.group(2)}/harness_manifest.json")):
        ok("RUN_OK complete (result fetched)")  # a Kaggle or a Colab run, checked by fetch.py
    o = owner()
    r = subprocess.run([KAGGLE, "kernels", "status", f"{o}/{name}"], capture_output=True, text=True)
    out = (r.stdout + r.stderr).lower()
    m = re.search(r"(queued|running|complete|error|cancel\w*)", out)
    st = m.group(1) if m else "unknown"
    ok(f"RUN_OK {st}") if st in ("queued", "running", "complete") else fail(f"status {st}")


def fetched():
    miss = [m for m in ("p509", "p505") if not (
        os.path.exists(os.path.join(ROOT, f"data/work/runs/{m}/slow0/submission.csv")) and
        os.path.exists(os.path.join(ROOT, f"data/work/runs/{m}/slow0/harness_manifest.json")))]
    ok("FETCH_OK") if not miss else fail(f"no checked result for {miss}")


def colab_env():
    """A Colab result counts only if its run used the package versions of the pinned Kaggle image."""
    pins = json.load(open(os.path.join(ROOT, "data/work/export/casmi-colab-harness/pins.json")))
    seen = []
    for m in ("p509", "p505"):
        d = os.path.join(ROOT, f"data/work/runs/{m}/slow0")
        if not os.path.exists(os.path.join(d, "harness_manifest.json")):
            fail(f"no fetched slow0 result for {m}")
        where = json.load(open(os.path.join(d, "harness_manifest.json"))).get("where", "kaggle")
        if where == "colab":
            env = json.load(open(os.path.join(d, "env.json")))
            if env.get("pins") != pins[m]["pins"] or env.get("exit") != 0:
                fail(f"{m}: Colab run pins or exit differ: {env.get('pins')} exit {env.get('exit')}")
        seen.append(f"{m}={where}")
    ok("COLAB_ENV_OK " + " ".join(seen))


def layer_history():
    path = os.path.join(ROOT, "logs", "layer-history.json")
    if not os.path.exists(path):
        fail("logs/layer-history.json does not exist (run: cd src && python -m valid.layer_history)")
    h = json.load(open(path))
    st = [x for x in h["stages"] if x.get("practice") is not None]
    if len(st) < 5:
        fail(f"only {len(st)} stages have a practice score (need 5)")
    rising = st[-1]["practice"] > st[0]["practice"]
    ok(f"LAYER_HISTORY_OK spearman {h['spearman']}") if h["spearman"] >= 0.8 and rising else \
        fail(f"spearman {h['spearman']} (need 0.8), last stage above first: {rising}")


def class3_real():
    """Q01b, lesson L30: the fair suite is clean0 (L29), so the class 3 run is p509 on clean0c3. The harness blocks
    the answers in the database stores and scans FARM again. The VT table keeps its answers (the method under test)."""
    bad, rep = [], {}
    for m in ("p509",):
        path = os.path.join(ROOT, f"data/work/runs/{m}/clean0c3/harness_manifest.json")
        if not os.path.exists(path):
            fail(f"no fetched clean0c3 result for {m}")
        man = json.load(open(path))
        c3 = man.get("class3_candidates_left")
        rep = man.get("class3_block") or {}
        if c3 is None:
            bad.append(f"{m}: the run did not block the candidate stores (no class3_candidates_left)")
        elif c3 != 0:
            bad.append(f"{m}: {c3} class 3 answers still in database stores")
        elif not rep.get("class3_hits_before"):
            bad.append(f"{m}: the probe found no answer to block (a weak test)")
        elif not man.get("submission_found"):
            bad.append(f"{m}: the run wrote no submission")
    if bad:
        fail("; ".join(bad))
    ok(f"CLASS3_OK blocked {rep.get('rows_blocked')} rows in {len(rep.get('stores_blocked', {}))} stores")


def gate2():
    """Practice order of p509 and p505 = board order; practice level within 0.02 of the board (class-mix fixed)."""
    path = os.path.join(ROOT, "logs", "gate2.json")
    if not os.path.exists(path):
        fail("logs/gate2.json does not exist (needs the 2 board scores and the 2 harness results)")
    g = json.load(open(path))
    same_order = (g["practice"]["p509"] > g["practice"]["p505"]) == (g["board"]["p509"] > g["board"]["p505"])
    level = max(abs(g["practice"][k] - g["board"][k]) for k in ("p509", "p505"))
    ok("GATE2_OK") if same_order and level <= 0.02 else fail(f"order same={same_order}, level gap {level:.3f}")


# ---------------------------------------------------------------- phase 3
def origin():
    path = os.path.join(ROOT, "logs", "origin-list.csv")
    if not os.path.exists(path):
        fail("logs/origin-list.csv does not exist")
    import pandas as pd
    t = pd.read_csv(path, dtype=str).fillna("")
    need = set()
    for n in ("p509", "p505"):
        m = json.load(open(os.path.join(ROOT, "notebooks", n, "kernel-metadata.json")))
        need |= set(m.get("dataset_sources", [])) | set(m.get("kernel_sources", []))
    have = set(t["source"])
    miss = sorted(need - have)
    badrow = t[~t["status"].isin(["ok", "risk", "remove"]) | (t["licence"] == "") | (t["training_code"] == "")]
    if miss or len(badrow):
        fail(f"{len(miss)} inputs missing, {len(badrow)} rows incomplete")
    ok(f"ORIGIN_OK {len(need)} inputs")


def risks_resolved():
    import pandas as pd
    t = pd.read_csv(os.path.join(ROOT, "logs", "origin-list.csv"), dtype=str).fillna("")
    open_risks = t[t["status"] == "risk"]
    ok("RISKS_OK") if len(open_risks) == 0 else fail(f"{len(open_risks)} open risks: " + "; ".join(open_risks["source"]))


# ---------------------------------------------------------------- phase 4
def m0_ckpt():
    pts = [p for p in glob.glob(os.path.join(ROOT, "models/glacier_tims/**/*.ckpt"), recursive=True) +
           glob.glob(os.path.join(ROOT, "models/glacier_tims/**/*.pt"), recursive=True) if os.path.getsize(p) > 1_000_000]
    logs = glob.glob(os.path.join(ROOT, "logs/glacier_tims*"))
    ok("M0_CKPT_OK") if pts and logs else fail(f"{len(pts)} checkpoints, {len(logs)} training logs on this computer")


def m0_cosine():
    path = os.path.join(ROOT, "data/work/m0/cosine_check.json")
    if not os.path.exists(path):
        fail("no cosine check yet")
    g = json.load(open(path))
    ok("M0_COS_OK") if g["new_mean_cosine"] - g["old_mean_cosine"] >= 0.02 else fail(f"gain {g['new_mean_cosine'] - g['old_mean_cosine']:+.3f}")


def champion_real():
    c = json.load(open(os.path.join(ROOT, "logs", "champion.json")))
    ok(f"CHAMPION_OK {c['method']}") if c["method"] not in ("libsearch10", "libsearch3") else fail(f"champion is the test method {c['method']}")


# ---------------------------------------------------------------- phase 5
def final():
    path = os.path.join(ROOT, "logs", "final-selection.json")
    if not os.path.exists(path):
        fail("logs/final-selection.json does not exist")
    f = json.load(open(path))
    sel = f.get("selections", [])
    conds = [len(sel) == 2, any(not s.get("uses_vt", True) for s in sel),
             all(s.get("run_hours", 99) < 9 for s in sel), f.get("sealed_verdict") in ("CONFIRMED", "NOT CONTRADICTED"),
             f.get("models_and_logs_copied") is True]
    ok("FINAL_OK") if all(conds) else fail(f"conditions {conds}")


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else ""
    fn = globals().get(name)
    if fn is None:
        fail(f"unknown check {name}")
    fn(*sys.argv[2:])
