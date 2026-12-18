# Validation report: libsearch3 against libsearch10

Tier `full`. Suites: draw0, draw1, draw2, draw3, draw4, edge_noise, edge_dropout, edge_shift, edge_single, edge_neg, edge_absent2, edge_absent3. Made on 20261202-201626.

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

## 2. Scores of libsearch3

private = 20 simulated private boards (275 molecules); public = 20 boards of 125 molecules.

| suite        |   molecules |   private_mean |   private_sd |   private_min |   private_max |   public_mean |   public_sd |   class1 |   class2 |   class3 |
|:-------------|------------:|---------------:|-------------:|--------------:|--------------:|--------------:|------------:|---------:|---------:|---------:|
| draw0        |        1169 |         0.2507 |       0.0297 |        0.2012 |        0.3048 |        0.2414 |      0.0331 |   0.7677 |   0.0000 |   0.0000 |
| draw1        |        1170 |         0.2435 |       0.0362 |        0.1843 |        0.3211 |        0.2362 |      0.0306 |   0.7263 |   0.0000 |   0.0000 |
| draw2        |        1170 |         0.2455 |       0.0250 |        0.2105 |        0.3074 |        0.2403 |      0.0341 |   0.7574 |   0.0000 |   0.0000 |
| draw3        |        1170 |         0.2239 |       0.0290 |        0.1757 |        0.2882 |        0.2153 |      0.0374 |   0.7283 |   0.0000 |   0.0000 |
| draw4        |        1170 |         0.2438 |       0.0241 |        0.1964 |        0.2939 |        0.2457 |      0.0414 |   0.7225 |   0.0000 |   0.0000 |
| edge_noise   |        1169 |         0.2546 |       0.0301 |        0.2061 |        0.3073 |        0.2449 |      0.0341 |   0.7848 |   0.0000 |   0.0000 |
| edge_dropout |        1169 |         0.2503 |       0.0297 |        0.2012 |        0.3042 |        0.2414 |      0.0333 |   0.7677 |   0.0000 |   0.0000 |
| edge_shift   |        1169 |         0.2450 |       0.0268 |        0.1997 |        0.2921 |        0.2336 |      0.0333 |   0.7505 |   0.0000 |   0.0000 |
| edge_single  |        1169 |         0.2236 |       0.0229 |        0.1882 |        0.2655 |        0.2160 |      0.0367 |   0.6705 |   0.0000 |   0.0000 |
| edge_neg     |         350 |         0.2246 |       0.0389 |        0.1417 |        0.2857 |        0.2423 |      0.0557 |   0.6387 |   0.0000 |   0.0000 |
| edge_absent2 |        1169 |         0.0000 |       0.0000 |        0.0000 |        0.0000 |        0.0000 |      0.0000 | nan      |   0.0000 | nan      |
| edge_absent3 |        1169 |         0.0000 |       0.0000 |        0.0000 |        0.0000 |        0.0000 |      0.0000 | nan      | nan      |   0.0000 |

## 3. Class-mix test (the true mix of the hidden test is not known)

| class mix            |   expected score |
|:---------------------|-----------------:|
| guess_28_20_52       |           0.2103 |
| more_class1_45_25_30 |           0.3380 |
| more_class3_15_20_65 |           0.1127 |
| equal_33_33_33       |           0.2504 |

## 4. Slices (base draws pooled, 5849 molecules)

| slice                                    |   molecules |   score |   base |    gain | small   |
|:-----------------------------------------|------------:|--------:|-------:|--------:|:--------|
| class 1 (library match possible)         |         500 |  0.7403 | 0.7639 | -0.0236 | False   |
| class 2 (database only)                  |        1486 |  0.0000 | 0.0000 |  0.0000 | False   |
| class 3 (no database)                    |        3863 |  0.0000 | 0.0000 |  0.0000 | False   |
| group A (timsTOF natural products)       |         850 |  0.2393 | 0.2454 | -0.0061 | False   |
| group B (enveda-180)                     |        2500 |  0.0021 | 0.0031 | -0.0010 | False   |
| group C (other libraries)                |        2499 |  0.0646 | 0.0663 | -0.0017 | False   |
| 1 spectrum only                          |        1472 |  0.0611 | 0.0641 | -0.0030 | False   |
| 4 or more spectra                        |        1351 |  0.0735 | 0.0763 | -0.0028 | False   |
| positive mode only                       |        4068 |  0.0545 | 0.0566 | -0.0021 | False   |
| negative mode only                       |         742 |  0.0588 | 0.0600 | -0.0012 | False   |
| both modes                               |        1039 |  0.1009 | 0.1033 | -0.0024 | False   |
| rare adduct present                      |         831 |  0.0926 | 0.0974 | -0.0048 | False   |
| rare adduct only (no [M+H]+ or [M-H]-)   |         355 |  0.0789 | 0.0789 |  0.0000 | False   |
| mass below 250 Da                        |         335 |  0.1072 | 0.1092 | -0.0020 | False   |
| mass 250 to 500 Da                       |        4295 |  0.0478 | 0.0496 | -0.0018 | False   |
| mass 500 to 800 Da                       |         999 |  0.0968 | 0.0981 | -0.0013 | False   |
| mass above 800 Da                        |         220 |  0.1466 | 0.1561 | -0.0095 | False   |
| 10 peaks or fewer (median)               |         463 |  0.0538 | 0.0574 | -0.0036 | False   |
| many isomers (20+ with the same formula) |        1920 |  0.0221 | 0.0244 | -0.0023 | False   |
| few isomers (1 to 3)                     |        1739 |  0.0911 | 0.0951 | -0.0040 | False   |
| not timsTOF query                        |        2499 |  0.0646 | 0.0663 | -0.0017 | False   |

## 5. Paired test: libsearch3 against libsearch10

| suite        |   private_gain |   wins |   losses |   public_gain |   public_min |   public_max |   molecules_up |   molecules_down |
|:-------------|---------------:|-------:|---------:|--------------:|-------------:|-------------:|---------------:|-----------------:|
| draw0        |        -0.0010 |      6 |       11 |        0.0000 |      -0.0089 |       0.0040 |              5 |                3 |
| draw1        |        -0.0009 |      7 |        6 |       -0.0016 |      -0.0093 |       0.0040 |              4 |                3 |
| draw2        |        -0.0063 |      2 |       15 |       -0.0055 |      -0.0156 |       0.0000 |              3 |                5 |
| draw3        |        -0.0180 |      0 |       20 |       -0.0221 |      -0.0480 |       0.0000 |              1 |                9 |
| draw4        |        -0.0050 |      3 |       16 |       -0.0067 |      -0.0293 |       0.0140 |              4 |                6 |
| edge_noise   |        -0.0015 |      5 |       14 |       -0.0004 |      -0.0089 |       0.0040 |              4 |                3 |
| edge_dropout |        -0.0032 |      0 |       20 |       -0.0017 |      -0.0116 |       0.0017 |              3 |                4 |
| edge_shift   |        -0.0078 |      1 |       19 |       -0.0088 |      -0.0394 |       0.0045 |              5 |                7 |
| edge_single  |        -0.0200 |      0 |       20 |       -0.0205 |      -0.0385 |      -0.0020 |              6 |                9 |
| edge_neg     |         0.0016 |     17 |        0 |        0.0016 |       0.0000 |       0.0088 |              3 |                0 |
| edge_absent2 |         0.0000 |      0 |        0 |        0.0000 |       0.0000 |       0.0000 |              0 |                0 |
| edge_absent3 |         0.0000 |      0 |        0 |        0.0000 |       0.0000 |       0.0000 |              0 |                0 |

## 6. Decision

**REJECT**. Mean private gain -0.0062 on 100 private boards; wins on 18% of them.

Structure resampling (1170 structures, each 1 unit): gain -0.0066, 90% interval [-0.0131, -0.0015], P(gain > 0) = 0%, noise (1 sd) 0.0035. A true gain much smaller than about 0.0071 cannot be seen.

- Reason: mean private gain -0.0062 is not above 0
- Reason: P(gain > 0) is 0% by structure resampling (needs 90%)
- Reason: class 1 loses -0.0236
- Reason: edge suite edge_single loses -0.0200
- Warning: wins on only 18% of private boards (warning below 60%)
- Warning: slice 'class 1 (library match possible)' (500 molecules) loses -0.0236

Rule: see `src/valid/config.py` (ACCEPT) and `guides/07-validation-pipeline.md`.
