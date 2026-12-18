"""Champion-challenger loop: the process that improves the plan round by round.

The champion is the best method that the validation pipeline accepted. A challenger is a new idea.
1 round:  weak points of the champion -> pick the challenger with the best value in the queue
          -> run it in its time box -> full validation against the champion
          -> ACCEPT: it becomes the champion; REJECT: write the lesson, apply the kill rule
          -> new weak-point report -> next round.

Run from src/:
  python -m valid.loop --status                 champion, queue (best value first), last lessons
  python -m valid.loop --init METHOD            set the first champion
  python -m valid.loop --challenge METHOD [--queue-id Q01]
Files: logs/champion.json, logs/challenger-queue.csv, logs/lessons.md
"""
import argparse
import datetime as dt
import json
import os

import pandas as pd

from . import config as C
from .run import evaluate, log, pooled
from .scoring import slice_table
from .weakness import target_list, weakness_report

CHAMPION = os.path.join(C.ROOT, "logs", "champion.json")
QUEUE = os.path.join(C.ROOT, "logs", "challenger-queue.csv")
LESSONS = os.path.join(C.ROOT, "logs", "lessons.md")


def read_champion():
    if not os.path.exists(CHAMPION):
        return None
    with open(CHAMPION) as f:
        return json.load(f)


def write_champion(method, score, report):
    hist = (read_champion() or {}).get("history", [])
    hist.append({"method": method, "since": dt.datetime.now().isoformat(timespec="minutes"),
                 "expected_score": score, "report": report})
    with open(CHAMPION, "w") as f:
        json.dump({"method": method, "expected_score": score, "history": hist}, f, indent=1)


def read_queue():
    q = pd.read_csv(QUEUE)
    q["value"] = q["expected_gain"] * q["p_success"] / q["cost_hours"]
    return q


def add_lesson(text):
    with open(LESSONS, "a") as f:
        f.write("\n" + text.rstrip() + "\n")


def status():
    ch = read_champion()
    log(f"champion: {ch['method']} (expected {ch['expected_score']:.4f})" if ch else "champion: none (use --init)")
    q = read_queue()
    open_q = q[q["status"].isin(["open", "running"])].sort_values("value", ascending=False)
    log("\nqueue (value = expected gain x chance / hours; all numbers are guesses until tested):")
    log(open_q[["id", "idea", "target", "expected_gain", "p_success", "cost_hours", "value", "status"]]
        .to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    if os.path.exists(LESSONS):
        parts = open(LESSONS).read().strip().split("\n\n")
        log("\nlast lessons:\n" + "\n\n".join(parts[-3:]))


def init(method, tier):
    path, t, total = weakness_report(method, tier)
    write_champion(method, total["expected_score"], os.path.relpath(path, C.ROOT))
    log(f"champion set: {method}, expected {total['expected_score']:.4f}")
    for x in target_list(t):
        log(f" - {x}")


def challenge(method, tier, queue_id=None):
    ch = read_champion()
    if ch is None:
        raise SystemExit("no champion: run --init first")
    base = ch["method"]
    res = evaluate(method, base, tier, do_log=True)
    dec = res["decision"]
    suites = [s for s in res["suites"] if not s.startswith("edge_")]
    rr_p, feat_p = pooled(res["rr"], suites)
    rb_p, _ = pooled(res["rr_base"], suites)
    st = slice_table(rr_p, feat_p, rb_p)
    st = st[~st["small"]].sort_values("gain")
    worst = "; ".join(f"{r.slice} {r.gain:+.3f}" for r in st.head(3).itertuples())
    best = "; ".join(f"{r.slice} {r.gain:+.3f}" for r in st.tail(3).iloc[::-1].itertuples())
    edges = pd.DataFrame(json.load(open(res["report"].replace(".md", ".json"))).get("compare", []))
    edge_txt = ""
    if len(edges):
        e = edges[edges["suite"].str.startswith("edge_")]
        edge_txt = "; ".join(f"{r.suite} {r.private_gain:+.4f}" for r in e.itertuples())
    verdict = dec.get("verdict", "ACCEPT" if dec["accept"] else "REJECT")
    today = dt.date.today().isoformat()
    lesson = [f"### {today} {method} against {base}: {verdict}",
              f"- Gain {dec['private_gain_mean']:+.4f} on {dec['boards']} private boards; wins {dec['board_win_share']:.0%}.",
              f"- Best slices: {best}.", f"- Worst slices: {worst}."]
    if edge_txt:
        lesson.append(f"- Edge suites: {edge_txt}.")
    lesson += [f"- Reason: {r}" for r in dec["reasons"]] + [f"- Warning: {w}" for w in dec["warnings"]]
    lesson.append(f"- Report: {os.path.relpath(res['report'], C.ROOT)}")
    lesson.append("- Lesson (fill in by hand): what did we learn, and what do we change in the process?")
    add_lesson("\n".join(lesson))

    if queue_id:
        q = pd.read_csv(QUEUE, dtype={"status": str, "result": str})
        q.loc[q["id"] == queue_id, "status"] = "accepted" if dec["accept"] else "rejected"
        q.loc[q["id"] == queue_id, "result"] = f"{dec['private_gain_mean']:+.4f} ({dec['board_win_share']:.0%} wins)"
        q.to_csv(QUEUE, index=False)
    if dec["accept"]:
        path, t, total = weakness_report(method, tier, rr=res["rr"])
        write_champion(method, total["expected_score"], os.path.relpath(path, C.ROOT))
        log(f"NEW CHAMPION: {method} (expected {total['expected_score']:.4f})")
    else:
        path, t, total = weakness_report(base, tier, rr=res["rr_base"])
        log(f"champion stays: {base}")
    log("next targets:")
    for x in target_list(t):
        log(f" - {x}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--init", choices=list(C.METHODS))
    ap.add_argument("--challenge", choices=list(C.METHODS))
    ap.add_argument("--queue-id")
    ap.add_argument("--tier", default="full", choices=list(C.TIERS))
    a = ap.parse_args()
    if a.init:
        init(a.init, a.tier)
    elif a.challenge:
        challenge(a.challenge, a.tier, a.queue_id)
    else:
        status()


if __name__ == "__main__":
    main()
