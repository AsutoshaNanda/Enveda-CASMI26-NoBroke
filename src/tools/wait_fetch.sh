#!/bin/bash
# Wait for 1 Kaggle notebook run to end, then download its output files (6 Dec 2026, ICEBERG item C).
#
#   KAGGLE_API_TOKEN=<token file> nohup caffeinate -i bash src/tools/wait_fetch.sh OWNER/NAME OUTDIR > logs/watch-X.log 2>&1 &
#
# It only reads: it never pushes, stops or restarts a run. Status every 3 minutes, at most 14 h.
# Every Kaggle call has a 300 s time limit (lesson L43: calls hung after the Mac slept).
set -u
REF="$1"; OUT="$2"
KG=/opt/anaconda3/bin/kaggle
lim() { perl -e 'alarm shift @ARGV; exec @ARGV' 300 "$@"; }
echo "$(date -u +%FT%TZ) start: wait for $REF -> $OUT"
for i in $(seq 1 280); do
  S=$(lim $KG kernels status "$REF" 2>&1 | grep -v -i outdated | tail -1)
  echo "$(date -u +%FT%TZ) status: $S"
  case "$S" in
    *COMPLETE*|*ERROR*|*CANCEL*)
      mkdir -p "$OUT"
      for t in 1 2 3; do
        if lim $KG kernels output "$REF" -p "$OUT" --force > "$OUT/.fetch.log" 2>&1; then
          echo "$(date -u +%FT%TZ) FETCH exit 0 ($(ls "$OUT" | wc -l | tr -d ' ') items)"; exit 0
        fi
        echo "$(date -u +%FT%TZ) fetch try $t failed: $(tail -2 "$OUT/.fetch.log" | tr '\n' ' ')"; sleep 60
      done
      echo "$(date -u +%FT%TZ) FETCH failed"; exit 1 ;;
  esac
  sleep 180
done
echo "$(date -u +%FT%TZ) STOP: 14 h without an end state"
