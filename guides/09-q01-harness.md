# Q01: run the public 0.509 pipeline on our practice suites (Kaggle harness)

**Bottom line:** the harness is built and tested on this computer. It runs the public pipeline unchanged on 1 practice suite of 400 molecules, without a leak of the practice answers through `train.parquet`. The Kaggle runs need your yes, because they upload a private dataset and start private notebooks on your account.

Written on 2026-11-28. Code: `src/kaggle_harness/`. Notebooks: `notebooks/casmi-harness-*`.

## 1. What the harness does

1. It makes a redirect input folder (`/tmp/inp`). The folder links every attached dataset, except the competition data and our practice pack.
2. In the redirect folder, the competition folder holds:
   - `train.parquet` without the rows of the suite: the query spectra, and all spectra of the class 2 and 3 truths. For slow0, 45,514 rows are removed.
   - `test.parquet`: the 400 practice molecules, about 1,000 spectra.
   - `sample_submission.csv`: the practice molecule ids.
3. Every `/kaggle/input` in the pipeline code points to the redirect folder: 34 places in the 0.509 notebook, in all code layers. The pipeline pins its code with SHA-256 checksums. The builder writes the new checksums, and then checks that none of the old ones is left.
4. A guard stops the run if any competition or pack file can be reached through the redirect folder.
5. It scans the outside libraries (read-only) and lists the held-out structures that they hold (`external_presence.csv`).
6. The pipeline sees a test file that is not the visible test, so it runs in full, as in a scoring run.

## 2. What it measures, and what it does not

| Item | Status |
|---|---|
| Class 1 (other spectra of the structure in the library, from another machine) | Measured exactly. |
| Class 2 (no library spectra, truth in the databases) | Measured. Molecules whose structure is in an outside library are left out of the score (a known leak). |
| Class 3 (truth in no database) | **Not measured.** The candidate files of the pipeline are fixed, and they still hold the held-out structures. These molecules count as "class 2-like" (lesson L16). Queue item Q01b can fix this. |
| Models that were trained on all training structures | They saw our practice structures, so the level is too high. The pairs (base against change) still work. |

## 3. Tests done on this computer (28 Nov)

| Test | Result |
|---|---|
| The rewrite changes only paths and checksums | Pass: 34 paths and 1 checksum (the embedded notebook). The other cells are the same. |
| The pinned code checksums match the new code | Pass: 14 of 14. The 2 other pins are a compressed model and a data file, and they do not change. |
| The harness cell on a fake Kaggle folder, with the real 2.9 GB train file | Pass: 45,514 rows removed, as expected; 400 molecules; setup in 16 seconds. |
| Hidden data stays hidden (real folders, and linked folders) | Pass after the fix of lesson L14. |
| The outside-library scan | Pass: it found the 3 planted structures. |
| Scoring of an outside method, with a missing suite | Pass after the fixes of lessons L15 and L16. |
| Notebook size below 1 MB | Pass: 984 KB (0.509) and 946 KB (0.505), after the text cells were removed. |

**Not tested:** the run on Kaggle itself. Possible faults: a path that my search did not find, too little space in `/tmp`, or a time-out (about 6 hours on a T4 is expected).

## 4. The commands (they need your yes)

Run them in the project folder. Each command changes your Kaggle account.

1. Upload the private practice pack (8.2 MB):

```bash
/opt/anaconda3/bin/kaggle datasets create -p data/work/export/casmi-valid-pack
```

2. Start the 2 first runs (private notebooks, about 6 GPU hours each):

```bash
/opt/anaconda3/bin/kaggle kernels push -p notebooks/casmi-harness-p509-slow0
```

```bash
/opt/anaconda3/bin/kaggle kernels push -p notebooks/casmi-harness-p505-slow0
```

3. Check the status (after some hours):

```bash
/opt/anaconda3/bin/kaggle kernels status OWNER/casmi-harness-p509-slow0
```

4. Get the results and score them (after both runs end):

```bash
/opt/anaconda3/envs/casmi/bin/python src/kaggle_harness/fetch.py --method p509 --suite slow0 --kernel OWNER/casmi-harness-p509-slow0
```

```bash
/opt/anaconda3/envs/casmi/bin/python src/kaggle_harness/fetch.py --method p505 --suite slow0 --kernel OWNER/casmi-harness-p505-slow0
```

```bash
cd src && /opt/anaconda3/envs/casmi/bin/python -m valid.loop --challenge p509 --queue-id Q01 --tier slow
```

```bash
cd src && /opt/anaconda3/envs/casmi/bin/python -m valid.run --method p509 --base p505 --tier slow --log
```

`OWNER` is your Kaggle user name.

## 5. Cost

- 2 runs of about 6 GPU hours = about 12 of the 30 free Kaggle GPU hours each week. The slow1 runs use another 12 hours.
- The upload is 8.2 MB. No money cost.

## 6. After the runs

- The champion becomes the better of p509 and p505 on the slow suites.
- Compare the practice order of p509 and p505 with their real Kaggle scores (Gate 2). For that, the 2 baselines must also be submitted to the competition.

## 7. Status (28 Nov, afternoon)

- The private pack is on Kaggle (gate P2:G4 met). The suite folders unzipped as `slow0/` and `slow1/`.
- The 2 slow0 runs started at about 11:10 UTC (gates P2:G5 and P2:G6 met: "running").
- Before the push, the audit found that the builder dropped the pinned software image and the T4 machine (lesson L18). The builder now copies them, and gate P2:G3 checks them.
- Next: when both runs are complete, run the 2 `fetch.py` commands of section 4, then the loop command.
