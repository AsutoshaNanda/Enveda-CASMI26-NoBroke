"""The validation pipeline: 1 command for any method. Run from the src/ folder:

  python -m valid.run --build                               build edge suites and boards (once)
  python -m valid.run --method libsearch10 --tier full      score 1 method
  python -m valid.run --method NEW --base OLD --tier full   paired test of a change, with the decision
  python -m valid.run --method NEW --base OLD --log         also add a row to logs/experiments.csv
  python -m valid.run --check-file submissions/x.csv        format check before a Kaggle submission
  python -m valid.run --export                              pack the suites for Kaggle or Colab runs

Steps of a method run: build -> leak checks -> run or find the submissions -> format check
-> scores on boards -> class-mix test -> slices -> (paired test and decision) -> report.
"""
import argparse
import datetime as dt
import importlib
import json
import os
import sys
import time

import numpy as np
import pandas as pd

from . import config as C
from .keys import save_cache
from .scoring import (board_scores, check_format, check_kaggle_file, cluster_bootstrap, leak_checks, mix_score,
                      molecule_features, molecule_rr, slice_table)
from .suites import boards_for, build_edges, load_suite, suite_dir


def log(msg):
    print(msg, flush=True)


def ensure_built():
    for s in C.BASE_SUITES:
        if not os.path.exists(os.path.join(suite_dir(s), "truth.csv")):
            sys.exit(f"missing {s}: run src/03_make_practice.py first")
    build_edges()
    from .suites import build_slow
    build_slow()
    for s in C.BASE_SUITES + list(C.EDGE_SUITES) + C.SEALED_SUITES + list(C.SLOW_SUITES):
        if os.path.exists(os.path.join(suite_dir(s), "truth.csv")):
            boards_for(s)


def run_dir(method, suite):
    return os.path.join(C.RUNS, method, suite)


def get_submission(method, suite, rerun=False):
    spec = C.METHODS[method]
    path = os.path.join(run_dir(method, suite), "submission.csv")
    if spec["type"] == "local" and (rerun or not os.path.exists(path)):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        mod, fn = spec["fn"].split(":")
        t0 = time.time()
        getattr(importlib.import_module(mod), fn)(load_suite(suite), path, **spec.get("params", {}))
        log(f"    ran {method} on {suite} in {time.time() - t0:.0f} s")
    return path if os.path.exists(path) else None


def score_method(method, suites, rerun=False):
    """rr for each suite (Series indexed by molecule_id). Suites without a file are skipped."""
    out, problems = {}, []
    for s in suites:
        path = get_submission(method, s, rerun)
        if path is None:
            problems.append(f"{method}: no submission for {s} (expected {os.path.relpath(path or run_dir(method, s), C.ROOT)})")
            continue
        sub = pd.read_csv(path)
        truth = load_suite(s)["truth"]
        # Harness runs get only timsTOF spectra (the hidden test is timsTOF only, lesson L25). The molecules
        # without one are listed in harness_dropped.csv and left out of the score (never counted as 0).
        drop = os.path.join(run_dir(method, s), "harness_dropped.csv")
        if os.path.exists(drop):
            dropped = set(pd.read_csv(drop)["molecule_id"].astype(str))
            truth = truth[~truth["molecule_id"].astype(str).isin(dropped)]
            problems.append(f"{method} / {s}: {len(dropped)} molecules without a timsTOF spectrum left out (harness input)")
        errors, warns, _ = check_format(sub, truth["molecule_id"].tolist())
        for e in errors:
            problems.append(f"{method} / {s}: FORMAT ERROR {e}")
        for w in warns:
            problems.append(f"{method} / {s}: format warning {w}")
        rr = molecule_rr(sub, truth)
        rr.to_frame().to_parquet(os.path.join(run_dir(method, s), "rr.parquet"))
        # Outside methods: class 2 and 3 molecules whose structure is in an OUTSIDE library are a leak.
        # The harness lists those structures (external_presence.csv); they are left out of the score.
        ext = os.path.join(run_dir(method, s), "external_presence.csv")
        if os.path.exists(ext):
            pres = pd.read_csv(ext)
            if "kind" in pres.columns:  # only files with spectra are a leak (lesson L21)
                pres = pres[pres["kind"] == "spectral"]
            present = set(pres["metric_key"])
            bad = truth[truth["cls"].isin([2, 3]) & truth["metric_key"].isin(present)]["molecule_id"]
            rr = rr.drop(bad, errors="ignore")
            problems.append(f"{method} / {s}: {len(bad)} class 2 or 3 molecules left out (structure in an outside library)")
        sj = os.path.join(load_suite(s)["dir"], "suite.json")   # older suites (draw*, edge_*) have no suite.json
        c3real = json.load(open(sj)).get("class3_real", False) if os.path.exists(sj) else False
        if C.METHODS[method].get("class3_as_class2") and not c3real:
            n3 = int((truth["cls"] == 3).sum())
            problems.append(f"{method} / {s}: its candidate lists were not filtered, so the {n3} class 3 molecules "
                            f"are 'class 2-like' here (no library spectra, truth still in the databases)")
        out[s] = rr
    save_cache()
    return out, problems


def suite_summary(rr, suite):
    b = boards_for(suite)
    priv, pub = board_scores(rr, b["private"]), board_scores(rr, b["public"])
    truth = load_suite(suite)["truth"].set_index("molecule_id")
    cls = rr.groupby(truth.loc[rr.index, "cls"]).mean()
    return {"suite": suite, "molecules": len(rr), "private_mean": priv.mean(), "private_sd": priv.std(ddof=1),
            "private_min": priv.min(), "private_max": priv.max(), "public_mean": pub.mean(),
            "public_sd": pub.std(ddof=1), "class1": cls.get(1, np.nan), "class2": cls.get(2, np.nan),
            "class3": cls.get(3, np.nan)}


def pooled(rrs, suites):
    """Join the base draws into 1 table (molecule ids get the draw name as a prefix)."""
    parts_rr, parts_f = [], []
    for s in suites:
        if s in rrs:
            r = rrs[s].copy()
            f = molecule_features(s).loc[r.index].copy()
            r.index = s + "/" + r.index
            f.index = s + "/" + f.index
            parts_rr.append(r)
            parts_f.append(f)
    if not parts_rr:
        return None, None
    return pd.concat(parts_rr), pd.concat(parts_f)


def compare(rr_new, rr_base, suites):
    res, all_d = [], []
    for s in suites:
        if s not in rr_new or s not in rr_base:
            continue
        b = boards_for(s)
        d = board_scores(rr_new[s], b["private"]) - board_scores(rr_base[s], b["private"])
        dp = board_scores(rr_new[s], b["public"]) - board_scores(rr_base[s], b["public"])
        diff = rr_new[s].reindex(rr_base[s].index).fillna(0) - rr_base[s]
        res.append({"suite": s, "private_gain": d.mean(), "wins": int((d > 0).sum()), "losses": int((d < 0).sum()),
                    "public_gain": dp.mean(), "public_min": dp.min(), "public_max": dp.max(),
                    "molecules_up": int((diff > 0).sum()), "molecules_down": int((diff < 0).sum())})
        if not s.startswith("edge_"):
            all_d.append(d)
    return pd.DataFrame(res), (np.concatenate(all_d) if all_d else np.array([]))


def decide(cmp, board_d, rr_new_p, rr_base_p, feat_p):
    reasons, warns = [], []
    if len(board_d) == 0:
        return False, ["no base draw scored for both methods"], warns, {}
    gain, share = board_d.mean(), (board_d > 0).mean()
    if gain <= 0:
        reasons.append(f"mean private gain {gain:+.4f} is not above 0")
    if share < C.ACCEPT["min_board_win_share"]:
        warns.append(f"wins on only {share:.0%} of private boards (warning below {C.ACCEPT['min_board_win_share']:.0%})")
    diff = rr_new_p.reindex(rr_base_p.index).fillna(0) - rr_base_p
    bt = cluster_bootstrap(diff, feat_p)
    if bt["p_positive"] < C.ACCEPT["min_prob_positive"]:
        reasons.append(f"P(gain > 0) is {bt['p_positive']:.0%} by structure resampling "
                       f"(needs {C.ACCEPT['min_prob_positive']:.0%})")
    for c, v in diff.groupby(feat_p.loc[diff.index, "cls"]).mean().items():
        if v < -C.ACCEPT["max_class_loss"]:
            reasons.append(f"class {c} loses {v:+.4f}")
    for r in cmp[cmp["suite"].str.startswith("edge_")].itertuples():
        if r.private_gain < -C.ACCEPT["max_edge_loss"]:
            reasons.append(f"edge suite {r.suite} loses {r.private_gain:+.4f}")
    st = slice_table(rr_new_p, feat_p, rr_base_p)
    for r in st[~st["small"]].itertuples():
        if r.gain < -C.ACCEPT["warn_slice_loss"]:
            warns.append(f"slice '{r.slice}' ({r.molecules} molecules) loses {r.gain:+.4f}")
    return len(reasons) == 0, reasons, warns, bt


def fmt(df, cols=None):
    df = df if cols is None else df[cols]
    return df.to_markdown(index=False, floatfmt=".4f")


def report(method, base, tier, suites, rr_new, rr_base, leaks, problems):
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    name = f"{method}" + (f"_vs_{base}" if base else "") + f"_{tier}_{stamp}"
    os.makedirs(C.REPORTS, exist_ok=True)
    md = [f"# Validation report: {method}" + (f" against {base}" if base else ""),
          "", f"Tier `{tier}`. Suites: {', '.join(suites)}. Made on {stamp}.", ""]
    md += ["## 1. Leak checks", ""]
    for s, checks in leaks.items():
        bad = [c for c in checks if not c[1]]
        md.append(f"- {s}: {'PASS' if not bad else 'FAIL'} ({len(checks)} checks)"
                  + "".join(f"\n  - FAIL: {c[0]} ({c[2]})" for c in bad))
    if problems:
        md += ["", "## Problems", ""] + [f"- {p}" for p in problems]

    summ = pd.DataFrame([suite_summary(rr_new[s], s) for s in suites if s in rr_new])
    md += ["", f"## 2. Scores of {method}", "",
           "private = 20 simulated private boards (275 molecules); public = 20 boards of 125 molecules.", "",
           fmt(summ)]
    result = {"method": method, "base": base, "tier": tier, "suites": summ.to_dict("records")}

    base_suites = [s for s in suites if not s.startswith("edge_")]
    rr_p, feat_p = pooled(rr_new, base_suites)
    if rr_p is not None:
        mix = {k: mix_score(rr_p, feat_p.reset_index(), w) for k, w in C.CLASS_MIX_ALTERNATIVES.items()}
        md += ["", "## 3. Class-mix test (the true mix of the hidden test is not known)", "",
               fmt(pd.DataFrame([{"class mix": k, "expected score": v} for k, v in mix.items()]))]
        result["class_mix"] = mix
    decision = None
    if base:
        cmp, board_d = compare(rr_new, rr_base, suites)
        rb_p, _ = pooled(rr_base, base_suites)
        st = slice_table(rr_p, feat_p, rb_p) if rr_p is not None and rb_p is not None else None
        md += ["", f"## 4. Slices (base draws pooled, {len(rr_p) if rr_p is not None else 0} molecules)", "",
               fmt(st) if st is not None else "no data"]
        md += ["", f"## 5. Paired test: {method} against {base}", "", fmt(cmp) if len(cmp) else "no data"]
        if len(cmp) and rb_p is not None:
            ok, reasons, warns, bt = decide(cmp, board_d, rr_p, rb_p, feat_p)
            if tier == "sealed":
                # The sealed set is small (400 structures). It can show a reversal, not prove a small gain.
                if bt.get("p_positive", 0) >= 0.80:
                    verdict = "CONFIRMED"
                elif bt.get("gain", 0) >= -0.002:
                    verdict = "NOT CONTRADICTED"
                else:
                    verdict = "CONTRADICTED"
                ok = verdict != "CONTRADICTED"
                reasons = [] if ok else [f"the sealed set shows a loss ({bt.get('gain', 0):+.4f})"]
                warns = warns + [f"sealed verdict: {verdict}"]
            # L32: a test without the class that a change targets gives no verdict on that change
            present = set(int(c) for c in feat_p["cls"].unique())
            missing = [c for c in (1, 2, 3) if c not in present]
            if missing:
                warns = warns + [f"class {', '.join(map(str, missing))} is not in this test; the result says nothing about it"]
            tgt = C.METHODS.get(method, {}).get("target_cls")
            label = "ACCEPT" if ok else "REJECT"
            if tgt in missing:
                ok, label = False, "NO VERDICT"
                reasons = [f"the change targets class {tgt}, and this test has no class {tgt} molecule"] + reasons
            decision = {"accept": ok, "verdict": label, "reasons": reasons, "warnings": warns,
                        "private_gain_mean": float(board_d.mean()), "board_win_share": float((board_d > 0).mean()),
                        "boards": int(len(board_d)), "bootstrap": bt}
            md += ["", "## 6. Decision", "",
                   f"**{label}**. Mean private gain {board_d.mean():+.4f} on "
                   f"{len(board_d)} private boards; wins on {(board_d > 0).mean():.0%} of them.", "",
                   f"Structure resampling ({bt.get('structures', 0)} structures, each 1 unit): gain {bt.get('gain', 0):+.4f}, "
                   f"90% interval [{bt.get('ci90', [0, 0])[0]:+.4f}, {bt.get('ci90', [0, 0])[1]:+.4f}], "
                   f"P(gain > 0) = {bt.get('p_positive', 0):.0%}, noise (1 sd) {bt.get('noise_sd', 0):.4f}. "
                   f"A true gain much smaller than about {2 * bt.get('noise_sd', 0):.4f} cannot be seen.", ""]
            md += [f"- Reason: {r}" for r in reasons] + [f"- Warning: {w}" for w in warns]
            result["compare"] = cmp.to_dict("records")
            result["decision"] = decision
    elif rr_p is not None:
        md += ["", f"## 4. Slices (base draws pooled, {len(rr_p)} molecules)", "", fmt(slice_table(rr_p, feat_p))]
    md += ["", "Rule: see `src/valid/config.py` (ACCEPT) and `guides/07-validation-pipeline.md`."]
    with open(os.path.join(C.REPORTS, name + ".md"), "w") as f:
        f.write("\n".join(md) + "\n")
    with open(os.path.join(C.REPORTS, name + ".json"), "w") as f:
        json.dump(result, f, indent=1, default=float)
    return os.path.join(C.REPORTS, name + ".md"), summ, decision


def log_experiment(method, base, summ, decision, report_path):
    s = summ[~summ["suite"].str.startswith("edge_")]
    row = {"date": dt.date.today().isoformat(), "id": method,
           "change": C.METHODS[method].get("note", method), "expected": "",
           "practice_c1": round(s["class1"].mean(), 4), "practice_c2": round(s["class2"].mean(), 4),
           "practice_c3": round(s["class3"].mean(), 4), "practice_total": round(s["private_mean"].mean(), 4),
           "noise": f"private board sd {s['private_sd'].mean():.4f}", "public_lb": "",
           "decision": ((decision.get("verdict") or "").lower() if decision and decision.get("verdict") == "NO VERDICT"
                        else ("accept" if decision and decision["accept"] else "reject")) + (f" vs {base}" if base else ""),
           "files": os.path.relpath(report_path, C.ROOT)}
    pd.DataFrame([row]).to_csv(C.EXPERIMENTS, mode="a", header=False, index=False)


def export_pack(suites):
    """Write the Kaggle dataset folder for outside runs (never truth.csv, never the molecule-to-structure map).
    Folder: data/work/export/casmi-valid-pack/ (upload it as a PRIVATE Kaggle dataset)."""
    out = os.path.join(C.WORK, "export", "casmi-valid-pack")
    os.makedirs(out, exist_ok=True)
    for s in suites:
        su = load_suite(s)
        d = os.path.join(out, s)
        os.makedirs(d, exist_ok=True)
        # not named test.parquet: the pipeline searches for that name and must find only the harness copy
        su["test"].to_parquet(os.path.join(d, "suite_test.parquet"), index=False)
        np.save(os.path.join(d, "library_exclude_rows.npy"), su["library_exclude"])
    # all held-out structures (dev and sealed) with their InChIKey first blocks, for the outside-library scan
    hold = pd.read_csv(C.HOLD)[["metric_key"]]
    keys = pd.read_parquet(C.KEYS, columns=["normalized_smiles", "metric_key", "inchikey14"])
    k = keys[keys["metric_key"].isin(set(hold["metric_key"]))][["metric_key", "inchikey14"]].drop_duplicates()
    k = pd.concat([k, pd.DataFrame({"metric_key": hold["metric_key"], "inchikey14": hold["metric_key"]})]).drop_duplicates()
    k.to_csv(os.path.join(out, "holdout_inchikey14.csv"), index=False)
    with open(os.path.join(out, "README.txt"), "w") as f:
        f.write("PRIVATE. Practice suites for the validation harness. Derived from competition data: do not share.\n"
                "Each folder: suite_test.parquet (practice spectra), library_exclude_rows.npy (train.parquet rows to remove).\n"
                "holdout_inchikey14.csv: all held-out structures, for the outside-library scan (read-only).\n")
    with open(os.path.join(out, "dataset-metadata.json"), "w") as f:
        json.dump({"title": "casmi-valid-pack", "id": "OWNER/casmi-valid-pack",
                   "licenses": [{"name": "other"}], "isPrivate": True}, f, indent=1)
    log(f"pack written to {out} (suites: {', '.join(suites)})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--method", choices=list(C.METHODS))
    ap.add_argument("--base", choices=list(C.METHODS))
    ap.add_argument("--tier", default="standard", choices=list(C.TIERS))
    ap.add_argument("--rerun", action="store_true", help="run local methods again")
    ap.add_argument("--log", action="store_true", help="add a row to logs/experiments.csv")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--check-file")
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--final", action="store_true", help="phase 5 only: test on the sealed final-exam suites")
    a = ap.parse_args()

    if a.check_file:
        errors, warns, stats = check_kaggle_file(a.check_file)
        save_cache()
        log(json.dumps({"errors": errors, "warnings": warns, "stats": stats}, indent=1))
        sys.exit(1 if errors else 0)
    ensure_built()
    suites = C.TIERS[a.tier]
    if a.export:
        export_pack(C.TIERS["slow"])
    if a.build or a.export or not a.method:
        return
    evaluate(a.method, a.base, a.tier, rerun=a.rerun, do_log=a.log, final=a.final)


def evaluate(method, base=None, tier="full", rerun=False, do_log=False, final=False):
    """Leak checks, scores, paired test and report. Returns a dict (used by valid.loop).
    final=True uses the sealed final-exam suites instead of the tier (phase 5 only)."""
    ensure_built()
    suites = C.TIERS[tier]
    if final:
        suites, tier = C.SEALED_SUITES, "sealed"
        use_log = os.path.join(C.ROOT, "logs", "sealed-usage.csv")
        uses = pd.read_csv(use_log) if os.path.exists(use_log) else pd.DataFrame(columns=["time", "method", "base"])
        if len(uses) >= C.SEALED_MAX_USES:
            log(f"WARNING: the sealed set was opened {len(uses)} times. Each new opening makes it less trustworthy.")
        uses = pd.concat([uses, pd.DataFrame([{"time": dt.datetime.now().isoformat(timespec="minutes"),
                                               "method": method, "base": base}])])
        uses.to_csv(use_log, index=False)
    log(f"leak checks on {len(suites)} suites ...")
    leaks = {s: leak_checks(s) for s in suites}
    failed = [(s, c) for s, cs in leaks.items() for c in cs if not c[1]]
    if failed:
        for s, c in failed:
            log(f"  LEAK FAIL {s}: {c[0]} ({c[2]})")
        sys.exit("stop: a leak check failed, so the scores are not valid")
    log("  all leak checks pass")
    log(f"scoring {method} ...")
    rr_new, problems = score_method(method, suites, rerun)
    rr_base = None
    if base:
        log(f"scoring {base} ...")
        rr_base, p2 = score_method(base, suites, rerun)
        problems += p2
        # both methods must be scored on the same suites and the same molecules
        # (an outside method can miss a suite, or leave out leaked molecules)
        both = set(rr_new) & set(rr_base)
        rr_new = {s: v for s, v in rr_new.items() if s in both}
        rr_base = {s: v for s, v in rr_base.items() if s in both}
        for s in both:
            common = rr_new[s].index.intersection(rr_base[s].index)
            rr_new[s], rr_base[s] = rr_new[s].loc[common], rr_base[s].loc[common]
    path, summ, decision = report(method, base, tier, suites, rr_new, rr_base, leaks, problems)
    for p in problems:
        log(f"  {p}")
    log(summ[["suite", "private_mean", "private_sd", "public_mean", "class1", "class2", "class3"]]
        .to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    if decision:
        log(f"DECISION: {decision.get('verdict', 'ACCEPT' if decision['accept'] else 'REJECT')}  gain {decision['private_gain_mean']:+.4f}"
            f"  wins {decision['board_win_share']:.0%} of {decision['boards']} boards"
            f"  P(gain>0) {decision['bootstrap'].get('p_positive', 0):.0%}")
        for r in decision["reasons"]:
            log(f"  reason: {r}")
        for w in decision["warnings"]:
            log(f"  warning: {w}")
    log(f"report: {os.path.relpath(path, C.ROOT)}")
    if do_log:
        log_experiment(method, base, summ, decision, path)
    return {"report": path, "summary": summ, "decision": decision, "rr": rr_new, "rr_base": rr_base,
            "suites": suites}


if __name__ == "__main__":
    main()
