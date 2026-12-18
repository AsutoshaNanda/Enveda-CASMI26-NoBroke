# Validation report: libsearch3 against libsearch10

Tier `quick`. Suites: draw0, edge_shift, edge_absent2. Made on 20261127-232932.

## 1. Leak checks

- draw0: PASS (6 checks)
- edge_shift: PASS (6 checks)
- edge_absent2: PASS (6 checks)

## 2. Scores of libsearch3

private = 20 simulated private boards (275 molecules); public = 20 boards of 125 molecules.

| suite        |   molecules |   private_mean |   private_sd |   private_min |   private_max |   public_mean |   public_sd |   class1 |   class2 |   class3 |
|:-------------|------------:|---------------:|-------------:|--------------:|--------------:|--------------:|------------:|---------:|---------:|---------:|
| draw0        |        1169 |         0.1915 |       0.0302 |        0.1529 |        0.2673 |        0.1886 |      0.0360 |   0.7677 |   0.0000 |   0.0000 |
| edge_shift   |        1169 |         0.2233 |       0.0323 |        0.1709 |        0.3182 |        0.2103 |      0.0382 |   0.7505 |   0.0000 |   0.0000 |
| edge_absent2 |        1169 |         0.0000 |       0.0000 |        0.0000 |        0.0000 |        0.0000 |      0.0000 | nan      |   0.0000 | nan      |

## 3. Class-mix test (the true mix of the hidden test is not known)

| class mix            |   expected score |
|:---------------------|-----------------:|
| guess_28_20_52       |           0.1952 |
| more_class1_45_25_30 |           0.3137 |
| more_class3_15_20_65 |           0.1046 |
| equal_33_33_33       |           0.2323 |

## 4. Slices (base draws pooled, 1169 molecules)

| slice                                    |   molecules |   score |   base |    gain | small   |
|:-----------------------------------------|------------:|--------:|-------:|--------:|:--------|
| class 1 (library match possible)         |          97 |  0.7677 | 0.7741 | -0.0064 | False   |
| class 2 (database only)                  |         300 |  0.0000 | 0.0000 |  0.0000 | False   |
| class 3 (no database)                    |         772 |  0.0000 | 0.0000 |  0.0000 | False   |
| group A (timsTOF natural products)       |         170 |  0.2525 | 0.2531 | -0.0006 | False   |
| group B (enveda-180)                     |         500 |  0.0007 | 0.0027 | -0.0020 | False   |
| group C (other libraries)                |         499 |  0.0626 | 0.0616 |  0.0010 | False   |
| 1 spectrum only                          |         282 |  0.0632 | 0.0615 |  0.0017 | False   |
| 4 or more spectra                        |         280 |  0.0755 | 0.0788 | -0.0033 | False   |
| positive mode only                       |         819 |  0.0595 | 0.0602 | -0.0007 | False   |
| negative mode only                       |         152 |  0.0515 | 0.0515 |  0.0000 | False   |
| both modes                               |         198 |  0.0904 | 0.0906 | -0.0002 | False   |
| rare adduct present                      |         168 |  0.1012 | 0.1071 | -0.0059 | False   |
| mass below 250 Da                        |          67 |  0.1713 | 0.1713 |  0.0000 | False   |
| mass 250 to 500 Da                       |         859 |  0.0392 | 0.0393 | -0.0001 | False   |
| mass 500 to 800 Da                       |         199 |  0.1072 | 0.1097 | -0.0025 | False   |
| mass above 800 Da                        |          44 |  0.1818 | 0.1818 |  0.0000 | False   |
| 10 peaks or fewer (median)               |          94 |  0.0904 | 0.0813 |  0.0091 | False   |
| many isomers (20+ with the same formula) |         384 |  0.0212 | 0.0240 | -0.0028 | False   |
| few isomers (1 to 3)                     |         347 |  0.0910 | 0.0922 | -0.0012 | False   |
| not timsTOF query                        |         499 |  0.0626 | 0.0616 |  0.0010 | False   |

## 5. Paired test: libsearch3 against libsearch10

| suite        |   private_gain |   wins |   losses |   public_gain |   public_min |   public_max |   molecules_up |   molecules_down |
|:-------------|---------------:|-------:|---------:|--------------:|-------------:|-------------:|---------------:|-----------------:|
| draw0        |        -0.0373 |      0 |       20 |       -0.0301 |      -0.0600 |      -0.0080 |              5 |                3 |
| edge_shift   |        -0.0071 |      1 |       19 |       -0.0099 |      -0.0369 |       0.0040 |              5 |                7 |
| edge_absent2 |         0.0000 |      0 |        0 |        0.0000 |       0.0000 |       0.0000 |              0 |                0 |

## 6. Decision

**REJECT**. Mean private gain -0.0373 on 20 private boards; wins on 0% of them.

Structure resampling (1169 structures, each 1 unit): gain -0.0350, 90% interval [-0.0971, +0.0014], P(gain > 0) = 20%, noise (1 sd) 0.0323. A true gain much smaller than about 0.0645 cannot be seen.

- Reason: mean private gain -0.0373 is not above 0
- Reason: wins on 0% of private boards (needs 75%)
- Reason: P(gain > 0) is 20% by structure resampling (needs 90%)

Rule: see `src/valid/config.py` (ACCEPT) and `guides/07-validation-pipeline.md`.
