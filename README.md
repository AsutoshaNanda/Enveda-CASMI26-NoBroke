# Enveda CASMI 2026: find a molecule from its mass spectrum (team NoBroke)

This repo holds our work for the Kaggle competition [Enveda CASMI 2026 - Molecule ID From Mass Spectra](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra). The competition ended on 14 Dec 2026.

**Final result:** private score 0.372, rank 880 of 7,275 (top 12.1%), no medal. Public score 0.532.

Read [`final.md`](final.md) first. It explains the whole project in plain English.

## Folders

| Folder | Contents |
|---|---|
| `src/` | Code: metric keys, practice tests and scoring (`src/valid/`), Kaggle test harness (`src/kaggle_harness/`), GLACIER training (`src/m0/`), our isomer scorer (`src/scorer/`), ICEBERG tests (`src/iceberg_ft/`), final-week tools (`src/tools/`) |
| `notebooks/` | Our Kaggle notebooks: submission files (`casmi-baseline-*`, `casmi-p531-*`, `casmi-p532-n12`), their sources (`p5*`), and GLACIER training (`m0-*`) |
| `guides/` | Plans and method guides |
| `logs/` | Practice test reports and training logs |
| `submissions/` | Our 0.513 solution with its practice proof |

**To learn from this project**, read these 3 files after `final.md`:

- [`logs/lessons.md`](logs/lessons.md): what went wrong, and what we changed each time.
- [`logs/experiments.csv`](logs/experiments.csv): the experiments with their scores and decisions.
- [`guides/21-research-ideas-2026-12-10.md`](guides/21-research-ideas-2026-12-10.md): the research papers and ideas of the last week, with the results.

Some guides and logs name files that are not in this public version. In some scripts, replace `<kaggle-user>` with your Kaggle name.

## Model weights (release `weights-v1`)

| File | Contents |
|---|---|
| `glacier-m0-timstof.pt` | M0: GLACIER trained more on timsTOF spectra |
| `glacier-m0v2-timstof.pt` | M0 v2: trained on public Enveda-180 spectra (Zenodo) |
| `isomer-scorer-v2-best.pt` | Our isomer scorer, version 2 (trained on the competition training data; use it for non-commercial work only) |
| `SHA256SUMS.txt` | Checksums |

## Not in this repo

- The competition data, and all files made from its rows. The licence is CC BY-NC 4.0, and the competition prohibits redistribution. Download the data from Kaggle.
- Unchanged copies of public notebooks, notes on Kaggle discussions, and some run logs and helper scripts.

## Credits

Our notebooks build on public Kaggle work. Thank you to these authors: ishankarnick, kozykappa, sanpier, ozertuu, cosmorin, dmitriigluzdov, bgunshui, jnliang, and ahmedberatozer. Their code and data keep their own licences. The models ICEBERG and GLACIER come from the ms-pred project.
