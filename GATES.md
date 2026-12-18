# GATES: Enveda CASMI 2026, the phase ledger

Goal (it does not change): win a medal on the private board by 14 Dec, as high as the evidence allows.
Rule against skipped steps: the gates are in phase order. The runner prints the earliest unmet gate as the NEXT STEP. Work on a later phase is allowed only where the plan lets phases overlap, and an earlier unmet gate stays visible at the top.
A box is ticked only by evidence (`logs/gates-evidence.jsonl`). Run: `/opt/anaconda3/envs/casmi/bin/python src/tools/gates.py`.
Lessons change the process (checks, rules, order), never the goal or the requirements.

## P0. Setup

- [x] P0:G1 train.parquet has 2,539,608 rows
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py rows
  EXPECT: ROWS_OK
- [x] P0:G2 RDKit is 2026.03.3, the same release as the official scorer
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py rdkit
  EXPECT: RDKIT_OK
- [x] P0:G3 START-HERE.html links the current guides 04 to 09
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py start_here
  EXPECT: DOCS_OK

## P1. Baseline (you said yes on 28 Nov: submit the 0.509 and 0.505 copies)

- [x] P1:G1 the 2 baseline copies are private and have exactly the code, image, machine and inputs of the originals
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py baseline_copies
  EXPECT: BASELINE_COPIES_OK
- [x] P1:G2 the commit run of the p509 copy is complete on Kaggle
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py commit_complete casmi-baseline-p509
  EXPECT: COMMIT_OK
- [x] P1:G3 the commit run of the p505 copy is complete on Kaggle
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py commit_complete casmi-baseline-p505
  EXPECT: COMMIT_OK
- [x] P1:G4 both copies are submitted to the competition
  CHECK: /opt/anaconda3/bin/python src/tools/gate_checks.py submissions_made
  EXPECT: SUBMITTED_OK
- [x] P1:G5 both baseline submissions have a public score on your account
  CHECK: /opt/anaconda3/bin/python src/tools/gate_checks.py submissions
  EXPECT: SUBMISSIONS_OK

## P2. Validation

- [x] P2:G1 all practice suites pass the leak checks, and a leaky control suite fails them
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py leaks
  EXPECT: LEAKS_OK
  TIMEOUT: 3600
- [x] P2:G2 the accept rule rejects a worse change and accepts a better change
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py rule
  EXPECT: RULE_OK
  TIMEOUT: 3600
- [x] P2:G3 the harness notebooks are private, pinned to the original image and the T4, below 1 MB, and free of old input paths
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py harness
  EXPECT: HARNESS_OK
- [x] P2:G9 the harness test passes on Python 3.13 (the Kaggle Python), with its negative control
  CHECK: /opt/anaconda3/envs/py313/bin/python src/kaggle_harness/test_harness.py
  EXPECT: HARNESS_TEST_OK
- [x] P2:G10 the Colab runner test passes: each method sees exactly its own Kaggle inputs, and a missing input stops the run
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/kaggle_harness/test_colab.py
  EXPECT: COLAB_TEST_OK
- [x] P2:G4 the private practice pack is on Kaggle
  CHECK: /opt/anaconda3/bin/python src/tools/gate_checks.py pack_uploaded
  EXPECT: PACK_OK private
- [x] P2:G5 the p509 slow0 harness run is queued, running or complete
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py run_started casmi-harness-p509-slow0
  EXPECT: RUN_OK
- [x] P2:G6 the p505 slow0 harness run is queued, running or complete
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py run_started casmi-harness-p505-slow0
  EXPECT: RUN_OK
- [x] P2:G7 both slow0 results are fetched and pass the fetch checks
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py fetched
  EXPECT: FETCH_OK
- [x] P2:G11 a slow0 result from Colab used the package versions of the pinned Kaggle image, and its run ended without error
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py colab_env
  EXPECT: COLAB_ENV_OK
- [ ] P2:G8 Gate 2: the practice order of p509 and p505 is the board order, and the level is within 0.02
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py gate2
  EXPECT: GATE2_OK
ABANDON: P2:G8 you agreed on 29 Nov: with public pipelines this gate cannot give a true answer. The board gap 0.509 - 0.505 is about 1 molecule (noise, guide 08), and the public models saw the practice molecules, so the absolute level is too high (guide 07 section 9). Decisions use pairs on the practice boards (lesson L26). P2:G12 keeps the essential part.
- [x] P2:G13 the practice test is fair for the public pipeline: it ranks the 6 p509 layer stages in the board order (Spearman 0.8 or more), lesson L27
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py layer_history
  EXPECT: LAYER_HISTORY_OK
- [x] P2:G12 class 3 is a real test in the harness (queue item Q01b): no class 3 practice structure is in a database candidate file that the pipeline reads (the VT table is the method under test, lesson L30)
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py class3_real
  EXPECT: CLASS3_OK

## P3. Rules check (origin list)

- [x] P3:G1 the origin list covers every input of p509 and p505, with status, licence and training code
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py origin
  EXPECT: ORIGIN_OK

- [x] P3:G2 every risk in the origin list is resolved (status ok or remove) or accepted by you (status ok, with your note)
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py risks_resolved
  EXPECT: RISKS_OK

## P4. Improve

- [x] P4:G1 the champion is a real pipeline, not a test method
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py champion_real
  EXPECT: CHAMPION_OK
- [x] P4:G2 the M0 checkpoint and its training log are copied to this computer
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py m0_ckpt
  EXPECT: M0_CKPT_OK
- [x] P4:G3 M0 raises the mean cosine on held-out timsTOF spectra by 0.02 or more
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py m0_cosine
  EXPECT: M0_COS_OK

## P5. Finish

- [ ] P5:G1 2 final selections (1 without the virtual-structure layer), both full runs under 9 hours, sealed verdict not CONTRADICTED, models and logs copied
  CHECK: /opt/anaconda3/envs/casmi/bin/python src/tools/gate_checks.py final
  EXPECT: FINAL_OK
