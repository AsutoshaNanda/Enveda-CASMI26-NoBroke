#!/bin/bash
# Wait for an already-pushed Kaggle notebook version to end its commit run, then submit it (4 Dec 2026).
#
#   nohup caffeinate -i bash src/tools/submit_when_complete.sh itsasup/casmi-q12b-cpu-submit 2 "MESSAGE" > logs/watch-X.log 2>&1 &
#
# It checks every 5 minutes for up to 12 hours. It submits only on COMPLETE; it stops on ERROR or CANCEL.
set -u
REF="$1"
VER="$2"
MSG="$3"
COMP="enveda-CASMI26-molecule-id-mass-spectra"
kg() {   # time limit on every Kaggle call (lesson L43)
  perl -e 'alarm shift @ARGV; exec @ARGV' "${KG_TIMEOUT:-300}" /opt/anaconda3/bin/kaggle "$@" 2>&1 | grep -v outdated
}
cd "$(dirname "$0")/../.." || exit 1
echo "$(date -u +%FT%TZ) start: $REF version $VER"
for i in $(seq 1 144); do
  ST=$(kg kernels status "$REF")
  echo "$(date -u +%FT%TZ) status: $ST"
  if echo "$ST" | grep -q "COMPLETE"; then
    SUB=$(kg competitions submit "$COMP" -k "$REF" -v "$VER" -f submission.csv -m "$MSG")
    echo "$(date -u +%FT%TZ) SUBMIT: $SUB"
    exit 0
  fi
  if echo "$ST" | grep -qE "ERROR|CANCEL"; then
    echo "$(date -u +%FT%TZ) STOP: the commit run ended with $ST (no submission)"; exit 4
  fi
  sleep 300
done
echo "$(date -u +%FT%TZ) STOP: the commit run did not end in 12 h"; exit 5
