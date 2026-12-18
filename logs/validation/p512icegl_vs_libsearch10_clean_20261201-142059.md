# Validation report: p512icegl against libsearch10

Tier `clean`. Suites: clean0. Made on 20261201-142059.

## 1. Leak checks

- clean0: PASS (6 checks)

## Problems

- p512icegl / clean0: 0 molecules without a timsTOF spectrum left out (harness input)
- p512icegl / clean0: 0 class 2 or 3 molecules left out (structure in an outside library)
- p512icegl / clean0: its candidate lists were not filtered, so the 0 class 3 molecules are 'class 2-like' here (no library spectra, truth still in the databases)

## 2. Scores of p512icegl

private = 20 simulated private boards (275 molecules); public = 20 boards of 125 molecules.

| suite   |   molecules |   private_mean |   private_sd |   private_min |   private_max |   public_mean |   public_sd |   class1 |   class2 |   class3 |
|:--------|------------:|---------------:|-------------:|--------------:|--------------:|--------------:|------------:|---------:|---------:|---------:|
| clean0  |         233 |         0.4753 |       0.0187 |        0.4448 |        0.5080 |        0.4650 |      0.0353 |      nan |   0.4723 |      nan |

## 3. Class-mix test (the true mix of the hidden test is not known)

| class mix            |   expected score |
|:---------------------|-----------------:|
| guess_28_20_52       |              nan |
| more_class1_45_25_30 |              nan |
| more_class3_15_20_65 |              nan |
| equal_33_33_33       |              nan |

## 4. Slices (base draws pooled, 233 molecules)

| slice                      |   molecules |   score |   base |   gain | small   |
|:---------------------------|------------:|--------:|-------:|-------:|:--------|
| class 2 (database only)    |         233 |  0.4723 | 0.0000 | 0.4723 | False   |
| 1 spectrum only            |          41 |  0.3648 | 0.0000 | 0.3648 | False   |
| 4 or more spectra          |          45 |  0.4258 | 0.0000 | 0.4258 | False   |
| positive mode only         |         219 |  0.5002 | 0.0000 | 0.5002 | False   |
| negative mode only         |          14 |  0.0357 | 0.0000 | 0.0357 | True    |
| rare adduct present        |          59 |  0.0000 | 0.0000 | 0.0000 | False   |
| 10 peaks or fewer (median) |           1 |  0.0000 | 0.0000 | 0.0000 | True    |

## 5. Paired test: p512icegl against libsearch10

| suite   |   private_gain |   wins |   losses |   public_gain |   public_min |   public_max |   molecules_up |   molecules_down |
|:--------|---------------:|-------:|---------:|--------------:|-------------:|-------------:|---------------:|-----------------:|
| clean0  |         0.4753 |     20 |        0 |        0.4650 |       0.3707 |       0.5177 |            145 |                0 |

## 6. Decision

**ACCEPT**. Mean private gain +0.4753 on 20 private boards; wins on 100% of them.

Structure resampling (233 structures, each 1 unit): gain +0.4723, 90% interval [+0.4226, +0.5191], P(gain > 0) = 100%, noise (1 sd) 0.0298. A true gain much smaller than about 0.0596 cannot be seen.

- Warning: class 1, 3 is not in this test; the result says nothing about it

Rule: see `src/valid/config.py` (ACCEPT) and `guides/07-validation-pipeline.md`.
