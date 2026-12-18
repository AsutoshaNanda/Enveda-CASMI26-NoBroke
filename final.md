This file explains the whole project in plain English: what it does, how it works, what I tried, and what the results are.

# Enveda CASMI 2026: find a molecule from its mass spectrum (team NoBroke)

## 1. Summary

The Kaggle code competition "Enveda CASMI 2026 - Molecule ID From Mass Spectra" (end: 14 Dec 2026) asks for the structure of unknown small molecules from their mass spectra. For each molecule, a notebook gives up to 25 candidate structures in rank order. Team NoBroke started from public notebook pipelines, tested its own changes on a practice test, and then on the public board. The 2 final files scored 0.532 and 0.531 on the public board and 0.372 and 0.363 on the private board, so the team result is 0.372: final rank 880 of 7,275 (top 12.1%), no medal. Our own changes did not beat the best public notebooks on the public board by more than 0.001.

## Words used in this file

| Word | Meaning |
|---|---|
| Mass spectrum (MS/MS) | The masses (m/z) and heights of the pieces of a broken molecule |
| Adduct | The charged form of the molecule, for example `[M+H]+` (plus 1 proton) |
| timsTOF | The machine type of all hidden test spectra |
| SMILES | A text form of a structure, for example `CCO` (ethanol) |
| Metric key | The first 14 characters of the InChIKey (a fixed code for a structure); the score compares only this part |
| MRR@25 (the score) | The mean of 1 / (rank of the right answer), 0 if not in the 25; 1.0 is perfect |
| Public board, private board | The 2 Kaggle leaderboards: about 31% and 69% of the hidden test; the private board gives the final result |
| Practice test | 233 molecules with known answers (Enveda-180 release) that no public model trained on |
| Simulated boards | 20 random parts of the practice test, with the size and mix of the private board |
| Stack | A public notebook that finds and ranks candidates, named by its public score ("the 0.531 stack") |
| Isomer | A different molecule with the same formula |
| ICEBERG, GLACIER, ICE/GL | 2 public networks that predict the spectrum of a structure; ICE/GL moves up the best-matching isomers |
| M0, M0 v2 | Our GLACIER versions, trained more on timsTOF spectra |
| Isomer scorer | Our own network that scores each structure against a spectrum |
| VT | A public table of "virtual" natural products (1 chemical step from known ones) |
| Lever B | Our change: PubChem candidates for molecules with a strong library match |
| WAN | Our final change, "weak-group analog insert" (section 2) |
| LEO v1 to v31 | The submission series of my teammate |

## 2. Final algorithm

Kaggle uses the better private score of the 2 final files.

| | File 1: LEO v28 | File 2: casmi-p531-wan |
|---|---|---|
| Kaggle submission | 59863222 | 59802242 |
| Made by | cleocantcompete (teammate) | itsasup (me) |
| Base | Public 0.532 stack (cosmorin "neon17") | Public 0.531 stack (sanpier "neural rank-1 swap", ozertuu copy) |
| Added step | msbuddy 2.1.2 formula gate (formula probability 0.95 or more, full mode, library guard 0.90) | WAN (below) |
| Public / private | 0.532 / 0.372 | 0.531 / 0.363 |

The 0.531 stack does these steps:

1. **Library search:** compare the spectrum with known spectra.
2. **Candidates:** get structures with the right mass from PubChem copies and the VT table.
3. **Scoring:** learned scorers (for example FPNet) score each candidate.
4. **ICE/GL:** move up the isomers whose predicted spectrum matches best.
5. **Fusion:** a weighted sum of scores and priors (for example popularity) gives the order. A neural network can swap rank 1.

**WAN** (`src/tools/wan_cell.py`) changes only the "weak" lists: no library match of 0.825 or more, and positive mode. It keeps ranks 1 to 5. It puts the 5 best new structures from the stack's analog channel (a search for related structures) at ranks 6 to 10. A public probe showed that ranks 6 to 25 of the weak lists hold at most 0.0055 of the score, so the risk is small.

## 3. Inputs and outputs

**Input** (1 row for each spectrum, 1 or more spectra for each molecule): fragment m/z values and heights, precursor m/z (the mass of the whole ion), adduct, ion mode, machine type, and collision energy.

**Output:** `submission.csv` with 1 row for each molecule: `molecule_id` and up to 25 SMILES in rank order, joined by `;`.

**Example** (1 practice molecule from the public Enveda-180 release, run of our 0.513 pipeline):

| | Value |
|---|---|
| Input | `[M+H]+`, positive mode, timsTOF, precursor m/z 287.187355, collision energy 60 eV, 5 peaks; the 3 highest: 81.0449 (1.0), 106.0635 (0.041), 82.0510 (0.039) |
| Output, ranks 1 to 3 of 25 | `CC(C)(C)N1C=C(C=N1)CNC(C2=CC=CC=C2)C(=O)N`; `CC(C)(C)N1C=C(C=N1)CNC2=CC=C(C=C2)C(=O)NC`; `CC(=O)NC1=CC=C(C=C1)NCC2=CN(N=C2)C(C)(C)C` |
| Right answer | `CC(C)(C)N1C=C(CNC(C(=O)N)C2=CC=CC=C2)C=N1` (the same structure as rank 1), so this molecule scores 1.0 |

## 4. Libraries and frameworks

Python, pandas, NumPy, PyArrow, h5py, RDKit, PyTorch, PyTorch Lightning, LightGBM (in the analog ranker of the stack), ms-pred (ICEBERG and GLACIER), MAGMa (fragment labels for GLACIER training), DreaMS (the spectrum encoder in our isomer scorer), msbuddy 2.1.2 (file 1), the Kaggle command-line tool and API, Kaggle notebooks (T4 GPU), and Modal (A100 GPU for the isomer scorer).

## 5. Training pipeline

1. Make the metric keys for all training structures (`src/01_metric_keys.py`).
2. Hold out 1,250 structures (`src/02_select_holdout.py`). Build the practice suites and the 20 simulated boards (`src/03_make_practice.py`, `src/valid/`).
3. Copy a public stack. Run it on the practice suites with a Kaggle harness (`src/kaggle_harness/build_harness.py`).
4. Score each change on the 20 boards (`python -m valid.run`). Accept a change only if the mean gain is above 0, the chance of a gain is 90% or more, and no class loses more than 0.01.
5. Train our own models: M0 and M0 v2 GLACIER (`src/06_glacier_dataset.py`, `src/m0/`, notebooks `m0-*`) and the isomer scorer (`src/scorer/`, on Modal).
6. Put an accepted change into a submission notebook (`src/kaggle_harness/build_baseline.py`, `src/p520/`, `src/tools/make_*.py`). Push it to Kaggle and submit it.
7. Final week: measure the room for gain with 2 probe files, build WAN, and pick the 2 finals by hand.

## 6. How I checked the model

- **Split:** by structure (metric key), so a structure is never in training and test. The practice test holds 233 molecules that no public model trained on. The 20 simulated boards copy the private board (noise: standard deviation 0.019).
- **Score:** MRR@25 on the metric key, the same as Kaggle.
- **M0 and M0 v2:** held-out timsTOF spectra. The mean cosine match went from 0.467 to 0.698 (M0) and from 0.475 to 0.709 (M0 v2).
- **Isomer scorer:** 266,625 training structures; 3,000 validation and 3,000 test structures (timsTOF). I took out the 1,883 practice structures before training. Test result: isomer MRR 0.907 and rank-1 rate 0.841, against 0.902 and 0.832 for the public FPNet model.
- **Overfitting control:** early stop on validation, peak noise in training, the mean of 8 noisy copies at test time, and a leak check.
- **Error analysis:**
  - 88 of 233 practice answers (37.8%) were not in the top 25. Most were rare adducts or negative mode.
  - Molecules with only rare adducts: 0 of 59 found. Negative-mode-only molecules (14 of 233): score 0.036.
  - With the answers removed from the structure stores, the p509 copy still found 8 of 233 (MRR 0.021).
  - Public probes on the 0.531 stack: rank 1 only = 0.488, rank 1 removed = 0.078. The right answer is at rank 2 for only 4.6% to 7.3% of molecules. Perfect rank-2 swaps give at most +0.036, so big gains need new candidates, not a new order.

## 7. What I tried

The practice gain is against the file before it. "—" means no practice run.

| Name | What it is | Practice gain | Public | Private | What I learned |
|---|---|---|---|---|---|
| p505, p509, p512 | Public notebooks, unchanged | — | 0.505, 0.509, 0.512 | 0.365, 0.362, 0.358 | A safe start |
| Q11 ICE/GL | p512 + public isomer re-rank | +0.0062 | 0.513 | 0.362 | The only own public gain (+0.001) |
| Q14 no VT | Q11 without the VT table | +0.0009 | 0.502 | 0.365 | Public said VT is worth +0.011; private said −0.003 |
| Q12 lever B | Q11 + PubChem candidates for library-matched molecules | +0.022 | 0.513 | 0.363 | Practice gain, no board gain |
| Q15 lever B | Lever B on the public 0.521 stack | +0.022 | 0.521 | 0.363 | Same: no board gain |
| Q17 M0 v2 | Q15 with our timsTOF GLACIER | +0.067 | 0.477 | 0.355 | Practice could not judge timsTOF-trained models |
| LEO v4 | Public 0.531 stack, unchanged | — | 0.531 | 0.364 | The base of the last week |
| OWN1, OWN2 | 0.531 stack + our isomer scorer (weight 0.5, 1.5) | — | 0.526, 0.524 | 0.364, 0.362 | Our scorer hurts the public score; more weight hurts more |
| n12 | Public 0.532 stack + 12-model vote on rank 1 | — | 0.532 | 0.375 | No public gain: stop rank-1 swaps |
| WAN | 0.531 stack + 5 analog structures at ranks 6 to 10 | — | 0.531 | 0.363 | No gain, no loss (final file 2) |
| LEO v28 | Public 0.532 stack + msbuddy formula gate | — | 0.532 | 0.372 | Final file 1 |
| LEO v29 | 0.532 stack + M0 v2 + other changes + msbuddy gate + a 3rd large scorer model | — | 0.532 | 0.377 | Best private score of the team, not picked |

Small tests:

- Library search with a 3 ppm window instead of 10 ppm lost answers (REJECT).
- The public "0.523" fusion change lost 0.0093 on practice (REJECT).
- A public notebook with "0.536" in its title scored 0.451 for us.

## 8. Problems and fixes

| Problem | Fix |
|---|---|
| Public models trained on our first practice structures, so practice scores were too high | Clean suites from Enveda-180 structures that are not in the training data |
| Answers that are in no structure store could not be tested | A harness cell removes the answer rows from the stores and checks that 0 are left |
| The practice test had 25% rare-adduct-only molecules; the visible test has 2.25% | Board weights that give these molecules the test share |
| The Kaggle GPU limit (30 hours each week) stopped some runs | Keep 3 hours for submission runs; train the isomer scorer on Modal (about 15 USD) |
| Timed submit scripts died when the Mac slept or shut down | Time limits on each Kaggle call, a resumable chain, `caffeinate`, and a manual fallback |
| The 0.532 stack uses "neon" models with no public training code, and the host requires training code | Final file 2 (WAN) has no neon models |

## 9. How to repeat the result

- **Seeds:** holdout 42 (`src/02_select_holdout.py`), clean suite 4100 (`src/valid/clean_suite.py`), boards 7 (`src/valid/config.py`), bootstrap 11 (`src/valid/scoring.py`).
- **Versions:** Kaggle image with Python 3.13 and the RDKit 2025.3.6 wheel; msbuddy 2.1.2. There is no `requirements.txt` for the local scripts.
- **Model weights:** GitHub release `weights-v1` of this repo (M0, M0 v2, isomer scorer v2), with SHA-256 checksums.
- **Practice check:** `cd src && python -m valid.run --method p521_q12b --base p521_base --tier clean --log`
- **Final file 2:** `notebooks/casmi-p531-wan/`. Put your own Kaggle user name in `kernel-metadata.json`, then run `kaggle kernels push -p notebooks/casmi-p531-wan`.
- **Not here:** the competition data and all files made from its rows, the code of final file 1 (LEO v28, on my teammate's Kaggle account), and some run logs and helper scripts (for example the build scripts of M0 v2). Because of this, the repo does not repeat each step from start to end.

## 10. Impact and results

| Result | Number | Source |
|---|---|---|
| Final private score (better of the 2 final files) | 0.372 | Kaggle submission list, 59863222, read 18 Dec 2026 |
| Final private rank | 880 of 7,275 teams (top 12.1%), no medal | Final private leaderboard (Kaggle API), 18 Dec 2026 |
| Bronze line (top 10%, rank 727) | 0.374 | Final private leaderboard (Kaggle API), 18 Dec 2026 |
| Private score of final file 2 | 0.363 | Kaggle submission list, 59802242 |
| Public score and rank | 0.532, rank 885 of 7,275 teams | Public leaderboard download, 18 Dec 2026 |
| Best private score of all team files | 0.377 (LEO v29, not picked); this score is at ranks 485 to 557, in the bronze zone | Kaggle submission list and final private leaderboard |
| Private rank 1 score | 0.509 | Final private leaderboard (Kaggle API), 18 Dec 2026 |
| Our first own file | Public 0.513 (rank 436 of 6,438 on 1 Dec); private 0.362 | Submission 59198798 |

## 11. Lessons learned

- The public board (31% of the test) can mislead. VT gave +0.011 public but −0.003 private, and the public order of our files did not hold on the private board.
- Our practice test missed board effects too (lever B: +0.022 practice, 0 public). A practice test must copy the real test, including the machine type.
- When 900 teams share the same public score, a re-rank of the same candidates cannot win. New candidates are the bigger lever.
- Do not pick the final files by public score only. 2 files that we did not pick (LEO v29 0.377, n12 0.375) were above the bronze line of 0.374.
- Read the host's rule answers before the final pick.
- Measure the room for gain (probe files) before a week of small changes.

## My own contribution

Team NoBroke had 2 members after the team merge on 7 Dec 2026: itsasup (me) and cleocantcompete. I worked with Claude Code as a coding assistant.

- **Me:** the practice test and board check (`src/valid/`), the Kaggle harness, Q11 (our 0.513), lever B, M0 and M0 v2, the isomer scorer, the probes, the 12-model vote, and WAN (final file 2).
- **My teammate:** the LEO series, with the best public score (0.532) and final file 1 (0.372 private).
- I shared the M0 v2 weights with my teammate as a Kaggle dataset. LEO v12, v20 to v22, v27, v29, and v30 used them. These files scored 0.531 to 0.532 public (no gain over their base) and 0.365 to 0.377 private. The unchanged 0.531 stack scored 0.364 private. Each of these files has other changes too, so the share of M0 v2 in the private gain is not proven.
