#!/bin/bash
# Push a Kaggle harness (practice) notebook when the GPU quota allows it, wait for the run, then fetch its result.
#
#   nohup bash src/tools/push_run_watch.sh notebooks/casmi-harness-p520-q12b-clean0 p520_q12b clean0 > logs/watch-X.log 2>&1 &
#
# Why (L39): the weekly GPU quota is used up and its reset time is not known. A refused push costs nothing, so the
# script tries again every 30 minutes (any refusal: quota, or 2 GPU sessions already running). It stops after 96 h.
# It never submits. After the fetch: cd src && python -m valid.run --method NEW --base OLD --tier clean --log
set -u
DIR="$1"; METHOD="$2"; SUITE="$3"
kg() {   # every Kaggle call gets a time limit: a call hung for 8 h after the Mac slept on 3 Dec (lesson L43)
  perl -e 'alarm shift @ARGV; exec @ARGV' "${KG_TIMEOUT:-300}" /opt/anaconda3/bin/kaggle "$@" 2>&1 | grep -v outdated
}
cd "$(dirname "$0")/../.." || exit 1
REF=$(/opt/anaconda3/bin/python -c "import json,sys; print(json.load(open(sys.argv[1]+'/kernel-metadata.json'))['id'])" "$DIR")
echo "$(date -u +%FT%TZ) start: $REF -> data/work/runs/$METHOD/$SUITE"
# Options (4 Dec): SKIP_PUSH=1 when the version is already pushed; PUSH_EVERY=seconds between push tries (default 1800).
PUSHED=0
if [ "${SKIP_PUSH:-0}" = 1 ]; then PUSHED=1; echo "$(date -u +%FT%TZ) push skipped (already pushed)"; fi
for i in $(seq 1 192); do
  [ "$PUSHED" = 1 ] && break
  OUT=$(kg kernels push -p "$DIR")
  echo "$(date -u +%FT%TZ) push try $i: $OUT"
  if echo "$OUT" | grep -q "successfully pushed"; then PUSHED=1; break; fi
  sleep "${PUSH_EVERY:-1800}"
done
if [ "$PUSHED" != 1 ]; then echo "$(date -u +%FT%TZ) STOP: no push after 96 h"; exit 3; fi
T0=$(date +%s)
for i in $(seq 1 156); do
  sleep 300
  ST=$(kg kernels status "$REF")
  echo "$(date -u +%FT%TZ) status: $ST"
  if echo "$ST" | grep -q "COMPLETE"; then
    H=$(( ($(date +%s) - T0) / 360 )); echo "$(date -u +%FT%TZ) run time about $((H / 10)).$((H % 10)) h (wall clock, includes the queue)"
    /opt/anaconda3/envs/casmi/bin/python src/kaggle_harness/fetch.py --method "$METHOD" --suite "$SUITE" --kernel "$REF"
    echo "$(date -u +%FT%TZ) FETCH exit $?"
    exit 0
  fi
  if echo "$ST" | grep -qE "ERROR|CANCEL"; then echo "$(date -u +%FT%TZ) STOP: the run ended with $ST"; exit 4; fi
done
echo "$(date -u +%FT%TZ) STOP: the run did not end in 13 h"; exit 5
