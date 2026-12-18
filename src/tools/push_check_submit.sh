#!/bin/bash
# push_submit_watch2.sh with 1 extra gate (8 Dec 2026): after the commit run is COMPLETE, download the fusion audit
# file and submit ONLY if our isomer scorer joined the fusion (n_iso_fused >= 1). Otherwise the submission would
# be the unchanged public notebook, so the slot is kept.
#
#   env -u KAGGLE_API_TOKEN nohup caffeinate -i bash src/tools/push_check_submit.sh notebooks/X "MSG" > logs/watch-X.log 2>&1 &
# SKIP_PUSH=<version> skips the push (the version is already on Kaggle); a queued run is never pushed again.
set -u
DIR="$1"
MSG="$2"
COMP="enveda-CASMI26-molecule-id-mass-spectra"
AUDIT_RE='e160_0524_strat_k1_6p_h1n1_audit\.json'
kg() {   # time limit on every Kaggle call (lesson L43)
  perl -e 'alarm shift @ARGV; exec @ARGV' "${KG_TIMEOUT:-300}" /opt/anaconda3/bin/kaggle "$@" 2>&1 | grep -v outdated
}
cd "$(dirname "$0")/../.." || exit 1
unset KAGGLE_API_TOKEN
REF=$(/opt/anaconda3/bin/python -c "import json,sys; print(json.load(open(sys.argv[1]+'/kernel-metadata.json'))['id'])" "$DIR")
NAME=$(basename "$DIR")
echo "$(date -u +%FT%TZ) start: $REF"
if [ -n "${SKIP_PUSH:-}" ]; then
  VER="$SKIP_PUSH"; echo "$(date -u +%FT%TZ) SKIP_PUSH: version $VER is already on Kaggle"
else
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
fi
for i in $(seq 1 120); do
  sleep 300
  ST=$(kg kernels status "$REF")
  echo "$(date -u +%FT%TZ) status: $ST"
  if echo "$ST" | grep -q "COMPLETE"; then
    OUTD="data/work/runs/$NAME/commit_v$VER"
    mkdir -p "$OUTD"
    kg kernels output "$REF" -p "$OUTD" -o --file-pattern "$AUDIT_RE|\.log$" > /dev/null
    N=$(/opt/anaconda3/bin/python -c "
import json,glob,sys
f=glob.glob(sys.argv[1]+'/**/e160_0524_strat_k1_6p_h1n1_audit.json',recursive=True)
a=json.load(open(f[0])) if f else {}
print(int(a.get('n_iso_fused',0)), a.get('status','no audit file'))" "$OUTD")
    echo "$(date -u +%FT%TZ) GATE: n_iso_fused and fusion status = $N"
    if [ "$(echo "$N" | cut -d' ' -f1)" -lt 1 ]; then
      echo "$(date -u +%FT%TZ) STOP: our scorer did not join the fusion (no submission; slot kept)"; exit 7
    fi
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
