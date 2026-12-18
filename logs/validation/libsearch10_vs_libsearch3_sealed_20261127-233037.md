# Validation report: libsearch10 against libsearch3

Tier `sealed`. Suites: sealed0, sealed1. Made on 20261127-233037.

## 1. Leak checks

- sealed0: PASS (6 checks)
- sealed1: PASS (6 checks)

## 2. Scores of libsearch10

private = 20 simulated private boards (275 molecules); public = 20 boards of 125 molecules.

| suite   |   molecules |   private_mean |   private_sd |   private_min |   private_max |   public_mean |   public_sd |   class1 |   class2 |   class3 |
|:--------|------------:|---------------:|-------------:|--------------:|--------------:|--------------:|------------:|---------:|---------:|---------:|
| sealed0 |         400 |         0.2144 |       0.0253 |        0.1745 |        0.2604 |        0.2096 |      0.0320 |   0.7475 |   0.0000 |   0.0000 |
| sealed1 |         400 |         0.2277 |       0.0250 |        0.1804 |        0.2784 |        0.2390 |      0.0497 |   0.8001 |   0.0000 |   0.0000 |

## 3. Class-mix test (the true mix of the hidden test is not known)

| class mix            |   expected score |
|:---------------------|-----------------:|
| guess_28_20_52       |           0.1815 |
| more_class1_45_25_30 |           0.3057 |
| more_class3_15_20_65 |           0.0939 |
| equal_33_33_33       |           0.2192 |

## 4. Slices (base draws pooled, 800 molecules)

| slice                                    |   molecules |   score |   base |    gain | small   |
|:-----------------------------------------|------------:|--------:|-------:|--------:|:--------|
| class 1 (library match possible)         |          70 |  0.7730 | 0.7523 |  0.0207 | False   |
| class 2 (database only)                  |         186 |  0.0000 | 0.0000 |  0.0000 | False   |
| class 3 (no database)                    |         544 |  0.0000 | 0.0000 |  0.0000 | False   |
| group A (timsTOF natural products)       |         160 |  0.2249 | 0.2155 |  0.0094 | False   |
| group B (enveda-180)                     |         320 |  0.0000 | 0.0000 |  0.0000 | False   |
| group C (other libraries)                |         320 |  0.0566 | 0.0568 | -0.0002 | False   |
| 1 spectrum only                          |         173 |  0.0731 | 0.0705 |  0.0026 | False   |
| 4 or more spectra                        |         186 |  0.0780 | 0.0780 |  0.0000 | False   |
| positive mode only                       |         597 |  0.0597 | 0.0589 |  0.0008 | False   |
| negative mode only                       |          69 |  0.0505 | 0.0505 |  0.0000 | False   |
| both modes                               |         134 |  0.1119 | 0.1045 |  0.0074 | False   |
| rare adduct present                      |         136 |  0.0441 | 0.0404 |  0.0037 | False   |
| mass below 250 Da                        |          50 |  0.1667 | 0.1667 |  0.0000 | False   |
| mass 250 to 500 Da                       |         606 |  0.0621 | 0.0597 |  0.0024 | False   |
| mass 500 to 800 Da                       |         122 |  0.0463 | 0.0463 |  0.0000 | False   |
| mass above 800 Da                        |          22 |  0.1136 | 0.1136 |  0.0000 | True    |
| 10 peaks or fewer (median)               |          40 |  0.1031 | 0.1031 |  0.0000 | False   |
| many isomers (20+ with the same formula) |         284 |  0.0375 | 0.0377 | -0.0002 | False   |
| few isomers (1 to 3)                     |         216 |  0.0648 | 0.0648 |  0.0000 | False   |
| not timsTOF query                        |         320 |  0.0566 | 0.0568 | -0.0002 | False   |

## 5. Paired test: libsearch10 against libsearch3

| suite   |   private_gain |   wins |   losses |   public_gain |   public_min |   public_max |   molecules_up |   molecules_down |
|:--------|---------------:|-------:|---------:|--------------:|-------------:|-------------:|---------------:|-----------------:|
| sealed0 |        -0.0052 |      0 |       19 |       -0.0059 |      -0.0150 |       0.0000 |              0 |                2 |
| sealed1 |         0.0187 |     20 |        0 |        0.0215 |       0.0000 |       0.0550 |              3 |                0 |

## 6. Decision

**ACCEPT**. Mean private gain +0.0068 on 40 private boards; wins on 50% of them.

Structure resampling (400 structures, each 1 unit): gain +0.0089, 90% interval [-0.0031, +0.0226], P(gain > 0) = 84%, noise (1 sd) 0.0078. A true gain much smaller than about 0.0157 cannot be seen.

- Warning: sealed verdict: CONFIRMED

Rule: see `src/valid/config.py` (ACCEPT) and `guides/07-validation-pipeline.md`.
