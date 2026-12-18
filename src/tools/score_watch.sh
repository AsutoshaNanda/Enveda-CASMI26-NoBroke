#!/bin/bash
# Wait for a competition submission to get its public score (6 Dec 2026).
#
#   nohup caffeinate -i bash src/tools/score_watch.sh 59428409 > logs/watch-score-59428409.log 2>&1 &
#
# It checks every 10 minutes for up to 14 hours. It only reads; it never submits.
set -u
SID="$1"
COMP="enveda-CASMI26-molecule-id-mass-spectra"
kg() {   # time limit on every Kaggle call (lesson L43)
  perl -e 'alarm shift @ARGV; exec @ARGV' "${KG_TIMEOUT:-300}" /opt/anaconda3/bin/kaggle "$@" 2>&1 | grep -v outdated
}
cd "$(dirname "$0")/../.." || exit 1
echo "$(date -u +%FT%TZ) start: submission $SID"
for i in $(seq 1 84); do
  ROW=$(kg competitions submissions "$COMP" | grep "^ *$SID ")
  echo "$(date -u +%FT%TZ) row: $(echo "$ROW" | sed 's/  */ /g' | cut -c1-200)"
  if echo "$ROW" | grep -q "COMPLETE"; then echo "$(date -u +%FT%TZ) DONE"; exit 0; fi
  if echo "$ROW" | grep -q "ERROR"; then echo "$(date -u +%FT%TZ) STOP: the submission failed"; exit 4; fi
  sleep 600
done
echo "$(date -u +%FT%TZ) STOP: no score in 14 h"; exit 5
