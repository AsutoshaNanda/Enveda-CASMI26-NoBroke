# Validation report: libsearch3 against libsearch10

Tier `slow`. Suites: slow0, slow1. Made on 20261128-153509.

## 1. Leak checks

- slow0: PASS (6 checks)
- slow1: PASS (6 checks)

## 2. Scores of libsearch3

private = 20 simulated private boards (275 molecules); public = 20 boards of 125 molecules.

| suite   |   molecules |   private_mean |   private_sd |   private_min |   private_max |   public_mean |   public_sd |   class1 |   class2 |   class3 |
|:--------|------------:|---------------:|-------------:|--------------:|--------------:|--------------:|------------:|---------:|---------:|---------:|
| slow0   |         400 |         0.2555 |       0.0273 |        0.2185 |        0.3085 |        0.2286 |      0.0339 |   0.8803 |   0.0000 |   0.0000 |
| slow1   |         400 |         0.2335 |       0.0198 |        0.2023 |        0.2799 |        0.2509 |      0.0328 |   0.8309 |   0.0000 |   0.0000 |

## 3. Class-mix test (the true mix of the hidden test is not known)

| class mix            |   expected score |
|:---------------------|-----------------:|
| guess_28_20_52       |           0.2524 |
| more_class1_45_25_30 |           0.4057 |
| more_class3_15_20_65 |           0.1352 |
| equal_33_33_33       |           0.3005 |

## 4. Slices (base draws pooled, 800 molecules)

| slice                                    |   molecules |   score |   base |    gain | small   |
|:-----------------------------------------|------------:|--------:|-------:|--------:|:--------|
| class 1 (library match possible)         |         122 |  0.8544 | 0.8629 | -0.0085 | False   |
| class 2 (database only)                  |         179 |  0.0000 | 0.0000 |  0.0000 | False   |
| class 3 (no database)                    |         499 |  0.0000 | 0.0000 |  0.0000 | False   |
| group A (timsTOF natural products)       |         314 |  0.2704 | 0.2707 | -0.0003 | False   |
| group B (enveda-180)                     |         305 |  0.0033 | 0.0033 |  0.0000 | False   |
| group C (other libraries)                |         181 |  0.1013 | 0.1065 | -0.0052 | False   |
| 1 spectrum only                          |         191 |  0.0976 | 0.0976 |  0.0000 | False   |
| 4 or more spectra                        |         184 |  0.1251 | 0.1246 |  0.0005 | False   |
| positive mode only                       |         532 |  0.1212 | 0.1231 | -0.0019 | False   |
| negative mode only                       |          95 |  0.1158 | 0.1158 |  0.0000 | False   |
| both modes                               |         173 |  0.1662 | 0.1665 | -0.0003 | False   |
| rare adduct present                      |         149 |  0.1846 | 0.1846 |  0.0000 | False   |
| mass below 250 Da                        |          59 |  0.2262 | 0.2249 |  0.0013 | False   |
| mass 250 to 500 Da                       |         601 |  0.0983 | 0.0985 | -0.0002 | False   |
| mass 500 to 800 Da                       |         111 |  0.2057 | 0.2147 | -0.0090 | False   |
| mass above 800 Da                        |          29 |  0.3103 | 0.3103 |  0.0000 | True    |
| 10 peaks or fewer (median)               |          27 |  0.0926 | 0.0926 |  0.0000 | True    |
| many isomers (20+ with the same formula) |         262 |  0.0474 | 0.0478 | -0.0004 | False   |
| few isomers (1 to 3)                     |         245 |  0.1898 | 0.1939 | -0.0041 | False   |
| not timsTOF query                        |         181 |  0.1013 | 0.1065 | -0.0052 | False   |

## 5. Paired test: libsearch3 against libsearch10

| suite   |   private_gain |   wins |   losses |   public_gain |   public_min |   public_max |   molecules_up |   molecules_down |
|:--------|---------------:|-------:|---------:|--------------:|-------------:|-------------:|---------------:|-----------------:|
| slow0   |        -0.0030 |      0 |       16 |       -0.0038 |      -0.0179 |       0.0000 |              0 |                2 |
| slow1   |         0.0002 |      7 |        0 |        0.0002 |       0.0000 |       0.0006 |              1 |                0 |

## 6. Decision

**REJECT**. Mean private gain -0.0014 on 40 private boards; wins on 18% of them.

Structure resampling (600 structures, each 1 unit): gain -0.0015, 90% interval [-0.0038, +0.0001], P(gain > 0) = 9%, noise (1 sd) 0.0012. A true gain much smaller than about 0.0025 cannot be seen.

- Reason: mean private gain -0.0014 is not above 0
- Reason: P(gain > 0) is 9% by structure resampling (needs 90%)
- Warning: wins on only 18% of private boards (warning below 60%)

Rule: see `src/valid/config.py` (ACCEPT) and `guides/07-validation-pipeline.md`.
