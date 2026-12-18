# Enveda CASMI 2026: updated plan (27 November, version 2)

**Bottom line:** the 6 phases stay. 4 things change.
1. The baseline is the 0.509 notebook, plus the 0.505 notebook as a safe copy.
2. **Validation gets the most time.** We simulate the private board 20 times, and each change must win on most of the 20 simulations.
3. The first new method tunes the GLACIER simulator on timsTOF spectra with the ms-pred code. GLACIER is a model that predicts the spectrum of a structure.
4. Heavy training runs on Google Colab (H100 or A100). The final notebook runs on Kaggle.

17 days remain. The final deadline is 14 Dec, 23:59 UTC. The entry and team merge deadline is 7 Dec.
Sources: `04-news-2026-11-27.md`, 6 public notebooks, the ms-pred repository (README, licence, GLACIER configs, adduct list).

## 1. Choices that I made for you

| Item | Choice | Why |
|---|---|---|
| Medal target | As high as the evidence allows. We do not fix a target. | Each confirmed gain counts. |
| Compute | Google Colab H100 or A100 for training. Kaggle T4 for the final runs. Your own computer for the data work. | Colab gives large GPUs at a low cost. The rules need the final run on Kaggle. |
| Final selections | 1 notebook with the virtual-structure layer (VT) and 1 notebook without it. | The organizers did not yet say if VT is allowed for Class 3 (thread 761952). |

**The only decision left for you:** may I submit the 2 baseline copies on your Kaggle account?

**Colab cautions:**
- Colab stops idle or long sessions. Save a checkpoint to Google Drive every 30 minutes.
- Copy each trained model and each training log to `models/` and `logs/` on this computer.
- Colab GPUs use paid compute units. I do not know the exact price for each hour. Check it in your Colab account before a long run.
- The rules need public training code and permitted data for each model. Colab is allowed for training if we publish the code.

## 2. Validation: a simulation of the private board (new, main part)

The private board uses about 275 molecules (69%) that nobody sees. The public board uses about 125 molecules (31%). One molecule moved from rank 2 to rank 1 changes the public score by about 0.004 and the private score by about 0.002. So we test each change on many simulated boards.

**How 1 simulated board is made:**
1. Take molecules from the 1,250 held-out structures. Group A (timsTOF natural products) gets the most weight, because it looks most like the hidden test.
2. For each molecule, draw 1 to 16 spectra with the 10 test adducts. Remove the peaks above the precursor (data lesson 4).
3. Give each molecule a class. Class 1: keep its other library spectra. Class 2: remove all its spectra from the libraries. Class 3: also remove it from the candidate lists. The first class mix is 28%, 20% and 52% (a guess of 1 team). We adjust the mix until the simulated score agrees with the board.
4. Score with MRR@25 on the official metric key.

**How we use it:**

| Simulation | Size | Number | Purpose |
|---|---:|---:|---|
| Private-like board | 275 molecules | 20 | The main test of each change. |
| Public-like board | 125 molecules | 20 | Shows how much the public board can move by chance. |
| Truth absent | same molecules | 1 per change | Removes the true structure from the library. A change must not fail badly here. |

**The rule to accept a change:**
- The base and the change use the same 20 boards (a paired test).
- The mean gain is more than 0.
- The change wins on 15 or more of the 20 private-like boards.
- No class loses more than 0.01.
- The truth-absent test does not fall.

**Gate 2, the check of the simulation itself:** for the 2 baseline submissions (0.509 and 0.505), the simulation gives the same order as the board. The level is within about 0.02 of the board.

**A known problem, and the fix:**
- Some public models trained on all training structures. They also saw our held-out structures, so their practice scores are too high.
- Fix 1: compare a base and a change. The error is similar in both, so the difference is still useful.
- Fix 2: list which model saw which structures. Use the fold-safe FPNet (`dmitriigluzdov/casmi26-fold-safe-fpnet`). Retrain the small models without the held-out structures.
- Fix 3: models that we train (M0, M1) never see the held-out structures.

**Cost of the simulation (estimate):**
- The full pipeline needs about 6 hours for 400 molecules on a Kaggle T4.
- To make it cheaper, we run the pipeline on all held-out molecules for 5 spectrum draws. Then the 20 boards are random samples of molecules from these runs.
- This needs about 20 to 30 hours of H100 time. This is a guess. I measure it on the first run.

## 3. ms-pred: is it applicable? Yes, with 3 limits

What I checked: the README, the MIT licence, the GLACIER training and fine-tune configs, and the list of adducts in the code.

| Fact | Effect |
|---|---|
| The licence is MIT. | We can use and publish the code. |
| The open GLACIER and ICEBERG weights are trained on MassSpecGym. | The organizers allow them (thread 761105). **Do not use the NIST'23 weights.** |
| The MassSpecGym GLACIER config uses only `[M+H]+`, and only Orbitrap and QTOF machines. | Limit 1: the public weights know only 1 of the 10 test adducts. timsTOF is not in the list. Start with timsTOF read as QTOF, because timsTOF is also a QTOF type. |
| The code knows the other adducts (for example `[M+Na]+`, `[M-H]-`). | Our tuning can teach more adducts from the timsTOF training spectra. |
| Training needs a fragment step (MAGMa) before the model runs. | Limit 2: this step takes many CPU hours. Run it on Colab or on this computer. |
| A fine-tune config exists (`joint_contr_finetune_msg.yaml`). | We start from the public weights. We do not train from zero. |
| The 0.509 notebook already runs ICEBERG and GLACIER. | Limit 3: the gain must come from better timsTOF predictions, not from GLACIER itself. |

**M0, the steps:**
1. Make a GLACIER data set from the timsTOF training spectra (enveda-180 and enveda-np-examples). Remove the 1,250 held-out structures.
2. Run the fragment step.
3. Tune from the MassSpecGym weights on Colab. Start with `[M+H]+`, then add the other adducts.
4. Check that the predicted spectra agree better with the real held-out timsTOF spectra (cosine similarity).
5. Put the tuned model into the pipeline. Run the 20-board test.

Expected gain: +0.002 to +0.010. **This is a guess.**

## 4. The other improvements, in order

- **M1.** Train the spectrum reader on real and simulated spectra (page 03). Use the tuned GLACIER, or the ICEBERG atlas, to make the simulated spectra. This is the largest gain in the research, but nobody measured it here.
- **M2.** Small calibrations: the VT margins, the NPX weight, and a family prior from `np_pathway`. Each one is worth about 1 molecule. Use only the 20-board test, never the public board.

## 5. The calendar

Validation has the most days. It runs from the start to the end.

| Dates | Phase | Work | Gate |
|---|---|---|---|
| 27–28 Nov | 1. Baseline | Submit the 0.509 and 0.505 copies (needs your yes). | 2 board scores. |
| 27 Nov–2 Dec | 2. Validation, build | Done: metric keys, 1,250 held-out structures. To do: spectrum draws, the classes, the truth-absent test, the scorer, the 20 boards. | Section 2 works on a small test. |
| 2–4 Dec | 2. Validation, check | Run both baselines through the simulation. Compare with the board. Adjust the class mix. | Gate 2. |
| 28 Nov–4 Dec | 3. Origin list | Read the card, licence and training code of each of the 16 inputs. List which inputs saw the held-out structures. | No input without provenance. |
| 28 Nov–5 Dec | 4a. M0 | Data set, fragment step, Colab tuning. | Better cosine on held-out spectra. |
| 4–9 Dec | 4b. Test changes | M0 in the pipeline, then M1 and M2. 1 change at a time, each on the 20 boards. | The rule in section 2. |
| 7 Dec | Deadline | Entry and team merge deadline. | — |
| 9–11 Dec | 5. Final validation | Run both final candidates on all 20 boards and on new spectrum draws. | Both pass the rule against the 0.509 base. |
| 11–14 Dec | 5. Finish | Freeze the code. Run both final notebooks in full on Kaggle. Select them. Copy models and logs to this computer. | Both runs end in under 9 hours. |

## 6. What I do not know

- If the 0.509 notebook also gives 0.509 on your account. Reruns differ by about 0.002.
- If the organizers will accept VT for Class 3.
- If M0 or M1 helps. No public notebook tested them.
- The true class mix of the hidden test. Gate 2 gives only an estimate.
- The exact Colab cost for each hour.
