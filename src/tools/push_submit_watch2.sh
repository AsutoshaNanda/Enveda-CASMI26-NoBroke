#!/bin/bash
# push_submit_watch.sh with 1 change (6 Dec 2026): when the submit call fails (for example the daily limit of 5),
# try the submit again every 30 minutes for up to 30 hours. The commit run is never pushed again.
#
#   env -u KAGGLE_API_TOKEN nohup caffeinate -i bash src/tools/push_submit_watch2.sh notebooks/X "MSG" > logs/watch-X.log 2>&1 &
set -u
DIR="$1"
MSG="$2"
COMP="enveda-CASMI26-molecule-id-mass-spectra"
kg() {   # time limit on every Kaggle call (lesson L43)
  perl -e 'alarm shift @ARGV; exec @ARGV' "${KG_TIMEOUT:-300}" /opt/anaconda3/bin/kaggle "$@" 2>&1 | grep -v outdated
}
cd "$(dirname "$0")/../.." || exit 1
unset KAGGLE_API_TOKEN
REF=$(/opt/anaconda3/bin/python -c "import json,sys; print(json.load(open(sys.argv[1]+'/kernel-metadata.json'))['id'])" "$DIR")
echo "$(date -u +%FT%TZ) start: $REF"
VER=""; PUSHED=0
for i in $(seq 1 192); do
  OUT=$(kg kernels push -p "$DIR")
  echo "$(date -u +%FT%TZ) push try $i: $OUT"
  VER=$(echo "$OUT" | sed -n 's/.*[Kk]ernel version \([0-9][0-9]*\) successfully pushed.*/\1/p')
  if echo "$OUT" | grep -q "successfully pushed"; then PUSHED=1; break; fi
  sleep "${PUSH_EVERY:-900}"
done
[ "$PUSHED" = 1 ] || { echo "$(date -u +%FT%TZ) STOP: no push after 48 h"; exit 3; }
echo "$(date -u +%FT%TZ) PUSHED version $VER"
for i in $(seq 1 120); do
  sleep 300
  ST=$(kg kernels status "$REF")
  echo "$(date -u +%FT%TZ) status: $ST"
  if echo "$ST" | grep -q "COMPLETE"; then
    # Success test = the message appears in our submission list (the submit call can print nothing on success).
    KEY="${MSG:0:60}"
    for j in $(seq 1 60); do
      if kg competitions submissions "$COMP" | grep -qF "$KEY"; then echo "$(date -u +%FT%TZ) DONE: the submission is in the list"; exit 0; fi
      SUB=$(kg competitions submit "$COMP" -k "$REF" -v "$VER" -f submission.csv -m "$MSG")
      echo "$(date -u +%FT%TZ) SUBMIT try $j: $SUB"
      sleep 60
      if kg competitions submissions "$COMP" | grep -qF "$KEY"; then echo "$(date -u +%FT%TZ) DONE: the submission is in the list"; exit 0; fi
      sleep 1740
    done
    echo "$(date -u +%FT%TZ) STOP: no successful submit in 30 h"; exit 6
  fi
  if echo "$ST" | grep -qE "ERROR|CANCEL"; then echo "$(date -u +%FT%TZ) STOP: the commit run ended with $ST (no submission)"; exit 4; fi
done
echo "$(date -u +%FT%TZ) STOP: the commit run did not end in 10 h"; exit 5
