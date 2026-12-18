"""Record the status, score and elapsed time of every competition submission (6 Dec 2026, user item E).

Kaggle reports no run time for a submission. This watcher reads our submission list every 10 minutes and writes
logs/submission-times.csv: the time each submission was first seen COMPLETE (or ERROR), and the elapsed hours from the
submit time. The elapsed time includes the queue, so it is an UPPER limit of the scoring run time (rule: finals < 8 h).
It only reads. It stops after 9 days (after the final deadline).

  nohup caffeinate -i /opt/anaconda3/bin/python -I src/tools/subs_watch.py > logs/watch-subs.log 2>&1 &
"""
import csv
import datetime as dt
import os
import re
import subprocess
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "logs", "submission-times.csv")
COMP = "enveda-CASMI26-molecule-id-mass-spectra"
COLS = ["ref", "submitted_utc", "status", "public_score", "done_seen_utc", "elapsed_h_max", "description"]


def now():
    return dt.datetime.now(dt.timezone.utc)


def read_list():
    r = subprocess.run(["/opt/anaconda3/bin/kaggle", "competitions", "submissions", COMP, "-v"],
                       capture_output=True, text=True, timeout=300)
    rows = list(csv.DictReader(l for l in r.stdout.splitlines() if not l.startswith("Warning")))
    return rows


def main():
    seen = {}
    if os.path.exists(OUT):
        seen = {r["ref"]: r for r in csv.DictReader(open(OUT))}
    t_end = time.time() + 9 * 24 * 3600
    while time.time() < t_end:
        try:
            for r in read_list():
                ref = str(r.get("ref", "")).strip()
                if not ref:
                    continue
                st = re.sub(r".*\.", "", str(r.get("status", "")))
                sub_t = dt.datetime.fromisoformat(str(r["date"]).replace(" ", "T")[:19]).replace(tzinfo=dt.timezone.utc)
                old = seen.get(ref, {})
                row = dict(ref=ref, submitted_utc=sub_t.strftime("%Y-%m-%dT%H:%M"), status=st,
                           public_score=r.get("publicScore", ""), description=str(r.get("description", ""))[:120],
                           done_seen_utc=old.get("done_seen_utc", ""), elapsed_h_max=old.get("elapsed_h_max", ""))
                if st in ("COMPLETE", "ERROR") and not row["done_seen_utc"]:
                    row["done_seen_utc"] = now().strftime("%Y-%m-%dT%H:%M")
                    row["elapsed_h_max"] = f"{(now() - sub_t).total_seconds() / 3600:.1f}" if old else "before watch"
                    print(f"{now():%FT%TZ} {ref} {st} score {row['public_score']} elapsed<= {row['elapsed_h_max']} h", flush=True)
                seen[ref] = row
            with open(OUT + ".tmp", "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=COLS)
                w.writeheader()
                for ref in sorted(seen, reverse=True):
                    w.writerow(seen[ref])
            os.replace(OUT + ".tmp", OUT)
        except Exception as e:
            print(f"{now():%FT%TZ} read failed: {e!r}", flush=True)
        time.sleep(600)
    print(f"{now():%FT%TZ} STOP: 9 days", flush=True)


if __name__ == "__main__":
    main()
