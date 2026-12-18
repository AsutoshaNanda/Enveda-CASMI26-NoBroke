# Weak points of libsearch10

Base draws pooled: 6246 molecules. Weights as on the simulated boards.

- Expected score: **0.2482**
- Points lost because the answer is in the list but not at rank 1 (order): **0.0226**
- Points lost because the answer is missing (recall): **0.7292**

## Targets (largest lost points first)

- class 3 (no database): 0.520 points lost, mostly recall (more candidates); 100% missing, 0% in the list but not at rank 1
- group A (timsTOF natural products): 0.450 points lost, mostly recall (more candidates); 71% missing, 5% in the list but not at rank 1
- class 2 (database only): 0.200 points lost, mostly recall (more candidates); 100% missing, 0% in the list but not at rank 1
- group B (enveda-180): 0.180 points lost, mostly recall (more candidates); 100% missing, 0% in the list but not at rank 1
- group C (other libraries): 0.121 points lost, mostly recall (more candidates); 91% missing, 2% in the list but not at rank 1
- class 1 (library match possible): 0.032 points lost, mostly order (better ranking); 7% missing, 19% in the list but not at rank 1
- mass 250 to 500 Da: 0.533 points lost, mostly recall (more candidates); 93% missing, 2% in the list but not at rank 1
- positive mode only: 0.462 points lost, mostly recall (more candidates); 92% missing, 2% in the list but not at rank 1
- few isomers (1 to 3): 0.215 points lost, mostly recall (more candidates); 88% missing, 1% in the list but not at rank 1
- many isomers (20+ with the same formula): 0.207 points lost, mostly recall (more candidates); 95% missing, 2% in the list but not at rank 1
- both modes: 0.203 points lost, mostly recall (more candidates); 85% missing, 4% in the list but not at rank 1

## All slices

| slice                                    |   molecules |   weight_share |   score |   rank1 |   rank2_5 |   rank6_25 |   missing |   order_points |   recall_points |   lost_points |
|:-----------------------------------------|------------:|---------------:|--------:|--------:|----------:|-----------:|----------:|---------------:|----------------:|--------------:|
| mass 250 to 500 Da                       |        4542 |          0.703 |   0.061 |   0.054 |     0.015 |      0.003 |     0.928 |          0.016 |           0.517 |         0.533 |
| class 3 (no database)                    |        4091 |          0.520 |   0.000 |   0.000 |     0.000 |      0.000 |     1.000 |          0.000 |           0.520 |         0.520 |
| positive mode only                       |        4315 |          0.622 |   0.071 |   0.065 |     0.014 |      0.002 |     0.920 |          0.012 |           0.451 |         0.462 |
| group A (timsTOF natural products)       |        1250 |          0.600 |   0.260 |   0.238 |     0.048 |      0.002 |     0.712 |          0.016 |           0.434 |         0.450 |
| few isomers (1 to 3)                     |        1860 |          0.287 |   0.113 |   0.109 |     0.010 |      0.001 |     0.881 |          0.003 |           0.212 |         0.215 |
| many isomers (20+ with the same formula) |        2009 |          0.306 |   0.039 |   0.033 |     0.016 |      0.001 |     0.950 |          0.007 |           0.200 |         0.207 |
| both modes                               |        1164 |          0.271 |   0.124 |   0.110 |     0.033 |      0.006 |     0.851 |          0.009 |           0.194 |         0.203 |
| class 2 (database only)                  |        1528 |          0.200 |   0.000 |   0.000 |     0.000 |      0.000 |     1.000 |          0.000 |           0.200 |         0.200 |
| 1 spectrum only                          |        1581 |          0.221 |   0.063 |   0.056 |     0.013 |      0.003 |     0.928 |          0.004 |           0.179 |         0.183 |
| group B (enveda-180)                     |        2500 |          0.250 |   0.002 |   0.002 |     0.000 |      0.000 |     0.998 |          0.000 |           0.180 |         0.180 |
| 4 or more spectra                        |        1396 |          0.225 |   0.097 |   0.089 |     0.019 |      0.005 |     0.887 |          0.006 |           0.157 |         0.163 |
| rare adduct present                      |         904 |          0.198 |   0.113 |   0.104 |     0.021 |      0.003 |     0.872 |          0.005 |           0.150 |         0.155 |
| not timsTOF query                        |        2496 |          0.150 |   0.070 |   0.062 |     0.018 |      0.006 |     0.914 |          0.007 |           0.115 |         0.121 |
| group C (other libraries)                |        2496 |          0.150 |   0.070 |   0.062 |     0.018 |      0.006 |     0.914 |          0.007 |           0.115 |         0.121 |
| mass 500 to 800 Da                       |        1045 |          0.134 |   0.107 |   0.100 |     0.017 |      0.001 |     0.882 |          0.003 |           0.098 |         0.101 |
| mass below 250 Da                        |         429 |          0.123 |   0.184 |   0.170 |     0.033 |      0.000 |     0.797 |          0.003 |           0.089 |         0.092 |
| negative mode only                       |         767 |          0.107 |   0.073 |   0.068 |     0.010 |      0.001 |     0.920 |          0.002 |           0.085 |         0.086 |
| class 1 (library match possible)         |         627 |          0.280 |   0.805 |   0.732 |     0.167 |      0.026 |     0.075 |          0.023 |           0.009 |         0.032 |
| 10 peaks or fewer (median)               |         477 |          0.036 |   0.081 |   0.069 |     0.027 |      0.013 |     0.891 |          0.002 |           0.026 |         0.029 |
| mass above 800 Da                        |         230 |          0.039 |   0.172 |   0.161 |     0.022 |      0.000 |     0.817 |          0.001 |           0.025 |         0.026 |
