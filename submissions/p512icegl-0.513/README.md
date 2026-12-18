# p512icegl: our best solution (public score 0.513)

Team NoBroke (itsasup). Competition: enveda-CASMI26-molecule-id-mass-spectra. Folder made on 1 Dec 2026.

## 1. Result

| Item | Value | Source |
|---|---|---|
| Public score | **0.513** | Kaggle submission 59198798, sent 1 Dec 2026 09:11 UTC |
| Public rank | 436 of 6,438 (bronze zone) | Public board download, 1 Dec 2026 16:23 UTC |
| Score before this change | 0.512 (the unchanged public p512 copy) | Kaggle submission 59167744 |
| Practice gain against p512 | +0.0062, wins 20 of 20 boards, P(gain > 0) 97% | `evidence/p512icegl_vs_p512_clean_20261201-191612.md` |
| Practice level (class 2, clean0) | 0.604 on the simulated private boards | the same report |
| Time from submit to score | about 7 hours | Kaggle submission list |

The private score is not known until the end of the competition.

## 2. What the solution is

The solution is the public 0.512 notebook plus 1 re-rank cell.

1. **Base:** `ishankarnick/casmi26-lb-0-512-parent-spectrum-evidence` (public 0.512). It finds candidate molecules for each spectrum and ranks them.
2. **Added cell (ICE/GL):** the isomer re-rank from the public notebook `kozykappa/casmi26-0-514-exp355-ice-gl-guarded-h1n1` (cell 29, unchanged). An isomer is a molecule with the same formula. The cell predicts a spectrum for each isomer in the top 25 with 2 models (0.5 ICEBERG + 0.5 GLACIER). Then it moves the isomer whose predicted spectrum matches best.

Nobody showed these 2 parts together before. Our practice test proved the gain before we submitted.

Layer order in the notebook: public0466, stages 5 and 6, n1c, n1c_dl1, dualsync, apex_extlib, p5tail, fr325, aprior, uniq, npx, npf, e180x, VT (cell 30), ICE/GL (cell 31).

## 3. Files

| Folder | What it holds |
|---|---|
| `notebook/` | The **exact submitted code** and its Kaggle settings. On 1 Dec, its 32 code cells and its 18 inputs matched the Kaggle copy. |
| `source/` | The same pipeline, as we edit it (`itsasup/p512icegl-source`). |
| `kaggle_run_output/` | The output and logs of the Kaggle run on the **visible placeholder test**. This `submission.csv` is NOT the hidden-test answer. Kaggle does not give the hidden-test output. |
| `evidence/` | The practice reports, the score of each layer, the weak-point report, and the list of all inputs with licences and risks (`inputs-origin-list.csv`). |
| `SHA256SUMS.txt` | A fingerprint of each file. Use it to check that no file changed. |

## 4. How to run it again on Kaggle

You need the Kaggle command-line tool and access to the 18 public inputs in `notebook/kernel-metadata.json`.

1. Push the notebook: `kaggle kernels push -p notebook`
2. Wait until the run ends with the status COMPLETE.
3. Submit it: `kaggle competitions submit -c enveda-CASMI26-molecule-id-mass-spectra -k itsasup/casmi-baseline-p512icegl -v VERSION -f submission.csv -m "MESSAGE"`

Settings: T4 GPU, internet off, the pinned software image in `kernel-metadata.json`.

## 5. Known risks

| Risk | Status on 1 Dec 2026 |
|---|---|
| VT inputs (`casmi26-vt0`, `casmi26-vtlp`, `casmi26-vtpid`): rule and licence risk | The VT layer loses 0.003 on practice (class 2) but it gained on the public board. This is a conflict (lesson L36). Q14, the same pipeline without VT, is under test. |
| 9 inputs with a rule or licence risk | You accepted them on 1 Dec, with this condition: keep an input only if a test shows a gain. See `evidence/inputs-origin-list.csv`. |
| The public board uses only about 125 molecules | A change of 0.001 is small. The private board can rank teams differently. |

## 6. Warnings

- Do not share this folder with a different Kaggle team. The rules do not allow private code sharing outside the team.
- Do not put this folder in a public place before the team merge deadline (7 Dec 2026) and the rule check.
- Do not add the competition data (CC BY-NC 4.0) or the private practice pack to this folder. This folder holds neither of them.
- Do not use the Enveda-180 release in a submission (lesson L28).
