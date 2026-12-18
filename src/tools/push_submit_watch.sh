#!/bin/bash
# Push a Kaggle submission notebook when the weekly GPU quota allows it, wait for its commit run, then submit it.
#
#   nohup bash src/tools/push_submit_watch.sh notebooks/casmi-baseline-p512icegl-q12b "MESSAGE" > logs/watch-X.log 2>&1 &
#
# Why (lesson L39): the push of an ACCEPTED submission failed with "Maximum weekly GPU quota of 30.00 hours reached".
# The reset time is not known, so the script tries the push again every PUSH_EVERY seconds (default 1800; a refused push costs nothing).
# It submits only when the commit run is COMPLETE. It stops after 96 hours.
set -u
DIR="$1"
MSG="$2"
COMP="enveda-CASMI26-molecule-id-mass-spectra"
kg() {   # every Kaggle call gets a time limit: a call hung for 8 h after the Mac slept on 3 Dec (lesson L43)
  perl -e 'alarm shift @ARGV; exec @ARGV' "${KG_TIMEOUT:-300}" /opt/anaconda3/bin/kaggle "$@" 2>&1 | grep -v outdated
}
cd "$(dirname "$0")/../.." || exit 1
REF=$(/opt/anaconda3/bin/python -c "import json,sys; print(json.load(open(sys.argv[1]+'/kernel-metadata.json'))['id'])" "$DIR")
echo "$(date -u +%FT%TZ) start: $REF"

VER=""
PUSHED=0
for i in $(seq 1 192); do
  OUT=$(kg kernels push -p "$DIR")
  echo "$(date -u +%FT%TZ) push try $i: $OUT"
  VER=$(echo "$OUT" | sed -n 's/.*[Kk]ernel version \([0-9][0-9]*\) successfully pushed.*/\1/p')
  if echo "$OUT" | grep -q "successfully pushed"; then PUSHED=1; break; fi
  if [ -z "$OUT" ]; then echo "$(date -u +%FT%TZ) push call gave no answer (time limit): try again"; fi
  sleep "${PUSH_EVERY:-1800}"
done
if [ "$PUSHED" != 1 ]; then echo "$(date -u +%FT%TZ) STOP: no push after 96 h"; exit 3; fi
VOPT=(); if [ -n "$VER" ]; then VOPT=(-v "$VER"); fi
echo "$(date -u +%FT%TZ) PUSHED version $VER"

for i in $(seq 1 120); do
  sleep 300
  ST=$(kg kernels status "$REF")
  echo "$(date -u +%FT%TZ) status: $ST"
  if echo "$ST" | grep -q "COMPLETE"; then
    SUB=$(kg competitions submit "$COMP" -k "$REF" ${VOPT[@]+"${VOPT[@]}"} -f submission.csv -m "$MSG")
    echo "$(date -u +%FT%TZ) SUBMIT: $SUB"
    exit 0
  fi
  if echo "$ST" | grep -qE "ERROR|CANCEL"; then
    echo "$(date -u +%FT%TZ) STOP: the commit run ended with $ST (no submission)"; exit 4
  fi
done
echo "$(date -u +%FT%TZ) STOP: the commit run did not end in 10 h"; exit 5
