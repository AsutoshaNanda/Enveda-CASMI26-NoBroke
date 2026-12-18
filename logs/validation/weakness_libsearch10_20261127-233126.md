# Weak points of libsearch10

Base draws pooled: 5849 molecules. Weights as on the simulated boards.

- Expected score: **0.2488**
- Points lost because the answer is in the list but not at rank 1 (order): **0.0235**
- Points lost because the answer is missing (recall): **0.7277**

## Targets (largest lost points first)

- class 3 (no database): 0.520 points lost, mostly recall (more candidates); 100% missing, 0% in the list but not at rank 1
- group A (timsTOF natural products): 0.370 points lost, mostly recall (more candidates); 73% missing, 3% in the list but not at rank 1
- group B (enveda-180): 0.248 points lost, mostly recall (more candidates); 100% missing, 0% in the list but not at rank 1
- class 2 (database only): 0.200 points lost, mostly recall (more candidates); 100% missing, 0% in the list but not at rank 1
- group C (other libraries): 0.132 points lost, mostly recall (more candidates); 92% missing, 2% in the list but not at rank 1
- class 1 (library match possible): 0.031 points lost, mostly order (better ranking); 13% missing, 18% in the list but not at rank 1
- mass 250 to 500 Da: 0.552 points lost, mostly recall (more candidates); 94% missing, 1% in the list but not at rank 1
- positive mode only: 0.472 points lost, mostly recall (more candidates); 94% missing, 1% in the list but not at rank 1
- many isomers (20+ with the same formula): 0.231 points lost, mostly recall (more candidates); 97% missing, 1% in the list but not at rank 1
- few isomers (1 to 3): 0.210 points lost, mostly recall (more candidates); 90% missing, 1% in the list but not at rank 1
- both modes: 0.188 points lost, mostly recall (more candidates); 87% missing, 3% in the list but not at rank 1

## All slices

| slice                                    |   molecules |   weight_share |   score |   rank1 |   rank2_5 |   rank6_25 |   missing |   order_points |   recall_points |   lost_points |
|:-----------------------------------------|------------:|---------------:|--------:|--------:|----------:|-----------:|----------:|---------------:|----------------:|--------------:|
| mass 250 to 500 Da                       |        4295 |          0.704 |   0.050 |   0.045 |     0.010 |      0.003 |     0.942 |          0.017 |           0.536 |         0.552 |
| class 3 (no database)                    |        3863 |          0.520 |   0.000 |   0.000 |     0.000 |      0.000 |     1.000 |          0.000 |           0.520 |         0.520 |
| positive mode only                       |        4068 |          0.617 |   0.057 |   0.053 |     0.008 |      0.002 |     0.937 |          0.012 |           0.461 |         0.472 |
| group A (timsTOF natural products)       |         850 |          0.600 |   0.245 |   0.232 |     0.032 |      0.002 |     0.734 |          0.019 |           0.351 |         0.370 |
| group B (enveda-180)                     |        2500 |          0.250 |   0.003 |   0.002 |     0.002 |      0.000 |     0.996 |          0.001 |           0.248 |         0.248 |
| many isomers (20+ with the same formula) |        1920 |          0.267 |   0.024 |   0.022 |     0.006 |      0.001 |     0.971 |          0.007 |           0.224 |         0.231 |
| few isomers (1 to 3)                     |        1739 |          0.305 |   0.095 |   0.091 |     0.009 |      0.000 |     0.901 |          0.003 |           0.206 |         0.210 |
| class 2 (database only)                  |        1486 |          0.200 |   0.000 |   0.000 |     0.000 |      0.000 |     1.000 |          0.000 |           0.200 |         0.200 |
| both modes                               |        1039 |          0.262 |   0.103 |   0.091 |     0.026 |      0.008 |     0.875 |          0.010 |           0.178 |         0.188 |
| 1 spectrum only                          |        1472 |          0.240 |   0.064 |   0.060 |     0.010 |      0.002 |     0.929 |          0.005 |           0.170 |         0.176 |
| 4 or more spectra                        |        1351 |          0.232 |   0.076 |   0.068 |     0.017 |      0.005 |     0.910 |          0.007 |           0.167 |         0.174 |
| rare adduct present                      |         831 |          0.219 |   0.097 |   0.093 |     0.010 |      0.001 |     0.897 |          0.003 |           0.149 |         0.151 |
| not timsTOF query                        |        2499 |          0.150 |   0.066 |   0.058 |     0.016 |      0.006 |     0.920 |          0.004 |           0.129 |         0.132 |
| group C (other libraries)                |        2499 |          0.150 |   0.066 |   0.058 |     0.016 |      0.006 |     0.920 |          0.004 |           0.129 |         0.132 |
| mass 500 to 800 Da                       |         999 |          0.144 |   0.098 |   0.092 |     0.014 |      0.000 |     0.894 |          0.003 |           0.093 |         0.096 |
| negative mode only                       |         742 |          0.121 |   0.060 |   0.054 |     0.015 |      0.000 |     0.931 |          0.001 |           0.089 |         0.091 |
| mass below 250 Da                        |         335 |          0.104 |   0.109 |   0.101 |     0.015 |      0.012 |     0.872 |          0.002 |           0.073 |         0.074 |
| class 1 (library match possible)         |         500 |          0.280 |   0.764 |   0.698 |     0.142 |      0.034 |     0.126 |          0.023 |           0.008 |         0.031 |
| mass above 800 Da                        |         220 |          0.048 |   0.156 |   0.141 |     0.032 |      0.000 |     0.827 |          0.002 |           0.027 |         0.029 |
| 10 peaks or fewer (median)               |         463 |          0.031 |   0.057 |   0.043 |     0.028 |      0.004 |     0.924 |          0.001 |           0.027 |         0.028 |
