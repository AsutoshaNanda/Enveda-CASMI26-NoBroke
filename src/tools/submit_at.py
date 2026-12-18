"""Submit finished commit runs at a fixed UTC time (9 Dec 2026).

Why: the team shares 5 slots per day. The day resets at 00:00 UTC. The 30-minute
retry watchers lost the 9 Dec slots, so the user said "Submit at 00:01".

What it does:
  1. Waits until --at (UTC). It submits nothing before that time.
  2. For each job not yet in the submission list (exact message match), it submits once per try.
  3. Retries: every 20 s for 15 min, every 5 min until 2 h, every 30 min until 24 h.
  4. Stops when every job is in the list.

Main account only: KAGGLE_API_TOKEN is removed, so ~/.kaggle (itsasup) is used.

  nohup caffeinate -i -s /opt/anaconda3/bin/python -I src/tools/submit_at.py --at 2026-12-10T00:01:00 \
      --job itsasup/casmi-p531-iso05 1 "MSG1" --job itsasup/casmi-p531-iso15 1 "MSG2" > logs/submit-at.log 2>&1 &
  --dry: list check only, no wait, no submit.
"""
import argparse
import datetime as dt
import os
import signal
import sys
import time

os.environ.pop("KAGGLE_API_TOKEN", None)
COMP = "enveda-CASMI26-molecule-id-mass-spectra"


def now():
    return dt.datetime.now(dt.timezone.utc)


def log(msg):
    print(f"{now():%Y-%m-%dT%H:%M:%SZ} {msg}", flush=True)


class Timeout(Exception):
    pass


def _alarm(*_):
    raise Timeout("Kaggle call took more than 120 s")


def call(fn, *a, **k):
    signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(120)
    try:
        return fn(*a, **k)
    finally:
        signal.alarm(0)


def err_text(e):
    r = getattr(e, "response", None)
    body = ""
    if r is not None:
        try:
            body = r.text[:300].replace("\n", " ")
        except Exception:
            body = ""
    return f"{type(e).__name__}: {str(e)[:200]} {body}".strip()


def listed(api):
    subs = call(api.competition_submissions, COMP)
    return {(getattr(s, "description", None) or "") for s in subs}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--at", required=True, help="UTC time, e.g. 2026-12-10T00:01:00")
    ap.add_argument("--job", nargs=3, action="append", metavar=("REF", "VER", "MSG"), required=True)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    at = dt.datetime.strptime(a.at, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=dt.timezone.utc)

    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi()
    api.authenticate()
    log(f"user {api.get_config_value('username')}; target {at:%Y-%m-%dT%H:%M:%SZ}; jobs {[j[0] + ' v' + j[1] for j in a.job]}")

    if a.dry:
        have = listed(api)
        for ref, ver, msg in a.job:
            log(f"DRY {ref} v{ver}: {'in the list' if msg in have else 'NOT in the list (would submit)'}")
        return 0

    while now() < at:  # short sleeps, so a Mac sleep does not shift the time
        time.sleep(min(20.0, max(1.0, (at - now()).total_seconds())))
    log("target time reached")

    sent = set()  # never submit a job twice, even if the list is slow to show it
    t0 = time.time()
    while True:
        try:
            have = listed(api)
        except Exception as e:
            log(f"LIST failed: {err_text(e)}")
            have = None
        if have is not None:
            todo = [j for j in a.job if j[2] not in have]
            if not todo:
                log("DONE: every job is in the submission list")
                return 0
            for ref, ver, msg in todo:
                if ref in sent:
                    log(f"WAIT {ref}: submitted, not yet in the list")
                    continue
                try:
                    r = call(api.competition_submit_code, "submission.csv", msg, COMP,
                             kernel=ref, kernel_version=int(ver), quiet=True)
                    sent.add(ref)
                    log(f"SUBMIT OK {ref} v{ver}: {str(r)[:200]}")
                except Exception as e:
                    log(f"SUBMIT refused {ref} v{ver}: {err_text(e)}")
        el = time.time() - t0
        if el > 24 * 3600:
            log("STOP: not all jobs in the list after 24 h")
            return 6
        time.sleep(20 if el < 900 else 300 if el < 7200 else 1800)


if __name__ == "__main__":
    sys.exit(main())
