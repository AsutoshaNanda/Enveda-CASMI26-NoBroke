# Lessons (what went wrong, what we changed)

These are the working notes of the project, in time order. Some file names in them are not in this public repo. A few private notes are left out.

Each round of the champion-challenger loop adds 1 entry. Read the last entries before each new round.
Rule: each lesson must change something: a setting, a check, a rule, or the queue.

### 2026-11-27 L1: the leak check found a real fault
- What: some class 1 queries came from 2 machines. The library kept spectra from the second machine. Class 1 was too easy.
- Change: the builder now keeps only machines that no query spectrum uses. A leak check now stops each run if this happens again.

### 2026-11-27 L2: the public board shows false gains
- What: the 3 ppm search is truly worse (-0.005, wins 14% of 100 boards). On a public-size board of draw0 it still showed up to +0.007.
- Change: never accept a change from the public score. The rule needs 75% wins on 100 private boards.

### 2026-11-27 L3: the class mix changes the level a lot
- What: the expected score of the same method goes from 0.12 to 0.37 with the class mix.
- Change: compare methods only in pairs. Fix the mix in Gate 2 with 2 real board scores.

### 2026-11-27 L4: a narrow mass window loses answers
- What: 3 ppm lost 0.005 and lost on the shift suite (-0.006). timsTOF has a drift of about -1.5 ppm.
- Change: keep the precursor window at 10 ppm or more in our layers. Test each window on edge_shift.

### 2026-11-27 L5 (from the discussions): tests built from other machines disagree with the board
- What: a team's MassBank and GNPS test said the neural layers hurt. The board said they help (thread 761171).
- Change: group A (timsTOF natural products) has the largest weight on our boards (60%). Group C is only a second view.

### 2026-11-27 L6 (from the public notebooks): re-ranking cannot help the weak group
- What: in the weak group the answer is at rank 1 or missing. All re-ranking probes gave 0.000.
- Change: the weak-point report splits lost points into "order" and "recall". Ideas for recall points get their own queue items (Q06, Q10).

### 2026-11-27 L7 (code): pandas 3 changed groupby-apply
- What: `groupby().apply()` dropped the group column and broke a script.
- Change: do not use groupby-apply to pick rows. Use `sample` with `drop_duplicates`.

### 2026-11-27 libsearch3 against libsearch10: REJECT
- Gain -0.0047 on 100 private boards; wins 14%.
- Best slices: mass below 250 Da +0.002; class 2 (database only) +0.000; class 3 (no database) +0.000.
- Worst slices: class 1 (library match possible) -0.022; mass above 800 Da -0.013; 10 peaks or fewer (median) -0.007.
- Edge suites: edge_noise -0.0023; edge_dropout -0.0029; edge_shift -0.0062; edge_single -0.0021; edge_neg -0.0036; edge_absent2 +0.0000; edge_absent3 +0.0000.
- Reason: mean private gain -0.0047 is not above 0
- Reason: wins on 14% of private boards (needs 75%)
- Reason: class 1 loses -0.0220
- Warning: slice 'class 1 (library match possible)' (627 molecules) loses -0.0220
- Report: logs/validation/libsearch3_vs_libsearch10_full_20261127-224112.md
- Lesson: the loop rejects a worse change on all 3 levels (boards, class 1, edge_shift). The loop works.
- Change: none to the method. The process change is L8.

### 2026-11-27 L8 (process): a filter on the test output hid an error
- What: I filtered the output of a test run with grep. The queue update failed (pandas 3 does not put text in a number column), and I did not see it.
- Change: test runs show the full output, or at least the last 20 lines. The loop reads text columns as text.

### 2026-11-27 L9: a final exam on the same structures protects nothing
- What: my first idea was new spectrum draws of the same 1,250 structures. Ideas tuned on these structures would also pass that exam.
- Change: a sealed set of NEW structures: 80 of the 250 group A structures, plus 160 new B and 160 new C. Open it only with `--final` in phase 5. Each opening is logged in `logs/sealed-usage.csv`. A leak check keeps dev and sealed apart.

### 2026-11-27 L10: boards without repeats had the wrong class mix
- What: class 1 has only about 100 molecules in each draw. Boards of 275 molecules without repeats got about 21% class 1, not 28%. Boards said +0.005, the resampling test said +0.020.
- Change: boards draw with repeats.

### 2026-11-27 L11: product weights gave 1 molecule 7% of a board
- What: weight = group weight × class weight ÷ cell size. Group B has only 2 class 1 molecules, so each got about 7%. 1 changed answer moved a board by 0.03.
- Change: raking weights (they match the group mix and the class mix separately), with a limit of 1% for each molecule. The largest weight is now 0.55%.

### 2026-11-27 L12: the board win share mostly shows board noise
- What: a true +0.006 gain won on only 68% of 100 boards, but structure resampling gave P(gain > 0) = 100%. The boards reuse the same structures.
- Change: the main rule is now structure resampling: P(gain > 0) of 90% or more. A win share below 60% gives only a warning.
- Fact: for a change like this one, the noise is 0.0035 (1 sd), so a true gain below about 0.007 is hard to see on the dev draws. The sealed set (400 structures) can confirm only gains above about 0.016. It works as a "no reversal" check.

### 2026-11-27 L13 (process): zsh does not split a variable into words
- What: a loop over "$args" gave wrong arguments to 3 runs. I first thought that the code had failed.
- Change: run test commands one by one, or use a shell function with "$@". Always show the last lines of the output (L8).

### 2026-11-28 L14: a link let the practice pack show in the redirect folder
- What: the harness compared resolved link targets only. The pack was a link to another place, so its parent folder was linked whole, and the pack was visible.
- Change: the harness compares paths as written and resolved targets. A guard now stops the run if any competition or pack file can be reached through the redirect folder. Tested with real folders and with linked folders.

### 2026-11-28 L15: a missing suite broke the paired test
- What: an outside method had a result for slow0 only. The pairs then mixed suites, and the run crashed.
- Change: a paired test now uses only the suites that both methods have. The report lists the missing suites.

### 2026-11-28 L16: leaving out class 3 left only 144 of 400 molecules
- What: the public pipelines cannot hide a structure from their fixed candidate files. My first fix left class 3 out, so only 144 molecules stayed, about the size of the public board.
- Change: in these suites a class 3 molecule already has no library spectra, as in class 2. So it counts as "class 2-like", and all 400 molecules stay. Real class 3 (truth also absent from the candidates) is not measured for the public pipelines. This is queue item Q01b.

### 2026-11-28 L17 (process, from your feedback): I skipped steps of the agreed order
- What: I moved to later phases while earlier gates stayed open. Phase 1 (the 2 baseline submissions) was never done, so Gate 2 could not run. Phase 3 (the rules check of the inputs) was not started. START-HERE.html still showed the plan of 22 Nov.
- Change: `GATES.md` is now the step list for the whole project, in phase order. Each gate has a check that can fail. `src/tools/gates.py` ticks a box only with evidence, and it prints the earliest unmet gate as the NEXT STEP. A later step never hides an earlier open step. A phase counts as done only when all its gates are met.

### 2026-11-28 L18: the harness builder dropped the pinned software image and the T4 machine
- What: the original notebook pins its Docker image and the NvidiaTeslaT4 machine. My builder did not copy them. The run could have used a newer image and failed after hours.
- Change: the builder copies `docker_image`, `machine_shape` and `keywords`. Gate P2:G3 checks them before each push.

### 2026-11-28 L19: the unlazy skill has no scripts on this computer
- What: the skill asks for its checker (`gate-check.mjs`), but only its SKILL.md file is installed.
- Change: I follow its method with `src/tools/gates.py` (same rules: exit 0 plus the expected token, evidence with output SHA-256, earliest unmet gate first). The gate commands are mine, and you can read them in `GATES.md` and `src/tools/gate_checks.py`.

### 2026-11-28 L20: the Kaggle Python (3.13) does not search inside linked folders
- What: both harness runs failed after 4 minutes: "public model bundle not found". The redirect folder linked each dataset as a whole folder, and `Path.rglob` in Python 3.13 does not go into a linked folder. My local test used Python 3.12, and it did not run the pipeline's own file search.
- Change: the redirect folder now has real folders and links only the files. A test on Python 3.13 (`src/kaggle_harness/test_harness.py`, gate P2:G9) reproduces the fault first (negative control) and then checks the fix. Every push needs this gate.

### 2026-11-28 L21: the leak scan counted structure lists as spectral libraries
- What: the scan marked all 1,570 held-out structures as "in an outside library", because pools and fold lists also have an InChIKey column. The scorer would have dropped every class 2 and 3 molecule.
- Change: only files with spectra or spectrum embeddings count as a leak (kind "spectral"). The manifest lists every scanned file with its kind, columns and count, so you can audit it. A DreaMS index of the enveda-180 training spectra counts as spectral: it is a real leak for group B.

### 2026-11-28 L22: "running" is not a result
- What: gates P2:G5 and P2:G6 were met ("running"), and 4 minutes later both runs had failed. The 15-minute watch found it.
- Change: after each push, watch the run for 15 minutes, and read the log at once on an error. Only gate P2:G7 (results fetched and checked) shows success.


### 2026-11-28 L23: the Kaggle T4 queue held both GPU slots for hours
- What: from about 16:50, the harness p509 run and the baseline p509 copy waited in the Kaggle queue for more than 2.5 hours. A waiting run uses 1 of the 2 Kaggle GPU slots, so the p505 harness run could not even join the queue. You said to run the harness on Google Colab (H100 or A100).
- Change: `notebooks/colab-harness/colab_harness.ipynb` (built by `src/kaggle_harness/build_colab.py`) runs the same harness notebooks on Colab. It gives each method exactly its Kaggle inputs, and it installs the package versions of the pinned Kaggle image (read by the CPU probes in `notebooks/env-probe/`). Torch stays the Colab version, because an H100 needs a recent CUDA build. Gate P2:G10 tests the runner on this computer. Gate P2:G11 accepts a Colab result only with the Kaggle pins and exit 0. `fetch.py --zip` reads the Colab result.
- Limit: the baseline commit runs and the submissions (Phase 1) must stay on Kaggle. Colab cannot make a competition submission.
- Cross-check: the Kaggle harness p509 run stays in the queue. When it ends, compare its practice score with the Colab p509 score. A difference above 0.005 means that the Colab environment changes the result, and later Colab results then need a check.
- Correction (same day): the inputs are about 90 GB unzipped, not 60 GB. The 60 GB was the compressed size. The popularity prior alone is 80 GB in 129 files. A free Colab T4 (about 78 GB free disk, about 12 GB memory, estimates) cannot hold them. The runner now needs 140 GB free disk. Check: use the unzipped file sizes (`kaggle datasets files`), not the dataset size, for every disk estimate.

### 2026-11-28 L24: a queued Kaggle run can be stuck, not only late
- What: the harness p509 and the baseline p509 runs waited about 5 hours with the status "queued". You stopped them on Kaggle. Both new pushes got a T4 within 60 seconds. So the old runs were stuck, and the queue was not full.
- Change: if a GPU run is still "queued" after 30 minutes, stop it on Kaggle and push it again. The watchers report the time in the queue.

### 2026-11-29 L25: the public pipeline needs timsTOF-like input
- What: the harness p509 run failed after 3.3 hours: "Engine 2 did not cover all active molecules". 2 of the 400 slow0 molecules had only QqQ spectra, and Engine 2 gave them no list. The hidden test is timsTOF only, so the pipeline never meets this case on Kaggle. Our suites have group C (not timsTOF) on purpose.
- Change: the harness gives the pipeline only timsTOF spectra (slow0: 307 of 400 molecules, slow1: 312). It lists the other molecules in `harness_dropped.csv`, and the scorer leaves them out (never as 0). `fetch.py` checks the count. The harness test (gate P2:G9) checks the filter and the 2 failed molecules.
- Limit: harness results now say nothing about group C. Group C is not in the hidden test, so Gate 2 is not weaker.
- Check: before a 3-hour run, compare the practice input with the hidden test facts (instrument, mass range, adducts).

### 2026-11-29 L26: a fold list was counted as a spectral library, and Gate 2 fails for a real reason
- What: the leak scan took `spectra_folds.parquet` (fold columns only, no peaks) as spectra, because of its name. It left out all 261 class 2 and 3 molecules. After the fix, 62 molecules get a score (46 class 1, 16 class 2 or 3).
- Change: `src/kaggle_harness/leak_rule.py` is the 1 rule: peaks or embeddings, or an index of them (DreaMS, GNPS metadata). A name or a precursor m/z column alone does not count. `fetch.py` applies the rule to old results. The harness test checks a fold list and a DreaMS index.
- Gate 2 result: practice p509 0.895 and p505 0.916 on the same 62 molecules; board p509 0.509 and p505 0.505. The order is opposite, and the level gap is 0.41. The board (about 125 hidden molecules, no leak) is the bigger and cleaner test, so trust the board.
- Why: the public pipelines saw our practice molecules (models trained on all training structures, a DreaMS index of all training spectra). So the practice set is too easy for them, and the gain of the VT layer cannot show.
- Open: `training_observed_losses.parquet` holds all 1,570 held-out structures, and it may come from training spectra. Its columns were cut at 40 in the old manifest.
- Class-mix step (29 Nov): the agreed Gate 2 step is to change the class weights until the gate passes. A search of all class weights (step 0.01) gives a closest gap of 0.30, and p505 stays above p509 in every class. So no class mix can pass. The next agreed step is Fix 2 of plan section 2: list which input saw which practice structure, use fold-safe models, and retrain the small models without the practice structures.
- Correction (29 Nov, after a read of guides 07 and 08): "trust the board" was wrong here. The board gap 0.509 - 0.505 is about 1 molecule (guide 08: 1 molecule is about 0.004), so the board order is noise. Guide 07 section 9 already says: do not trust the absolute practice level of public pipelines; compare pairs. So Gate 2 cannot give a true answer with these 2 submissions. Check: before a recommendation, read the agreed guides for the same case.

### 2026-11-29 L27: the practice test points the wrong way for the public pipeline
- What: the p509 run saved its answer list before each layer (`submission_pre_*.csv`). On the same 62 practice molecules, the base pipeline (0.465 on the board) scores 0.910, and the full p509 pipeline (0.509 on the board) scores 0.878. So the layers that won +0.044 on the board look like a loss in practice. The base is near the top of the scale, because its models saw the practice molecules. At the top, new candidates can only push the true answer down.
- Change: do not use the practice boards to judge any change to the public pipeline until the practice test agrees with the layer history of the board (6 points: 0.465, 0.466, 0.500, 0.501, 0.505, 0.509). This replaces the 2-point Gate 2. Our own models (trained without the practice molecules) can use the practice boards now.
- Tool: kaggle 2.1.2 reads only the first page of run outputs. `src/kaggle_harness/kout.py` reads all pages.

### 2026-11-29 L28: the public Enveda-180 release holds a few test spectra
- What: 528 Enveda-180 structures (1,765 timsTOF spectra) are not in train.parquet. A spectrum check against the visible test found 2 test molecules with a near-identical spectrum (cosine 0.91 to 1.00; list in data/work/e180_test_overlap.csv). So the release may hold the answers of 1 or 2 test molecules.
- Change: we do not use the Enveda-180 release as a library or a candidate source in any submission. The 8 structures that match test spectra stay out of every practice suite. If you want, ask the organizers before any use.
- Use: the other 520 clean structures become a fair practice suite (the public models never trained on them).

### 2026-11-29 L29: the clean suite passes the fairness check
- What: on clean0 (233 Enveda-180 molecules that are not in train), the 6 p509 stages score 0.362, 0.365, 0.385, 0.368, 0.385, 0.460. Spearman with the board order is 0.943, and the level (0.36 to 0.46) is near the board (0.465 to 0.509). Gate P2:G13 is met.
- Change: judge changes to the public pipeline on clean suites (tier "clean"), not on slow0/slow1. The full p509 pipeline gains +0.098 over the base here; the VT step alone gains +0.074.

### 2026-11-30 L30: the class 3 test blocks rows by a row copy, not by a 99,999 Da mass
- What: the Q01b design set the mass of each answer row to 99,999 Da. p509 asserts that the pool and the PubChem supplements are sorted by mass, and it checks some dataset files against MANIFEST.json. So that block stops the run.
- Change: the class 3 block keeps every row, every row count and the sort order (`src/kaggle_harness/c3_block.py`). In the PubChem byte buffers, the answer text becomes `CCC...C` of the same length. In the other stores, the answer row becomes a copy of its nearest non-answer row in mass order, with all its aligned arrays. A MANIFEST.json that names a changed file gets the new checksum.
- Change: a CPU probe (`src/kaggle_harness/c3_probe.py`) finds the answer rows first. The harness runs the same probe again after the block, and it stops the run if any answer stays in a database store (`class3_candidates_left`).
- Change: the virtual-structure table (casmi26-vt0) keeps its answers. It is the method under test, so gate P2:G12 counts only database stores.
- Change: the gate check reads the p509 clean0c3 run (the clean0 data with the block), because L29 made clean0 the fair suite. p505 reads other files, so a p505 class 3 run needs its own probe first.
- Tests: `src/kaggle_harness/test_c3.py` (casmi environment, with a negative control) and the 3.13 harness test both pass.

### 2026-11-30 L31: the clean tier stopped at leak check 1, so clean results bypassed the accept rule
- What: leak check 1 asks that each answer is on the held-out list of training structures. The clean0 answers come from outside train.parquet, so the official run stopped. The layer-history check and the VT replay were scored outside `valid.run`.
- Change: for a clean suite, check 1 is "no answer is a training structure" (`src/valid/scoring.py`). Every change to the public pipeline on clean suites now goes through `valid.run --tier clean --base ...` with the 20 boards and the accept rule.
- First use: VT `kmax` 1 (the public 0.511 and 0.512 setting) and `kmax` 0 against p509: both REJECT (+0.0007 and +0.0012, P(gain > 0) 87%).

### 2026-12-01 L32: the VT tweak was judged on a test without the class that VT is for
- What: Q04 expected +0.003 for class 3 (VT adds 1-step derivatives for answers that are in no database). The clean0 test has only class 2 molecules. In the clean0 run, VT moved the answer up for 0 molecules and down for 4 (-0.0034), and only 1 of 233 answers is in the VT list alone. So the test could show only the cost of VT, never its gain. I wrote "+0.0007, REJECT" against "+0.003 expected". That compared 2 different classes.
- Change: a method can name its `target_cls` in `src/valid/config.py`. If the test has no molecule of that class, `valid.run` gives NO VERDICT. Every report now warns about each class that is not in the test.
- Change: an expected gain in the tracker names its class. Q04 waits for the clean0c3 run (all answers blocked in the databases).

### 2026-12-01 L33: the class 3 run checks the probed rows, not a second full scan
- What: the harness built with the full probe (233 answer SMILES inside) was 1,123,850 bytes, above the 1 MB limit. The scan after the block also needs about 4.7 h of CPU time, so the run would take about 7.5 h of GPU quota.
- Change: the probe already found every answer row. The harness now proves that its inputs are the probed ones (the row count of all 47 stores, and a sha256 of the text of each store's hit rows), then blocks, then checks each hit row again (`c3_block.run`). A changed input stops the run before the block. The block data is compressed (`c3_payload.py`, about 7 KB) and holds no answer SMILES; the harness deletes it after use.
- Change: the block now handles CSV tables (`block_csv`), because 1 answer row is in `pubchem_tier_sample.csv`.
- Tests: `test_c3.py` has 3 controls (no block, a changed row count, changed hit rows) and a CSV table with an InChIKey-only answer: C3_TEST_OK. HARNESS_TEST_OK and HARNESS_OK. Notebook: 997,581 bytes.

### 2026-12-01 L34: the class 3 test shows where class 3 answers come from
- What: in the clean0c3 run (every answer blocked in the databases), p509 finds 8 of 233 answers (class 3 MRR 0.021). All 8 are already in the list before the VT merge: 3 in the first pipeline list, 5 added by the Engine 1 tail generator (P5 cell). The VT merge step, at every setting (kmax 0 to 25, c, c1, fill), gives the same class 3 score. So the Q04 guess (+0.003 on class 3 from the VT merge) was wrong.
- Change: `clean23` tier (clean0 + clean0c3, the same 233 molecules, boards paired). The board weights give class 3 about 72% and class 2 about 28%. A change for class 3 is judged there, not on clean0 alone.
- Change: `src/valid/clean_c3_suite.py` builds clean0c3 only from a run with class3_candidates_left = 0. `src/valid/vt_variants.py` saves the VT variant writer (before, it ran only in a chat cell).
- Next: class 3 is the largest weak part (about 52% of the hidden test, guess). Gains must come from structure generators (Engine 1, VT tables, Q06, Q10), measured on clean0c3.

### 2026-12-01 p512icegl against libsearch10: ACCEPT
- Gain +0.4753 on 20 private boards; wins 100%.
- Best slices: positive mode only +0.500; class 2 (database only) +0.472; 4 or more spectra +0.426.
- Worst slices: rare adduct present +0.000; 1 spectrum only +0.365; 4 or more spectra +0.426.
- Warning: class 1, 3 is not in this test; the result says nothing about it
- Report: logs/validation/p512icegl_vs_libsearch10_clean_20261201-142059.md
- Lesson (fill in by hand): what did we learn, and what do we change in the process?

### 2026-12-01 L35: the clean suite has 12 times too many rare-adduct-only molecules, and the pipeline scores 0 on them
- What: 59 of 233 clean0 molecules (25%) have only [M+Na]+, formate or [M+NH4]+ spectra. In the visible test only 2% of molecules have no [M+H]+ or [M-H]- spectrum. p509, p512 and p512icegl rank the answer in the top 25 for 0 of the 59, at every stage (other molecules: 84%). The answers are in the databases, the precursor masses are right (within 5 ppm), and the candidates have the right mass. On slow0 the same molecules score well, but the public models trained on those structures (L26), so slow0 cannot show the real skill.
- Effect on past decisions: none. All 59 score 0 for every method, so the ICE/GL and VT comparisons come from the other molecules. The practice level is too low: about 0.63 on the other molecules, against 0.47 in total.
- Change (DONE 1 Dec): the clean board weights give rare-adduct-only molecules the test share 2.25% (config RARE_ONLY_W; boards rebuilt, old boards in boards_v1_preL35.json). The 3 past decisions keep their verdicts. The practice level of p512icegl is now 0.604 (private boards).
- Open: is it a real pipeline weakness (then about 8 hidden molecules score 0, guess) or a property of the release spectra? Challenger Q12.

### 2026-12-01 L36: the clean suite is Enveda-180 only, so it disagrees with the public board on natural-product layers
- What: the layer test (src/valid/layer_effects.py, p512icegl run, clean0) gives NPX -0.021, VT -0.003 and E180X +0.131. On the public board, NPX and VT gained (0.501 to 0.505 and 0.509), and E180X gained only +0.001. All clean0 answers come from the Enveda-180 release (group B, about 25% of the test). Layers that use natural-product likeness or the Enveda-180 library act differently on them.
- Rule: do not judge a natural-product or library-source layer on clean0 alone. FR 3-25 (+0.012) and ICE/GL (+0.006) do not use the source, so their clean0 gains are fair.
- Risk inputs (your rule of 1 Dec: keep only if a test shows a gain): FR 3-25 and ICE/GL pass. VT loses on practice and gains on the public board: keep 1 final selection without VT (Q14). scorer-v2 and the v4g bundle are the base pipeline (no test alone). extlib-gnps acts on class 1 only. catalogue-saner: not known if the pipeline loads it.


### 2026-12-02 L37: the 38% "not in the top 25" is 2 problems; only 1 is a candidate problem we can fix
- What: on clean0, p512icegl misses the answer in the top 25 for 88 of 233 molecules (37.8%). 59 are rare-adduct-only, 29 have [M+H]+.
- Rare-adduct-only (59): the answers ARE in the PubChem store and inside the 10 ppm window (within 3 ppm), but the PubChem channel ranks 0 of 59 in its top 25 (4 in its top 100). A CPU test (itsasup/casmi-q12-pcdiag) showed each rare spectrum to the channel as its [M+H]+ / [M-H]- twin (3 variants): still 0 of 59 in the top 25. Training data (Enveda-180, molecules with both adducts): formate vs own [M-H]- median cosine 0.64, but [M+NH4]+ vs own [M+H]+ 0.07 and [M+Na]+ 0.02. Example c_00078: the answer has no basic nitrogen, but the main peaks (162.09, 136.11, 94.07) look like an amine. Verdict: most rare-adduct-only practice spectra probably do not belong to the labelled structure (release label noise), or their fragments carry no usable signal. This is not a candidate problem we can fix. Lever A CLOSED (kill rule: no gain).
- [M+H]+ molecules: 16 answers were at PubChem rank 1-5 but missed the final list; 13 of them are molecules with a close library match (lib_max >= 0.9), where the gated merge adds NO PubChem proposal. Lever B (gentle PubChem slots for those molecules) is under test (itsasup/casmi-harness-p512icegl-q12b-clean0). Rough offline effect: clean0 +0.0097, slow0 -0.0003.
- Change: before a recall idea, measure WHERE the answer is lost (store, window, channel list, merge slots, later stages) with the run files (pc_lists.json, pubchem_promotion_audit.csv); src/q12/score_pcdiag.py does it for the PubChem channel. A miss share alone ("38% not in the list") does not tell which step to fix.
- Change: rare-adduct-only practice molecules keep the low weight of L35 (2.25%); no more GPU time on them.

### 2026-12-02 p512icegl_q12b against p512icegl: ACCEPT
- Gain +0.0220 on 20 private boards; wins 100%.
- Best slices: 1 spectrum only +0.027; positive mode only +0.018; class 2 (database only) +0.017.
- Worst slices: rare adduct present +0.000; rare adduct only (no [M+H]+ or [M-H]-) +0.000; 4 or more spectra +0.010.
- Warning: class 1, 3 is not in this test; the result says nothing about it
- Report: logs/validation/p512icegl_q12b_vs_p512icegl_clean_20261202-201706.md
- Lesson (fill in by hand): what did we learn, and what do we change in the process?

### 2026-12-02 L38: the no-VT final lost 0.011 on the public board, but practice said +0.0009
- What: Q14 (p512icegl without the VT cell and its 3 inputs) scored 0.502 public; p512icegl scored 0.513. That is about 3 public molecules. On practice (clean23) the same change was +0.0009 (P 85%). The clean suites are Enveda-180 molecules (synthetic library compounds); the VT layer adds natural-product derivatives, so its gain is invisible on them (L36 again, now with a size: about -0.011).
- Rule: a layer that targets natural products (VT, NPX, NPF, E180X) is judged by the public board and the class 3 natural-product share, not by clean0/clean23. Keep VT in the main final. The no-VT final (GATES P5:G1) now has a known public cost of about 0.011; whether to keep that hedge against the VT rule question is your decision before 14 Dec.
- Change: the next no-VT final must be built on the new champion (q12b) and noted with this cost.

### 2026-12-02 L39: a 5-hour training run used the last GPU quota and blocked an accepted submission
- What: I pushed M0 (5 h limit) in parallel with the lever B practice run without knowing the weekly GPU hours left (the browser is not signed in to Kaggle). M0 finished well, but the push of the ACCEPTED lever B submission notebook then failed: "Maximum weekly GPU quota of 30.00 hours reached". The submission waits for the weekly reset.
- Rule: before a GPU push longer than 1 h, sum this week's GPU hours (run times in the harness manifests and kernel logs, from the last Saturday) and keep 3 h in reserve for submission commit runs (about 35 min each). A submission of an accepted change goes before any training run.
- Change: logs/gpu-usage.csv lists each GPU run with its hours; check it before each push.

### 2026-12-02 L40: a change of 1 Dec broke the accept-rule gate, and only the gate runner showed it
- What: src/valid/run.py read suite.json for every suite (class 3 flag, L34). The old draw and edge suites have no suite.json, so the accept-rule test (gate P2:G2) crashed. No decision of 1-2 Dec used those suites, so no verdict changed.
- Change: run.py uses a safe default when suite.json is missing. Rule: after any edit in src/valid, run `gate_checks.py rule` and `leaks` before the next decision.

### 2026-12-03 L41: the Colab path was never run end to end, and the free tier cannot run the pipeline
- What: on 3 Dec the Kaggle GPU quota was still used up, and you said to train on Colab. The browser has your Google sign-in, but Colab says "You are not subscribed" and "zero compute units". Only CPU, T4 and TPU are offered (H100, A100, L4 locked). The T4 runtime has 12.7 GB RAM, 112.6 GB disk and may last about 4.5 h. The harness needs about 90 GB of unzipped inputs plus room to unzip (the runner asks for 140 GB free) and about 2.6 h of T4 time per suite. Gate P2:G11 was met on 2 Dec with Kaggle results ("p509=kaggle p505=kaggle"), so no Colab run ever proved the path.
- Change: before a plan relies on a compute path, run a 1-minute resource probe on it (GPU type, RAM, disk, time limit) and write the numbers in the plan. A gate that passes on the fallback source does not prove the main path.
- Rule: free Colab is for small CPU or T4 jobs only (under 12 GB RAM, under 100 GB disk, under 4 h). A paid Colab plan or compute units are your decision (cost).

### 2026-12-03 L43: 3 watchers hung for 6 to 8 hours on Kaggle calls that never returned
- What: the Mac slept several times on battery. 3 Kaggle CLI calls (2 pushes, 1 status) started near the sleep and never returned, so 3 of 4 watchers stopped at 08:57 to 10:15 UTC. The 10 M0 v2 shards ended at about 14:00 UTC, but the training started only at 18:02 UTC (about 4 h lost). The watchers missed about 9 push tries (the quota was still full, so no submission was lost).
- Change: every Kaggle call in the watchers has a time limit (`kg`, 300 s; downloads 600 to 3,600 s). The M0 v2 chain skips steps that are already COMPLETE, so a restart never runs a step again. The submit watcher retries an empty answer and does not stop.
- Rule: when you check on the watchers, compare the newest log line time with the poll interval. A gap of more than 2 intervals means a hang.

### 2026-12-06 Isomer scorer (hidden card): data build and leak check
- Data: src/scorer/build_data.py -> data/work/scorer/. Split by metric key. Excluded from training, early stop and negatives: 1,883 keys (holdout_keys, the valid-pack holdout, every practice suite truth incl. sealed0/1; 1,570 of them are train structures). Held out for our checks: 3,000 val (early stop) + 3,000 test structures, all from FPNet fold 0 (the public fold-safe FPNet model 0 never saw them) with timsTOF test-adduct spectra.
- Leak check (data/work/scorer/leak_check.json): train in excluded 0; train in val/test 0; train negatives in excluded 0; train negatives in val/test 0; spectra of excluded structures 0; val/test overlap 0. PASSED.
- Fact: all 250 FPNet natural-product panel structures are already our practice structures (draw/slow/sealed), so the panel gives no extra NP test set. NP checks use the practice suites only after training (evaluation only).
- Fact: the pool key of casmi26-v2-pool equals our metric key (274,188 of 274,188 train matches), so pool isomers are deduplicated by metric key; no tautomer of the truth can be a negative.
- Fact: gl_fuse.rerank_multi gets only SMILES, scores and formulas. A 4th re-rank term needs an edit of notebook cell 37 (plain cell, outside the packed pinned code); a dataset version alone cannot add it.

#### 2026-12-06 (11:30 UTC) Isomer scorer: card fix "Remove peaks above the precursor"
- Audit: the first build used only the pipeline filter (precursor + 2.2 Da). The card asks for a 2nd cut. Fixed in src/scorer/build_data.py: keep peaks up to precursor + 0.05 Da (the precursor peak stays; isotope peaks and higher peaks go). The Kaggle step must use the same cut.
- Effect: 761,150 of 2,452,283 spectra (31.0%; timsTOF 40.0%) lost 2,857,850 peaks. 3,880 spectra became empty and left the set (0 timsTOF). Median peaks per spectrum 43 -> 42.
- Leak check run again: PASSED (all counts 0). split, structs, groups, labels and excluded keys are the same as before. The val/test eval spectra are the same rows. Old files are in data/work/scorer/old_prec2.2/.
- Also fixed: the Mac CPU code test (20 steps) is now in logs/experiments.csv and logs/gpu-usage.csv (0 GPU hours).

#### 2026-12-06 (13:30 UTC) Isomer scorer: full run 1 and stop check 1 (PASSED)
- Bug found in the 1% test: best.pt saved in fp16 breaks the DreaMS Fourier frequencies (values up to 5,000; fp16 error 0.33). Final val MRR fell 0.531 -> 0.496. Fix: save fp32. Rule: never cast DreaMS Fourier weights to fp16.
- Full run 1 (Modal A100, 1.13 h, about 4 USD): best step 28,000. Held-out timsTOF test (3,894 groups, truth + up to 24 isomers): ours MRR 0.907, top-1 0.841; FPNet fold 0 0.902, 0.832. Fusion with FPNet: 0.927 (+0.025, 95% CI +0.020 to +0.030).
- clean0 replay (our score as 1 extra stage after ICE+GL, lam 0.5 fixed in advance): +0.0058, 20/20 boards, P 100%, ACCEPT. Rank 1 never moved at lam 0.5 (the 1/(i+1) base is steep). Higher lam gives more on practice (1.5: +0.016), but practice gains did not reach the board 2 times before: the board decides.
- Leak status: clean0 structures are in the exclusion set E (not in training, negatives or early stop).

#### 2026-12-06 (14:20 UTC) Isomer scorer: hidden-test fit, Kaggle step, practice run queued
- Hidden-test fit (held-out timsTOF test, by slice): the fusion with FPNet gains on all large slices (positive +0.023, negative +0.029, [M+H]+ +0.022, [M-H]- +0.028). Weak slice: molecules with 1 spectrum (162 groups): ours alone -0.055, fusion -0.006.
- GAP: no timsTOF training molecule and no clean0 molecule is above 500 Da, but the hidden test reaches 1,159 Da (median 348). Our step is untested above 500 Da. Rule: the Kaggle step scores only candidates of 500 Da or less (ISO_MAX_MASS); heavier groups keep the ICE+GL order.
- Kaggle step: src/scorer/iso_infer.py (same peaks as build_data: 0 differences on 3,000 rows; same scores as the replay: 99% of 5,825 within 1e-7, the rest from 5 RDKit 2024/2026 feature differences). CPU time for clean0: 14 s. The ICE+GL cell saves icegl_scores.json for an exact offline replay of other weights.
- Kaggle refused a notebook title of 54 characters with "400 Bad Request" (limit 50). Use build_harness.py --name for long names.

#### 2026-12-06 (16:50 UTC) Isomer scorer round 2: mass limit 1,160 Da, 1-spectrum fix, Modal cancel
- Modal cancelled 3 detached runs at the same second (15:43 UTC), with no reason in the logs; a tiny job ran fine 20 min later. best.pt survives on the volume, so an eval-only run (train.py --steps 0) recovers the results. Check the Modal web page for a spending limit before long runs.
- Mass: held-out heavy molecules (FPNet fold 0, never seen by either model; non-timsTOF spectra) show a fusion gain at 500-800 and 800-1,160 Da on both splits; 1,160-1,500 Da is mixed (35-45 molecules); above 1,500 Da only 9 molecules. With the timsTOF flag forced on, the gain stays (+0.019 / +0.038). Rule: score candidates up to 1,160 Da (the hidden test ends at 1,159 Da).
- 1-spectrum molecules: 82% negative mode, median 23 peaks (others 100). The loss of full1 came from a weaker model plus a high weight. Fix: all 7 DreaMS layers + peak augmentation (arXiv 2610.37979 recipe) + TTA 8: test fusion vs FPNet +0.011 (uniform weight) / +0.021 (lower weight for 1 spectrum); clean0 replay: 1-spectrum molecules gain at every weight.
- The queued v1 practice run (full1 model) never got a GPU slot; it was replaced by v2 (itsasup/casmi26-isomer-scorer-v2, lam 2.0, 1,160 Da, TTA 8). Practice: casmi-harness-p521-q12b-m0v2-iso2-clean0; submit only on ACCEPT (accept_then_submit).

#### 2026-12-08 (12:00 UTC) L44: M0 v2 lost 0.044 on the board; the team base is now the public 0.531 stack
- Q17 M0 v2 (submission 59428409) scored **0.477** public; its base p521_q12b scored 0.521. Practice said +0.0669 (20/20 boards, P 100%). This is the third practice-to-board mismatch (lever B +0.022 -> 0 twice, L36/L38) and the largest one.
- Likely cause (a guess, not proven): clean0 holds only Enveda-180 molecules (drug-like timsTOF), and M0 v2 was fine-tuned on timsTOF spectra of the same kind of molecules. The hidden test is natural-product-like. A model tuned to the practice domain wins practice and loses the board.
- Rule change: a change that trains on timsTOF/Enveda-180 data gets NO decision from clean0. The board decides it, on the newest team base. The ICEBERG timsTOF fine-tune (item C) has the same risk: it waits for the board result of our isomer scorer before any GPU time.

#### 2026-12-09 (06:15 UTC) L45: 30-minute retry watchers lose the shared slots; zsh does not split $P
- New tool src/tools/submit_at.py: waits for a fixed UTC time, then submits each job not in the list (exact message match, Python API), every 20 s for 15 min, then slower. It never submits a job twice. Log: logs/submit-at-20261210.log.
- Test: a control message from the list matched; the 2 iso messages did not (correct). A first control failed because `$(python ...)` also caught the Kaggle "outdated" warning line on stdout. Write API text to a file, not through `$()`.
- The Bash tool shell is zsh: an unquoted `$P` with 4 pids is 1 word, so `kill $P` did nothing. Use explicit pids or `${=P}`. Kill the parent script before its `sleep`, so it cannot go on to submit.
- The Mac slept on battery from about 01:16 to 06:11 UTC on 9 Dec, so the old watchers paused again. caffeinate -i -s does not stop lid-close sleep on battery. At 00:01 UTC (05:31 IST) the Mac must be on power and awake.

#### 2026-12-10 (14:57 UTC) L46: our isomer scorer lowers the 0.531 stack on the board
- OWN1 iso05 (lam 0.5) = **0.526**, OWN2 iso15 (lam 1.5) = **0.524**; base 0.531. A larger weight hurts more, so the loss comes from the scorer, not from noise in 1 run.
- Our scorer beat FPNet on its own held-out test (MRR 0.907 vs 0.902) and gave +0.006 to +0.026 on clean0, but it loses on the hidden timsTOF test. Same pattern as L44 (M0 v2): our offline tests do not predict the board.

#### 2026-12-12 (15:50 UTC) L48: "the answer is at rank 1 or missing in the weak group" is not proven
- What: 2 public notebooks (and our L6) say that ranks 2-25 hold 0.001 in the weak group, from a reverse probe (0.127 -> 0.006). A rank-2 answer moves to rank 24 and gives only 1/24, so the probe is almost blind to ranks 2-5. Exact limits (src/tools/weak_math.py): ranks 2-25 can hold 0 to 0.033; ranks 6-25 hold at most 0.0055.
- How we found it: the first WAN cell put 10 analogs at rank 2 ("free places"). The clean0 test showed 0 up / 38 down (-0.0435). The design changed to rank 6 (-0.0010).
- Our probes (top1 0.488, drop1 0.078) against practice (p521_base clean0: 0.391, 0.135): when rank 1 is wrong, the hidden lists rescue less (0.078/0.512 = 0.15) than practice (0.22). With the practice rank shape, about 38% of the hidden answers are not in the lists and about 13% are at ranks 2-25 (estimate; proven range 17-42% missing).
- Gap found: STRAT gives the weak group its pre-overlay list, so the analog channel never reaches those lists.
- Rule: before you use a probe claim, calculate what the probe can see at each rank.

#### 2026-12-12 (16:45 UTC) L49: the WAN v1 run failed on a list shorter than 5 molecules
- What: the Kaggle commit run uses a placeholder file with short lists. My check asked for 5 fixed places in every list, so it stopped the run after 52 minutes. All practice lists have 25 molecules, so my offline tests did not show it.
- Change: the check uses min(5, list length), 1 bad molecule keeps its own list and does not stop the others, and the tests now cover lists of 1 to 7 molecules.
- Rule: test each new cell also on the placeholder form of the data (short lists, few molecules) before a push.

