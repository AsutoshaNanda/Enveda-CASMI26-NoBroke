"""Gate runner for GATES.md (the unlazy method; its own scripts are not installed on this computer).

A gate is met only if its CHECK exits 0 AND its EXPECT pattern is in the output. A box is ticked only from
evidence of this run; an old tick without evidence counts as unmet. The earliest unmet gate in the file
order is the NEXT STEP: the phases are in order, so a later step never hides an earlier open step.

  python src/tools/gates.py            run all runnable gates, update the boxes, print the next step
  python src/tools/gates.py --status   no run; show the last evidence of each gate
  python src/tools/gates.py --only P2  run only the gates whose id starts with P2
Evidence: logs/gates-evidence.jsonl (time, gate, command, shell, folder, exit code, match, output SHA-256).
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LEDGER = os.path.join(ROOT, "GATES.md")
EVIDENCE = os.path.join(ROOT, "logs", "gates-evidence.jsonl")
SHELL = "/bin/bash"
GATE = re.compile(r"^- \[( |x)\] (\S+:G\d+) (.+)$")


def parse():
    gates, abandons, cur = [], {}, None
    for i, line in enumerate(open(LEDGER).read().split("\n")):
        m = GATE.match(line)
        if m:
            cur = {"line": i, "id": m.group(2), "title": m.group(3), "check": None, "expect": None, "manual": None,
                   "timeout": 1800}
            gates.append(cur)
            continue
        s = line.strip()
        if cur and line.startswith("  ") and s.startswith("CHECK:"):
            cur["check"] = s[6:].strip()
        elif cur and line.startswith("  ") and s.startswith("EXPECT:"):
            cur["expect"] = s[7:].strip()
        elif cur and line.startswith("  ") and s.startswith("MANUAL:"):
            cur["manual"] = s[7:].strip()
        elif cur and line.startswith("  ") and s.startswith("TIMEOUT:"):
            cur["timeout"] = int(s[8:].strip())
        elif s.startswith("ABANDON:"):
            parts = s[8:].strip().split(" ", 1)
            if len(parts) < 2 or not parts[1].strip():
                sys.exit(f"error: blank abandonment reason for {parts[0]}")
            abandons[parts[0]] = parts[1].strip()
    ids = [g["id"] for g in gates]
    if not gates:
        sys.exit("error: the ledger has no gates")
    if len(ids) != len(set(ids)):
        sys.exit("error: duplicate gate ids")
    for g in gates:
        if not g["manual"] and (not g["check"] or not g["expect"]):
            sys.exit(f"error: {g['id']} needs CHECK and EXPECT (or MANUAL)")
    return gates, abandons


def last_evidence():
    ev = {}
    if os.path.exists(EVIDENCE):
        for line in open(EVIDENCE):
            r = json.loads(line)
            ev[r["gate"]] = r
    return ev


def run_gate(g):
    t0 = dt.datetime.now()
    try:
        p = subprocess.run([SHELL, "-c", g["check"]], cwd=ROOT, capture_output=True, text=True, timeout=g["timeout"])
        out, code = p.stdout + p.stderr, p.returncode
    except subprocess.TimeoutExpired:
        out, code = "TIMEOUT", 124
    matched = re.search(g["expect"], out) is not None
    rec = {"time": t0.isoformat(timespec="seconds"), "gate": g["id"], "command": g["check"], "expect": g["expect"],
           "shell": SHELL, "cwd": ROOT, "exit": code, "matched": matched, "met": code == 0 and matched,
           "output_sha256": hashlib.sha256(out.encode()).hexdigest(), "seconds": (dt.datetime.now() - t0).seconds,
           "last_line": out.strip().split("\n")[-1][:200] if out.strip() else ""}
    with open(EVIDENCE, "a") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


def write_boxes(gates, met):
    lines = open(LEDGER).read().split("\n")
    for g in gates:
        lines[g["line"]] = f"- [{'x' if met.get(g['id']) else ' '}] {g['id']} {g['title']}"
    open(LEDGER, "w").write("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    gates, abandons = parse()
    ev = last_evidence()
    met = {}
    for g in gates:
        if g["id"] in abandons:
            print(f"ABANDONED {g['id']}: {abandons[g['id']]}")
            continue
        if g["manual"]:
            met[g["id"]] = False
            print(f"MANUAL    {g['id']} {g['title']}  ({g['manual']})")
            continue
        if not a.status and g["id"].startswith(a.only):
            r = run_gate(g)
        else:
            r = ev.get(g["id"])
            if r and (r["command"] != g["check"] or r["expect"] != g["expect"]):
                r = None  # the gate changed after the evidence: the evidence does not count
        met[g["id"]] = bool(r and r["met"])
        tag = "MET  " if met[g["id"]] else ("UNMET" if r else "NO EVIDENCE")
        print(f"{tag:11} {g['id']} {g['title']}" + (f"  -> {r['last_line']}" if r and not met[g["id"]] else ""))
    write_boxes(gates, met)
    n_met = sum(met.values())
    n_ab = len([g for g in gates if g["id"] in abandons])
    print(f"\nmet {n_met} of {len(gates)}; unmet {len(gates) - n_met - n_ab}; abandoned {n_ab}")
    nxt = next((g for g in gates if g["id"] not in abandons and not met.get(g["id"])), None)
    if nxt:
        print(f"NEXT STEP (earliest unmet gate): {nxt['id']} {nxt['title']}")
    if n_ab:
        print("HANDOFF REQUIRED: abandoned gates need an owner decision")
    sys.exit(0 if n_met == len(gates) else 1)


if __name__ == "__main__":
    main()
