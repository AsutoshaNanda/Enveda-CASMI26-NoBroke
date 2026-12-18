# The validation pipeline (for the whole project)

**Bottom line:** 1 command tests any method on 12 practice suites: 5 random draws and 7 edge cases. It checks for leaks, scores 20 simulated private boards for each suite, compares against a base, and writes a report with ACCEPT or REJECT. A full run of a fast method takes about 5 minutes.

Written on 2026-11-27. Code: `src/valid/`. Settings: `src/valid/config.py`.

The improvement process that uses this pipeline (champion against challengers, weak points, lessons) is in `guides/08-winning-plan.md`.

## 1. The commands (run them in the `src/` folder)

Loop commands: `python -m valid.loop --status`, `--init METHOD`, `--challenge METHOD --queue-id QXX`. Weak points: `python -m valid.weakness --method METHOD`.

Use the Python of the `casmi` environment: `/opt/anaconda3/envs/casmi/bin/python`.

| Purpose | Command |
|---|---|
| Build the edge suites and the boards (once) | `python -m valid.run --build` |
| Score 1 method | `python -m valid.run --method NAME --tier full` |
| Test a change against a base, with the decision | `python -m valid.run --method NEW --base OLD --tier full --log` |
| Check a file before a Kaggle submission | `python -m valid.run --check-file ../submissions/FILE.csv` |
| Pack the suites for a Kaggle or Colab run | `python -m valid.run --export` |

Tiers: `quick` (3 suites, for slow methods), `standard` (7 suites), `full` (12 suites, before each decision).

## 2. What 1 run does

1. **Build:** makes the suites and the boards if they are missing.
2. **Leak checks:** 5 checks for each suite. If 1 check fails, the run stops, because the scores would be false.
3. **Run:** runs a local method, or finds the files of an outside method.
4. **Format check:** column names, all molecules present, 1 to 25 guesses, invalid SMILES, repeated structures.
5. **Score:** MRR@25 with the official metric key, on 20 private-size boards (275 molecules) and 20 public-size boards (125 molecules) for each suite.
6. **Class-mix test:** the expected score for 4 possible class mixes, because the true mix is not known.
7. **Slices:** the score for 20 molecule groups (see section 4).
8. **Paired test:** the base and the change on the same boards.
9. **Decision and report:** `logs/validation/<name>.md` and `.json`. With `--log`, the pipeline also adds 1 row to `logs/experiments.csv`.

## 3. The 12 suites

| Suite | What it tests |
|---|---|
| draw0 to draw4 | 5 random draws of spectra and classes. They show the normal noise. |
| edge_noise | 20% extra random small peaks. Real timsTOF spectra are noisier than library spectra. |
| edge_dropout | 30% of the small peaks removed. |
| edge_shift | All masses shifted by -1.5 ppm, plus a random shift. timsTOF has a known drift of about -1.5 ppm. |
| edge_single | Only 1 spectrum for each molecule. 14% of the test molecules have only 1. |
| edge_neg | Only negative-mode spectra. |
| edge_absent2 | The truth is in no library. This is the "truth absent" control of thread 758541. |
| edge_absent3 | The truth is in no library and in no candidate list. Only generation can find it. |

The edge suites use the same molecules as draw0, so a base and a change are always compared on the same molecules.

## 4. The slices (molecule groups that the hidden test can hold)

Class 1, 2 and 3; group A, B and C; 1 spectrum, 4 or more spectra; positive mode only, negative mode only, both modes; a rare adduct; mass below 250, 250 to 500, 500 to 800, above 800 Da; 10 peaks or fewer; many isomers (20 or more with the same formula), few isomers (1 to 3); not timsTOF.

## 5. The rule to ACCEPT a change (version 2, 27 Nov)

All of these must be true:
- The mean gain on the 5 dev draws is more than 0.
- **Structure resampling** gives P(gain > 0) of 90% or more. The test resamples structures, not boards, because the same structure is in all 5 draws.
- No class loses more than 0.01.
- No edge suite loses more than 0.01.

Warnings (they do not block a change): a win share below 60% of the 100 private boards, and a slice of 30 or more molecules that loses more than 0.02.

**Weights:** each molecule has a raking weight. The weights give the target group mix (A 60%, B 25%, C 15%) and the target class mix (28%, 20%, 52%). No molecule gets more than 1%. The boards draw molecules with these weights, with repeats.

**What the rule can see:** for a change of the library-search type, the noise is about 0.0035 (1 sd). A true gain below about 0.007 is hard to see. The report prints this limit for each change.

## 5b. The sealed final exam

- 400 new structures: 80 of the 250 group A structures, plus 160 new B and 160 new C. They are in no dev draw. A leak check keeps them apart.
- 2 draws: `sealed0` and `sealed1`. Open them only in phase 5: `python -m valid.run --method NEW --base OLD --final`.
- Each opening is logged in `logs/sealed-usage.csv`. After 3 openings, the pipeline gives a warning.
- The set is small, so it gives only 3 verdicts: CONFIRMED (P(gain > 0) of 80% or more), NOT CONTRADICTED (gain not below -0.002), or CONTRADICTED (the change is rejected).

## 6. The leak checks (6 checks)

1. Each truth is a held-out structure.
2. Class 2 and 3: no library spectrum of the truth is left.
3. Class 1: the library keeps only spectra from machines that the query spectra do not use.
4. Class 3: the truth is removed from all candidates.
5. Each training file in `TRAINING_MANIFESTS` (now: the GLACIER data set) holds no held-out structure.

Check 6 (added 27 Nov): no dev suite holds a sealed structure, and no sealed suite holds a dev structure.

On the first run, check 3 failed on 10 suites. Some group C queries came from 2 machines, and the library kept spectra from the second machine. I fixed the builder. Now all 60 checks pass.

## 7. How to add a method

- **Local method** (it runs on this computer): write a function `fn(suite, out_csv, **params)` in `src/valid/methods.py`. Add it to `METHODS` in `config.py`. The function must not read `truth.csv`.
- **Outside method** (Kaggle or Colab, for example the 0.509 pipeline):
  1. Run `--export`.
  2. Run the pipeline on each suite of `data/work/export/valid_pack/`. The pack holds no answers. Follow its `README.txt`. Remove the excluded structures from **all** libraries and candidate sources, also outside libraries such as GNPS and MassBank.
  3. Copy each `submission.csv` to `data/work/runs/<method>/<suite>/`.
  4. Run `python -m valid.run --method p509 --tier quick`. The pipeline scores the suites that exist and lists the missing ones.

**Do not share** the pack or the practice files. They come from the competition data.

## 8. The first results (test methods, not a real pipeline)

| Item | Result |
|---|---|
| Library search, 10 ppm: simulated private score | 0.174 to 0.181 (5 draws); class 1: 0.77 to 0.80; classes 2 and 3: 0 |
| Board-to-board spread (1 standard deviation) | private 0.012 to 0.022; public up to 0.029 |
| 3 ppm against 10 ppm (version 2 rule) | REJECT: -0.006, P(gain > 0) = 0% |
| 10 ppm against 3 ppm (the reverse) | ACCEPT: +0.006, P(gain > 0) = 100% |
| 10 ppm against 3 ppm on the sealed set | CONFIRMED: +0.009, P(gain > 0) = 84% |
| Public-board noise in the same test | On draw0, a worse change shows up to +0.007 on a public-size board |
| Class-mix test | The expected score goes from 0.12 to 0.37 with the class mix. Gate 2 must fix the mix. |

## 9. Limits (what the pipeline cannot do yet)

- The real 0.509 pipeline has not run on the suites yet. It needs a Kaggle or Colab GPU.
- Some public models trained on the held-out structures, so their practice scores are too high. Compare a base and a change. Do not trust the absolute level.
- The class mix is a guess until Gate 2 compares the practice scores with 2 real board scores.
- Group C queries are not timsTOF spectra. Group A is the closest copy of the hidden test.
- Old scripts `src/04_score.py` and `src/05_libsearch_baseline.py` are replaced by `src/valid/`. Do not use them for decisions.
