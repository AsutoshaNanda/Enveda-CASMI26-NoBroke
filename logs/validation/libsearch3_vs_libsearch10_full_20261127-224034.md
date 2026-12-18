# Validation report: libsearch3 against libsearch10

Tier `full`. Suites: draw0, draw1, draw2, draw3, draw4, edge_noise, edge_dropout, edge_shift, edge_single, edge_neg, edge_absent2, edge_absent3. Made on 20261127-224034.

## 1. Leak checks

- draw0: PASS (5 checks)
- draw1: PASS (5 checks)
- draw2: PASS (5 checks)
- draw3: PASS (5 checks)
- draw4: PASS (5 checks)
- edge_noise: PASS (5 checks)
- edge_dropout: PASS (5 checks)
- edge_shift: PASS (5 checks)
- edge_single: PASS (5 checks)
- edge_neg: PASS (5 checks)
- edge_absent2: PASS (5 checks)
- edge_absent3: PASS (5 checks)

## 2. Scores of libsearch3

private = 20 simulated private boards (275 molecules); public = 20 boards of 125 molecules.

| suite        |   molecules |   private_mean |   private_sd |   private_min |   private_max |   public_mean |   public_sd |   class1 |   class2 |   class3 |
|:-------------|------------:|---------------:|-------------:|--------------:|--------------:|--------------:|------------:|---------:|---------:|---------:|
| draw0        |        1248 |         0.1773 |       0.0153 |        0.1455 |        0.1995 |        0.2018 |      0.0277 |   0.8029 |   0.0000 |   0.0000 |
| draw1        |        1250 |         0.1767 |       0.0215 |        0.1127 |        0.2091 |        0.1969 |      0.0378 |   0.8005 |   0.0000 |   0.0000 |
| draw2        |        1250 |         0.1810 |       0.0172 |        0.1553 |        0.2252 |        0.1857 |      0.0316 |   0.7686 |   0.0000 |   0.0000 |
| draw3        |        1249 |         0.1777 |       0.0218 |        0.1335 |        0.2172 |        0.1831 |      0.0305 |   0.7750 |   0.0000 |   0.0000 |
| draw4        |        1249 |         0.1738 |       0.0124 |        0.1397 |        0.1895 |        0.1798 |      0.0328 |   0.7747 |   0.0000 |   0.0000 |
| edge_noise   |        1248 |         0.1785 |       0.0149 |        0.1479 |        0.2013 |        0.2026 |      0.0281 |   0.8089 |   0.0000 |   0.0000 |
| edge_dropout |        1248 |         0.1763 |       0.0148 |        0.1461 |        0.1995 |        0.1993 |      0.0272 |   0.7982 |   0.0000 |   0.0000 |
| edge_shift   |        1248 |         0.1775 |       0.0144 |        0.1509 |        0.1998 |        0.2027 |      0.0276 |   0.7945 |   0.0000 |   0.0000 |
| edge_single  |        1248 |         0.1712 |       0.0161 |        0.1409 |        0.1965 |        0.1950 |      0.0266 |   0.7830 |   0.0000 |   0.0000 |
| edge_neg     |         378 |         0.1672 |       0.0287 |        0.1042 |        0.2111 |        0.1806 |      0.0498 |   0.7000 |   0.0000 |   0.0000 |
| edge_absent2 |        1248 |         0.0000 |       0.0000 |        0.0000 |        0.0000 |        0.0000 |      0.0000 | nan      |   0.0000 | nan      |
| edge_absent3 |        1248 |         0.0000 |       0.0000 |        0.0000 |        0.0000 |        0.0000 |      0.0000 | nan      | nan      |   0.0000 |

## 3. Class-mix test (the true mix of the hidden test is not known)

| class mix            |   expected score |
|:---------------------|-----------------:|
| guess_28_20_52       |           0.2299 |
| more_class1_45_25_30 |           0.3695 |
| more_class3_15_20_65 |           0.1232 |
| equal_33_33_33       |           0.2737 |

## 4. Slices (base draws pooled, 6246 molecules)

| slice                                    |   molecules |   score |   base |    gain | small   |
|:-----------------------------------------|------------:|--------:|-------:|--------:|:--------|
| class 1 (library match possible)         |         627 |  0.7833 | 0.8053 | -0.0220 | False   |
| class 2 (database only)                  |        1528 |  0.0000 | 0.0000 |  0.0000 | False   |
| class 3 (no database)                    |        4091 |  0.0000 | 0.0000 |  0.0000 | False   |
| group A (timsTOF natural products)       |        1250 |  0.2541 | 0.2602 | -0.0061 | False   |
| group B (enveda-180)                     |        2500 |  0.0016 | 0.0020 | -0.0004 | False   |
| group C (other libraries)                |        2496 |  0.0679 | 0.0700 | -0.0021 | False   |
| 1 spectrum only                          |        1581 |  0.0566 | 0.0627 | -0.0061 | False   |
| 4 or more spectra                        |        1396 |  0.0948 | 0.0968 | -0.0020 | False   |
| positive mode only                       |        4315 |  0.0677 | 0.0706 | -0.0029 | False   |
| negative mode only                       |         767 |  0.0719 | 0.0726 | -0.0007 | False   |
| both modes                               |        1164 |  0.1236 | 0.1242 | -0.0006 | False   |
| rare adduct present                      |         904 |  0.1135 | 0.1135 |  0.0000 | False   |
| mass below 250 Da                        |         429 |  0.1854 | 0.1838 |  0.0016 | False   |
| mass 250 to 500 Da                       |        4542 |  0.0587 | 0.0606 | -0.0019 | False   |
| mass 500 to 800 Da                       |        1045 |  0.1038 | 0.1065 | -0.0027 | False   |
| mass above 800 Da                        |         230 |  0.1587 | 0.1717 | -0.0130 | False   |
| 10 peaks or fewer (median)               |         477 |  0.0739 | 0.0806 | -0.0067 | False   |
| many isomers (20+ with the same formula) |        2009 |  0.0387 | 0.0395 | -0.0008 | False   |
| few isomers (1 to 3)                     |        1860 |  0.1105 | 0.1135 | -0.0030 | False   |
| not timsTOF query                        |        2496 |  0.0679 | 0.0700 | -0.0021 | False   |

## 5. Paired test: libsearch3 against libsearch10

| suite        |   private_gain |   wins |   losses |   public_gain |   public_min |   public_max |   molecules_up |   molecules_down |
|:-------------|---------------:|-------:|---------:|--------------:|-------------:|-------------:|---------------:|-----------------:|
| draw0        |        -0.0023 |      5 |       13 |       -0.0022 |      -0.0200 |       0.0072 |              6 |                5 |
| draw1        |        -0.0003 |      8 |       12 |       -0.0005 |      -0.0160 |       0.0100 |              6 |                5 |
| draw2        |        -0.0082 |      0 |       20 |       -0.0104 |      -0.0276 |       0.0044 |              6 |                8 |
| draw3        |        -0.0064 |      0 |       20 |       -0.0089 |      -0.0200 |       0.0018 |              7 |                6 |
| draw4        |        -0.0063 |      1 |       19 |       -0.0092 |      -0.0229 |       0.0063 |              4 |                8 |
| edge_noise   |        -0.0023 |      5 |       13 |       -0.0021 |      -0.0200 |       0.0074 |              6 |                5 |
| edge_dropout |        -0.0029 |      6 |       14 |       -0.0027 |      -0.0200 |       0.0075 |              5 |                4 |
| edge_shift   |        -0.0062 |      1 |       19 |       -0.0062 |      -0.0227 |       0.0053 |              4 |               10 |
| edge_single  |        -0.0021 |      8 |       12 |        0.0001 |      -0.0234 |       0.0098 |              7 |                6 |
| edge_neg     |        -0.0036 |      5 |       14 |       -0.0030 |      -0.0290 |       0.0102 |              2 |                2 |
| edge_absent2 |         0.0000 |      0 |        0 |        0.0000 |       0.0000 |       0.0000 |              0 |                0 |
| edge_absent3 |         0.0000 |      0 |        0 |        0.0000 |       0.0000 |       0.0000 |              0 |                0 |

## 6. Decision

**REJECT**. Mean private gain -0.0047 on 100 private boards; wins on 14% of them.

- Reason: mean private gain -0.0047 is not above 0
- Reason: wins on 14% of private boards (needs 75%)
- Reason: class 1 loses -0.0220
- Warning: slice 'class 1 (library match possible)' (627 molecules) loses -0.0220

Rule: see `src/valid/config.py` (ACCEPT) and `guides/07-validation-pipeline.md`.
