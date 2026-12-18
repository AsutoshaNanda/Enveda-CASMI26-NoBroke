# Validation report: p512icegl_novt against p512icegl

Tier `clean23`. Suites: clean0, clean0c3. Made on 20261202-125150.

## 1. Leak checks

- clean0: PASS (6 checks)
- clean0c3: PASS (6 checks)

## Problems

- p512icegl_novt / clean0: 0 molecules without a timsTOF spectrum left out (harness input)
- p512icegl_novt / clean0: 0 class 2 or 3 molecules left out (structure in an outside library)
- p512icegl_novt / clean0: its candidate lists were not filtered, so the 0 class 3 molecules are 'class 2-like' here (no library spectra, truth still in the databases)
- p512icegl_novt / clean0c3: 0 molecules without a timsTOF spectrum left out (harness input)
- p512icegl_novt / clean0c3: 0 class 2 or 3 molecules left out (structure in an outside library)
- p512icegl / clean0: 0 molecules without a timsTOF spectrum left out (harness input)
- p512icegl / clean0: 0 class 2 or 3 molecules left out (structure in an outside library)
- p512icegl / clean0: its candidate lists were not filtered, so the 0 class 3 molecules are 'class 2-like' here (no library spectra, truth still in the databases)
- p512icegl / clean0c3: 0 molecules without a timsTOF spectrum left out (harness input)
- p512icegl / clean0c3: 0 class 2 or 3 molecules left out (structure in an outside library)

## 2. Scores of p512icegl_novt

private = 20 simulated private boards (275 molecules); public = 20 boards of 125 molecules.

| suite    |   molecules |   private_mean |   private_sd |   private_min |   private_max |   public_mean |   public_sd |   class1 |   class2 |   class3 |
|:---------|------------:|---------------:|-------------:|--------------:|--------------:|--------------:|------------:|---------:|---------:|---------:|
| clean0   |         233 |         0.6059 |       0.0290 |        0.5582 |        0.6548 |        0.6216 |      0.0260 |      nan |   0.4737 | nan      |
| clean0c3 |         233 |         0.0276 |       0.0082 |        0.0136 |        0.0491 |        0.0272 |      0.0131 |      nan | nan      |   0.0211 |

## 3. Class-mix test (the true mix of the hidden test is not known)

| class mix            |   expected score |
|:---------------------|-----------------:|
| guess_28_20_52       |              nan |
| more_class1_45_25_30 |              nan |
| more_class3_15_20_65 |              nan |
| equal_33_33_33       |              nan |

## 4. Slices (base draws pooled, 466 molecules)

| slice                                  |   molecules |   score |   base |   gain | small   |
|:---------------------------------------|------------:|--------:|-------:|-------:|:--------|
| class 2 (database only)                |         233 |  0.4737 | 0.4723 | 0.0014 | False   |
| class 3 (no database)                  |         233 |  0.0211 | 0.0211 | 0.0000 | False   |
| 1 spectrum only                        |          82 |  0.1946 | 0.1946 | 0.0000 | False   |
| 4 or more spectra                      |          90 |  0.2186 | 0.2166 | 0.0020 | False   |
| positive mode only                     |         438 |  0.2621 | 0.2613 | 0.0008 | False   |
| negative mode only                     |          28 |  0.0179 | 0.0179 | 0.0000 | True    |
| rare adduct present                    |         118 |  0.0000 | 0.0000 | 0.0000 | False   |
| rare adduct only (no [M+H]+ or [M-H]-) |         118 |  0.0000 | 0.0000 | 0.0000 | False   |
| 10 peaks or fewer (median)             |           2 |  0.0000 | 0.0000 | 0.0000 | True    |

## 5. Paired test: p512icegl_novt against p512icegl

| suite    |   private_gain |   wins |   losses |   public_gain |   public_min |   public_max |   molecules_up |   molecules_down |
|:---------|---------------:|-------:|---------:|--------------:|-------------:|-------------:|---------------:|-----------------:|
| clean0   |         0.0018 |     17 |        3 |        0.0020 |      -0.0004 |       0.0059 |              2 |                2 |
| clean0c3 |         0.0000 |      0 |        0 |        0.0000 |       0.0000 |       0.0000 |              0 |                0 |

## 6. Decision

**REJECT**. Mean private gain +0.0009 on 40 private boards; wins on 42% of them.

Structure resampling (233 structures, each 1 unit): gain +0.0006, 90% interval [-0.0001, +0.0014], P(gain > 0) = 85%, noise (1 sd) 0.0005. A true gain much smaller than about 0.0010 cannot be seen.

- Reason: P(gain > 0) is 85% by structure resampling (needs 90%)
- Warning: wins on only 42% of private boards (warning below 60%)
- Warning: class 1 is not in this test; the result says nothing about it

Rule: see `src/valid/config.py` (ACCEPT) and `guides/07-validation-pipeline.md`.
