# M0: tune GLACIER on timsTOF spectra (Google Colab steps)

**Bottom line:** the data set is ready on this computer (`data/work/glacier_tims/`, 1.0 GB). The next work is on Colab: the MAGMa fragment step, then training. 1 limit of ms-pred needs a small code change first (step 4).

Written on 2026-11-27. Nothing here ran on Colab yet.

## 1. What is ready

| Item | Value |
|---|---|
| Spectra | 135,251 (train 121,579, val 6,882, test 6,790) |
| Structures | 40,000 timsTOF structures from enveda-180, picked at random |
| Held-out practice structures in it | 0 (checked) |
| Adducts | `[M+H]+` 95,968, `[M-H]-` 31,555, `[M+CHO2]-` 3,749, `[M+Na]+` 2,719, 3 more |
| Collision energies | 20, 40 or 60 eV, measured (no imputed energy) |
| Machine name in the files | `QTOF` (the real machine is timsTOF; ms-pred knows only Orbitrap and QTOF) |
| Script | `src/06_glacier_dataset.py` (`--max-structures 0` makes the full set of about 180,000 structures) |

## 2. The limit in ms-pred, and the fix

- `src/ms_pred/glacier/train_joint.py` always trains from zero. It cannot start from the public MassSpecGym weights.
- `src/ms_pred/glacier/train_contr_joint.py` can start from weights (`--train-checkpoint`). But it needs `pubchem_formulae_inchikey.hdf5`, a large PubChem file of decoy structures for each formula.
- **Fix A (first choice):** add 1 option `--train-checkpoint` to `train_joint.py`. It loads the public weights with `JointModel.load_from_checkpoint`, then the training continues on our data. This is about 5 lines of code.
- **Fix B (if A fails):** train from zero on MassSpecGym plus our timsTOF data. This needs more GPU time, but it is the normal ms-pred path.
- **Do not** use the NIST'23 or NIST'20 configs or weights.

## 3. What you do (about 15 minutes)

1. Upload the folder `data/work/glacier_tims/` to Google Drive, in `MyDrive/enveda/glacier_tims/`.
2. Open a new Colab notebook. Select the H100 or A100 GPU.
3. Check the cost in compute units for each hour before a long run.

## 4. The Colab steps (I write the notebook cells)

1. Mount Google Drive.
2. `git clone https://github.com/coleygroup/ms-pred.git`, then `uv sync --extra cu124`.
3. Download the open MassSpecGym GLACIER weights (the Dropbox link in the README).
4. Copy the data set to `ms-pred/data/spec_datasets/enveda_tims/`.
5. Run the fragment step: `dataset=enveda_tims bash data_scripts/dag/run_magma.sh`. This step runs on the CPU. It can take several hours for 135,000 spectra. The time is not measured yet.
6. Add the peak heights: `data_scripts/dag/add_dag_intens.py` (as in `run_scripts/glacier/add_inten.sh`).
7. Apply fix A. Train from the public weights. Use the 7 adducts of the data set and the instrument `QTOF`.
8. Save a checkpoint to Drive every 30 minutes.
9. Copy the best checkpoint and the training log to this computer (`models/glacier_tims/`, `logs/`).

## 5. How we know if M0 helps

1. **Spectrum check:** predict the spectra of the held-out practice structures (groups A and B) with the old and the new weights. The new weights must give a higher cosine against the real timsTOF spectra.
2. **Board check:** put the new weights into the pipeline. Run the 20 simulated private boards. Accept M0 only by the rule in plan section 2.

## 6. What I do not know

- The run time of the fragment step and of the training.
- If the public weights accept new adducts without a change to the model (`set_supported_conditions`).
- If a better spectrum check also gives a better board score.
