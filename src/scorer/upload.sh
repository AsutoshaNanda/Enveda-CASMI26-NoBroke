#!/bin/bash
# Upload the scorer inputs to the Modal volume ai4s-data:/enveda-scorer (no token in this file; the CLI profile holds it).
cd "$(dirname "$0")/../.." || exit 1
M=/opt/anaconda3/envs/llms/bin/modal
put() { perl -e 'alarm shift @ARGV; exec @ARGV' 7200 $M volume put --force ai4s-data "$1" "$2" 2>&1 | tail -1; echo "$(date -u +%FT%TZ) put $1 -> $2 rc=$?"; }
for f in groups.npz structs.parquet split.csv eval_peaks.npz leak_check.json fps.npz spectra.npz; do put data/work/scorer/$f /enveda-scorer/data/$f; done
put data/external/scorer_inputs/dreams/dreams_minimal_model.py /enveda-scorer/dreams/dreams_minimal_model.py
put data/external/scorer_inputs/dreams/embedding_model_state_dict.pt /enveda-scorer/dreams/embedding_model_state_dict.pt
for f in __init__.py chem.py fpnet.py spectra.py; do put data/external/scorer_inputs/fpnet_stage/casmi/$f /enveda-scorer/fpnet/casmi/$f; done
put data/external/scorer_inputs/fpnet/fpnet_fold0.pt /enveda-scorer/fpnet/fpnet_fold0.pt
put data/external/scorer_inputs/pool/pool_fp.npy /enveda-scorer/fpnet/pool_fp.npy
echo "$(date -u +%FT%TZ) UPLOAD_DONE"
