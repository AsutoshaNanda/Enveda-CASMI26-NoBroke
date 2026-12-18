"""Wait for a pushed Kaggle commit run, check its log, then submit it once (12 Dec 2026). Main account only.

  nohup caffeinate -i -s python -I src/tools/gate_submit.py --ref itsasup/X --ver 1 --msg "MSG" \
      --need "text 1" --need "text 2" --until 2026-12-12T23:50:00 > logs/watch-X.log 2>&1 &
Stops without a submit when: the run fails, a --need text is not in the run log, or --until (UTC) passes
(so it never takes a slot of the next day).
"""
import argparse, datetime as dt, glob, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from submit_at import COMP, call, err_text, listed, log, now   # also removes KAGGLE_API_TOKEN
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ref', required=True); ap.add_argument('--ver', type=int, required=True); ap.add_argument('--msg', required=True)
    ap.add_argument('--need', action='append', default=[]); ap.add_argument('--until', required=True)
    a = ap.parse_args()
    until = dt.datetime.strptime(a.until, '%Y-%m-%dT%H:%M:%S').replace(tzinfo=dt.timezone.utc)
    from kaggle.api.kaggle_api_extended import KaggleApi
    api = KaggleApi(); api.authenticate()
    log(f"user {api.get_config_value('username')}; {a.ref} v{a.ver}; submit before {a.until}Z")
    last = None
    while True:
        if now() > until:
            log('STOP: time limit, no submit'); return 5
        try:
            s = str(call(api.kernels_status, a.ref).status).upper()
            if s != last:
                log(f'status {s}'); last = s
            if 'COMPLETE' in s: break
            if 'ERROR' in s or 'CANCEL' in s:
                log('STOP: the run failed, no submit'); return 4
        except Exception as e:
            log(f'status call failed: {err_text(e)}')
        time.sleep(120)
    name = a.ref.split('/')[1]; d = os.path.join(ROOT, 'data/work/runs', name, f'commit_v{a.ver}'); os.makedirs(d, exist_ok=True)
    for i in range(5):
        os.system(f"perl -e 'alarm 280; exec @ARGV' /opt/anaconda3/bin/kaggle kernels output {a.ref} -p {d} -o --file-pattern '\\.log$' > /dev/null 2>&1")
        f = glob.glob(os.path.join(d, f'{name}.log'))
        if f: break
        time.sleep(60)
    if not f:
        log('STOP: no run log, no submit'); return 7
    t = open(f[0]).read()
    try: t = ''.join(x.get('data', '') for x in json.loads(t))
    except Exception: pass
    miss = [n for n in a.need if n not in t]
    for l in t.split('\n'):
        if '[n12]' in l or '[neon17_cell39]' in l: log('RUN ' + l[:400])
    if miss:
        log(f'STOP: not in the run log: {miss}; no submit'); return 7
    log('GATE ok')
    while now() < until:
        try:
            if a.msg in listed(api):
                log('DONE: the submission is in the list'); return 0
            r = call(api.competition_submit_code, 'submission.csv', a.msg, COMP, kernel=a.ref, kernel_version=a.ver, quiet=True)
            log(f'SUBMIT OK {str(r)[:200]}'); time.sleep(30)
            log('DONE: in the list' if a.msg in listed(api) else 'SENT: not in the list yet'); return 0
        except Exception as e:
            log(f'SUBMIT refused: {err_text(e)}'); time.sleep(900)
    log('STOP: time limit, no submit'); return 6


if __name__ == '__main__':
    sys.exit(main())
