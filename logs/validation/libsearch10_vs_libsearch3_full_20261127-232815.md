# Validation report: libsearch10 against libsearch3

Tier `full`. Suites: draw0, draw1, draw2, draw3, draw4, edge_noise, edge_dropout, edge_shift, edge_single, edge_neg, edge_absent2, edge_absent3. Made on 20261127-232815.

## 1. Leak checks

- draw0: PASS (6 checks)
- draw1: PASS (6 checks)
- draw2: PASS (6 checks)
- draw3: PASS (6 checks)
- draw4: PASS (6 checks)
- edge_noise: PASS (6 checks)
- edge_dropout: PASS (6 checks)
- edge_shift: PASS (6 checks)
- edge_single: PASS (6 checks)
- edge_neg: PASS (6 checks)
- edge_absent2: PASS (6 checks)
- edge_absent3: PASS (6 checks)

## 2. Scores of libsearch10

private = 20 simulated private boards (275 molecules); public = 20 boards of 125 molecules.

| suite        |   molecules |   private_mean |   private_sd |   private_min |   private_max |   public_mean |   public_sd |   class1 |   class2 |   class3 |
|:-------------|------------:|---------------:|-------------:|--------------:|--------------:|--------------:|------------:|---------:|---------:|---------:|
| draw0        |        1169 |         0.1659 |       0.0173 |        0.1289 |        0.2006 |        0.1897 |      0.0221 |   0.7741 |   0.0000 |   0.0000 |
| draw1        |        1170 |         0.1603 |       0.0102 |        0.1323 |        0.1741 |        0.1942 |      0.0197 |   0.7383 |   0.0000 |   0.0000 |
| draw2        |        1170 |         0.1744 |       0.0134 |        0.1515 |        0.1913 |        0.1857 |      0.0357 |   0.7758 |   0.0000 |   0.0000 |
| draw3        |        1170 |         0.1651 |       0.0115 |        0.1417 |        0.1977 |        0.1841 |      0.0267 |   0.7804 |   0.0000 |   0.0000 |
| draw4        |        1170 |         0.1494 |       0.0106 |        0.1287 |        0.1667 |        0.1824 |      0.0234 |   0.7526 |   0.0000 |   0.0000 |
| edge_noise   |        1169 |         0.1690 |       0.0172 |        0.1345 |        0.2030 |        0.1941 |      0.0227 |   0.7949 |   0.0000 |   0.0000 |
| edge_dropout |        1169 |         0.1673 |       0.0173 |        0.1308 |        0.2012 |        0.1915 |      0.0224 |   0.7846 |   0.0000 |   0.0000 |
| edge_shift   |        1169 |         0.1671 |       0.0172 |        0.1307 |        0.2023 |        0.1924 |      0.0220 |   0.7876 |   0.0000 |   0.0000 |
| edge_single  |        1169 |         0.1579 |       0.0155 |        0.1249 |        0.1910 |        0.1778 |      0.0207 |   0.7231 |   0.0000 |   0.0000 |
| edge_neg     |         350 |         0.1542 |       0.0239 |        0.1083 |        0.1914 |        0.1763 |      0.0422 |   0.6234 |   0.0000 |   0.0000 |
| edge_absent2 |        1169 |         0.0000 |       0.0000 |        0.0000 |        0.0000 |        0.0000 |      0.0000 | nan      |   0.0000 | nan      |
| edge_absent3 |        1169 |         0.0000 |       0.0000 |        0.0000 |        0.0000 |        0.0000 |      0.0000 | nan      | nan      |   0.0000 |

## 3. Class-mix test (the true mix of the hidden test is not known)

| class mix            |   expected score |
|:---------------------|-----------------:|
| guess_28_20_52       |           0.2307 |
| more_class1_45_25_30 |           0.3708 |
| more_class3_15_20_65 |           0.1236 |
| equal_33_33_33       |           0.2747 |

## 4. Slices (base draws pooled, 5849 molecules)

| slice                                    |   molecules |   score |   base |   gain | small   |
|:-----------------------------------------|------------:|--------:|-------:|-------:|:--------|
| class 1 (library match possible)         |         500 |  0.7639 | 0.7403 | 0.0236 | False   |
| class 2 (database only)                  |        1486 |  0.0000 | 0.0000 | 0.0000 | False   |
| class 3 (no database)                    |        3863 |  0.0000 | 0.0000 | 0.0000 | False   |
| group A (timsTOF natural products)       |         850 |  0.2454 | 0.2393 | 0.0061 | False   |
| group B (enveda-180)                     |        2500 |  0.0031 | 0.0021 | 0.0010 | False   |
| group C (other libraries)                |        2499 |  0.0663 | 0.0646 | 0.0017 | False   |
| 1 spectrum only                          |        1472 |  0.0641 | 0.0611 | 0.0030 | False   |
| 4 or more spectra                        |        1351 |  0.0763 | 0.0735 | 0.0028 | False   |
| positive mode only                       |        4068 |  0.0566 | 0.0545 | 0.0021 | False   |
| negative mode only                       |         742 |  0.0600 | 0.0588 | 0.0012 | False   |
| both modes                               |        1039 |  0.1033 | 0.1009 | 0.0024 | False   |
| rare adduct present                      |         831 |  0.0974 | 0.0926 | 0.0048 | False   |
| mass below 250 Da                        |         335 |  0.1092 | 0.1072 | 0.0020 | False   |
| mass 250 to 500 Da                       |        4295 |  0.0496 | 0.0478 | 0.0018 | False   |
| mass 500 to 800 Da                       |         999 |  0.0981 | 0.0968 | 0.0013 | False   |
| mass above 800 Da                        |         220 |  0.1561 | 0.1466 | 0.0095 | False   |
| 10 peaks or fewer (median)               |         463 |  0.0574 | 0.0538 | 0.0036 | False   |
| many isomers (20+ with the same formula) |        1920 |  0.0244 | 0.0221 | 0.0023 | False   |
| few isomers (1 to 3)                     |        1739 |  0.0951 | 0.0911 | 0.0040 | False   |
| not timsTOF query                        |        2499 |  0.0663 | 0.0646 | 0.0017 | False   |

## 5. Paired test: libsearch10 against libsearch3

| suite        |   private_gain |   wins |   losses |   public_gain |   public_min |   public_max |   molecules_up |   molecules_down |
|:-------------|---------------:|-------:|---------:|--------------:|-------------:|-------------:|---------------:|-----------------:|
| draw0        |         0.0031 |     18 |        1 |        0.0070 |      -0.0011 |       0.0160 |              3 |                5 |
| draw1        |         0.0004 |      7 |       11 |        0.0004 |      -0.0040 |       0.0073 |              3 |                4 |
| draw2        |         0.0051 |     19 |        1 |        0.0060 |      -0.0017 |       0.0140 |              5 |                3 |
| draw3        |         0.0142 |     20 |        0 |        0.0201 |       0.0089 |       0.0320 |              9 |                1 |
| draw4        |         0.0040 |     18 |        2 |        0.0038 |      -0.0040 |       0.0113 |              6 |                4 |
| edge_noise   |         0.0034 |     20 |        0 |        0.0076 |      -0.0000 |       0.0169 |              3 |                4 |
| edge_dropout |         0.0045 |     20 |        0 |        0.0089 |       0.0029 |       0.0183 |              4 |                3 |
| edge_shift   |         0.0065 |     20 |        0 |        0.0063 |      -0.0030 |       0.0209 |              7 |                5 |
| edge_single  |         0.0142 |     20 |        0 |        0.0159 |       0.0043 |       0.0263 |              9 |                6 |
| edge_neg     |        -0.0022 |      0 |       20 |       -0.0026 |      -0.0093 |       0.0000 |              0 |                3 |
| edge_absent2 |         0.0000 |      0 |        0 |        0.0000 |       0.0000 |       0.0000 |              0 |                0 |
| edge_absent3 |         0.0000 |      0 |        0 |        0.0000 |       0.0000 |       0.0000 |              0 |                0 |

## 6. Decision

**ACCEPT**. Mean private gain +0.0054 on 100 private boards; wins on 82% of them.

Structure resampling (1170 structures, each 1 unit): gain +0.0204, 90% interval [+0.0019, +0.0497], P(gain > 0) = 100%, noise (1 sd) 0.0151. A true gain much smaller than about 0.0301 cannot be seen.


Rule: see `src/valid/config.py` (ACCEPT) and `guides/07-validation-pipeline.md`.
