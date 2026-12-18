# Validation report: libsearch10 against libsearch3

Tier `full`. Suites: draw0, draw1, draw2, draw3, draw4, edge_noise, edge_dropout, edge_shift, edge_single, edge_neg, edge_absent2, edge_absent3. Made on 20261206-193705.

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
| draw0        |        1169 |         0.2517 |       0.0294 |        0.2012 |        0.3048 |        0.2414 |      0.0336 |   0.7741 |   0.0000 |   0.0000 |
| draw1        |        1170 |         0.2443 |       0.0360 |        0.1840 |        0.3211 |        0.2378 |      0.0307 |   0.7383 |   0.0000 |   0.0000 |
| draw2        |        1170 |         0.2518 |       0.0258 |        0.2132 |        0.3056 |        0.2458 |      0.0353 |   0.7758 |   0.0000 |   0.0000 |
| draw3        |        1170 |         0.2419 |       0.0287 |        0.2015 |        0.3153 |        0.2373 |      0.0427 |   0.7804 |   0.0000 |   0.0000 |
| draw4        |        1170 |         0.2487 |       0.0243 |        0.2006 |        0.2945 |        0.2524 |      0.0391 |   0.7526 |   0.0000 |   0.0000 |
| edge_noise   |        1169 |         0.2562 |       0.0304 |        0.2058 |        0.3091 |        0.2453 |      0.0344 |   0.7949 |   0.0000 |   0.0000 |
| edge_dropout |        1169 |         0.2535 |       0.0301 |        0.2024 |        0.3073 |        0.2431 |      0.0337 |   0.7846 |   0.0000 |   0.0000 |
| edge_shift   |        1169 |         0.2528 |       0.0309 |        0.2006 |        0.3061 |        0.2424 |      0.0340 |   0.7876 |   0.0000 |   0.0000 |
| edge_single  |        1169 |         0.2436 |       0.0286 |        0.1976 |        0.2931 |        0.2365 |      0.0388 |   0.7231 |   0.0000 |   0.0000 |
| edge_neg     |         350 |         0.2231 |       0.0393 |        0.1402 |        0.2857 |        0.2407 |      0.0558 |   0.6234 |   0.0000 |   0.0000 |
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
| rare adduct only (no [M+H]+ or [M-H]-)   |         355 |  0.0789 | 0.0789 | 0.0000 | False   |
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
| draw0        |         0.0010 |     11 |        6 |       -0.0000 |      -0.0040 |       0.0089 |              3 |                5 |
| draw1        |         0.0009 |      6 |        7 |        0.0016 |      -0.0040 |       0.0093 |              3 |                4 |
| draw2        |         0.0063 |     15 |        2 |        0.0055 |       0.0000 |       0.0156 |              5 |                3 |
| draw3        |         0.0180 |     20 |        0 |        0.0221 |       0.0000 |       0.0480 |              9 |                1 |
| draw4        |         0.0050 |     16 |        3 |        0.0067 |      -0.0140 |       0.0293 |              6 |                4 |
| edge_noise   |         0.0015 |     14 |        5 |        0.0004 |      -0.0040 |       0.0089 |              3 |                4 |
| edge_dropout |         0.0032 |     20 |        0 |        0.0017 |      -0.0017 |       0.0116 |              4 |                3 |
| edge_shift   |         0.0078 |     19 |        1 |        0.0088 |      -0.0045 |       0.0394 |              7 |                5 |
| edge_single  |         0.0200 |     20 |        0 |        0.0205 |       0.0020 |       0.0385 |              9 |                6 |
| edge_neg     |        -0.0016 |      0 |       17 |       -0.0016 |      -0.0088 |       0.0000 |              0 |                3 |
| edge_absent2 |         0.0000 |      0 |        0 |        0.0000 |       0.0000 |       0.0000 |              0 |                0 |
| edge_absent3 |         0.0000 |      0 |        0 |        0.0000 |       0.0000 |       0.0000 |              0 |                0 |

## 6. Decision

**ACCEPT**. Mean private gain +0.0062 on 100 private boards; wins on 68% of them.

Structure resampling (1170 structures, each 1 unit): gain +0.0066, 90% interval [+0.0015, +0.0131], P(gain > 0) = 100%, noise (1 sd) 0.0035. A true gain much smaller than about 0.0071 cannot be seen.


Rule: see `src/valid/config.py` (ACCEPT) and `guides/07-validation-pipeline.md`.
