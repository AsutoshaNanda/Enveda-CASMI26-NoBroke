# Fourth independent review: final verification

Reviewed on 18 October 2026, Asia/Kolkata. I read [the integrated assessment](RL_ASSESSMENT_CORRECTED.md) first, then consulted the supporting audits and independently checked the material sources below. I did not change the integrated assessment.

## 1. Decision

**PASS for the accuracy and completeness of the feasibility assessment.** This is not a pass for an implemented system or submission readiness. I found no blocking factual or mathematical error, and no evidence that changes its main decision: keep RL available for a bounded feasibility check, without claiming that it can reach the top ten or be completed within the available resources.

The assessment correctly separates three questions: whether RL can be defined, whether it learns useful answers, and whether a useful system can be finished and run on time. Only the first is established here. Confidence is high in this distinction. Actual performance, cost and completion time remain unknown.

## 2. Independent source verification

The Kaggle observations in this table came from live pages loaded in the browser during this review. Plain web extraction returned empty Kaggle pages, so it was not treated as confirmation. Reading source code is not executing it.

| Checked claim | Independent finding and primary source | Decision and smallest next action |
|---|---|---|
| Scoring and output | The score averages one reciprocal rank per molecule. Only the first accepted guess counts; no hit scores zero. The published output contract requires every molecule once, with ordered SMILES guesses separated by semicolons. [Evaluation](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/overview#evaluation) | The proposed per-list reward has the right target. The later specification must also preserve molecule-level averaging and the full file contract. |
| Scorer identity and formula treatment | The displayed notebook is v14 of 14. I read the complete rendered code. It removes stereochemistry before tautomer canonicalization, compares the first 14 InChIKey characters, and uses heavy-atom counts as a preliminary check. It deliberately does not require full-formula equality. Its expected RDKit version is 2026.03.3. [Metric notebook](https://www.kaggle.com/code/metric/casmi-mean-reciprocal-rank) | Keep rewards, equivalent-identity grouping and deduplication aligned with this scorer. Verify the actual loaded RDKit version in any future implementation. |
| Deadline and execution | Final submission is 14 December 2026 at 23:59 UTC, which is 15 December at 05:29 IST. Entry and team mergers close 7 December at 23:59 UTC. CPU and GPU submission notebooks each have a nine-hour limit, with internet disabled; the output must be named `submission.csv`. [Timeline and code requirements](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/overview) | The reported dates and runtime limit are correct. They do not establish available training hardware, quota, speed or queue time. |
| Test description and novelty | The page reports about 400 molecules and 1,500 spectra, all timsTOF; visible test data are training examples replaced during scoring. The most novel class is defined by absence from PubChem. It does not establish absence from every external asset. [Data](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/data) | Retain separate exposure regimes and treat visible test accuracy only as a compatibility check. The hidden class mixture remains unknown. |
| Data-description inconsistencies | The page lists ten test adducts but later says seven. It labels training data as 18 columns, while 12 shared columns plus the listed additions imply 20. It also describes 250 common natural-product examples with cross-library overlap. [Data](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/data) | These are confirmed documentation inconsistencies, not measured file defects. Inspect actual files before implementing the environment or split. |
| Submission choices and licenses | Rules allow five daily submissions and up to two final selections. They identify an MIT winner license, separate exceptions for certain third-party software and incompatible input-data/pretrained-model licenses, and training/inference documentation duties. The foundational rules also constrain public/open-source code use and private sharing. [Rules](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/rules) | The draft correctly avoids treating the winner license as permission to relicense every dependency. Check each proposed asset and applicable clause before using it. |
| Organizer clarification | Host replies distinguish prohibited NIST-derived weight training from a NIST name in unrelated material; explicitly retain the GNPS-NIST14-MATCHES exception; require training code and permitted training data for third-party derivatives; and approve the specifically named official checkpoints in the thread. [Host replies](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/discussion/749217) | Neither blanket rejection nor blanket approval of external weights is justified. These approvals do not establish an eligible end-to-end RL-only system. No non-RL route is recommended here. |
| Rescoring and public scores | Staff state that earlier notebooks were rescored after metric and hidden-test changes. The public leaderboard currently displays 0.495 at rank 1 and 0.464 at rank 10, with approximately 31% public and 69% private data. [Rescore notice](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/discussion/749430), [leaderboard](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/leaderboard) | These dated, rounded observations agree with the draft. They do not predict final private ranks or define a reliable target score. |

I also independently read the [OMG repository README](https://github.com/HassounLab/OMG), [mass reward code](https://github.com/HassounLab/OMG/blob/main/comp_custom_OMGmass.py), and [formula reward code](https://github.com/HassounLab/OMG/blob/main/comp_custom_OMGformula.py) through web extraction. The README separates generation from ranking and requires a formula in custom inputs; the inspected rewards use supplied formula information. This supports the draft's limited use of OMG as related work. It does not demonstrate CASMI26 performance or a complete RL-only solution. The code-page extracts were marked as crawled four days earlier, so they are independently inspected source snapshots, not a verified fresh repository checkout.

The PubMed page did not return readable abstract text in this review. I did not retry the ACS full paper. Their earlier access results remain dated observations from the previous reviewers. The 17 October local-folder and account-submission observations also remain inherited snapshots; I did not independently repeat those checks. I did not inspect dataset rows, external checkpoints or their complete training records.

## 3. Independent reasoning check

These findings are mathematical or methodological deductions, not experiments.

- **Constructed RL and one-step RL:** A policy can interact with a computational molecule-construction environment even though Kaggle supplies fixed spectra. A one-decision reward-trained policy can be a contextual bandit. Neither formulation proves useful learning or an advantage from sequential decisions.
- **Initialization:** A pretrained policy is optional. Its absence is not a reason to reject RL. Its presence is not evidence of an eligible or effective RL-only system. The draft properly leaves the scope and source history of any initialization open for checking.
- **Answer isolation:** The proposed separation is correct. The private training answer can compute rewards and inform learning updates, but cannot change the submitted list through otherwise unavailable observations, action restrictions, stopping decisions or later guesses. The frozen-weight, fixed-randomness answer-swap check is a useful necessary check. It does not detect every form of training or selection contamination.
- **Reward decomposition:** For an append-only list, with `R_0 = 0` and `r_i = R_i - R_(i-1)`, the undiscounted sum through any legal final length `k` is exactly `R_k`. First hits at ranks 1, 2 and 25 give 1, 1/2 and 1/25; no hit gives zero; later correct duplicates add zero. This remains sparse and does not prove that learning improves. Discounting, reordering or extra rewards need separate objective checks.
- **Zero observed reward:** An all-zero batch has no observed positive task-success signal. It does not imply that every possible learning update is zero. The draft correctly distinguishes this from the narrower plain return-weighted policy-gradient case.
- **Validation and controls:** Separate known-structure, structure-exposed and unseen-identity tests are needed for different claims. The untouched confirmation set, matched inference budget, separate accounting of training cost, training variation and molecule-level uncertainty are appropriate. No fixed seed count or confidence interval guarantees hidden-test success.
- **Two final entries:** They retain two separately scored alternatives. They do not merge guesses or repair each other's individual molecule failures. Any combined policy needs its own validation. The report gets this distinction right.
- **Runtime arithmetic:** Nine hours divided by approximately 400 molecules is approximately 81 seconds per molecule, including overhead. That is an average planning calculation, not a measured runtime or a separate competition limit.

## 4. Blocking corrections and small improvements

**Blocking corrections: none.** The following changes would make the wording and next specification more precise. They do not change the PASS decision or authorize experiments.

### A. State the scorer's expected version precisely

**Basis:** The v14 code requests RDKit 2026.03.3 when RDKit is absent. If another RDKit version is already installed, it warns about the mismatch instead of automatically replacing it. I read this branch; I did not run it.

**Suggested replacement for the metric sentence:**

> Current inspected scorer v14 removes stereochemistry before tautomer canonicalization and compares the resulting identity key. Its expected RDKit version is 2026.03.3; a future local scorer must check the actual loaded version because the published code only warns when an already installed version differs.

**Decision:** Do not assume copying the scorer function alone pins its dependencies. **Next check:** verify the loaded version before later metric-agreement checks.

### B. Make molecule-level weighting explicit in the next specification

**Basis:** Official scoring gives each molecule one contribution, while training data have one row per spectrum and variable spectrum counts. The per-list reward proof does not by itself specify how training molecules are sampled. This is an unfilled design detail, not an observed weighting error.

**Suggested addition:**

> Evaluate MRR once per molecule with equal molecule weights. State how molecules are sampled for training. Sampling spectrum rows without correction weights molecules with more spectra more heavily; if used, treat this as an intentional training choice and test it rather than calling it the official objective.

**Decision:** Do not interpret a spectrum-weighted average as official MRR. **Next check:** include the sampling unit and weighting in the written environment specification.

### C. Add training-label consistency to the bounded diagnostics

**Basis:** The official data page describes varied upstream processing and an uncleaned `precursor_error_ppm` field. No rows have been inspected. A failure to obtain exact hits could reflect a data inconsistency as well as exploration, reward implementation or unreachable chemistry.

**Suggested addition:**

> Before interpreting a learning failure, inspect a small labeled sample for spectrum/structure/adduct consistency and record any exclusions. Treat `precursor_error_ppm` as training-only answer-derived information. Its use for training-data checks must not make it an input or requirement at submission time.

**Decision:** Keep data defects among the competing explanations for failed learning. **Next check:** add a bounded data-consistency check to Stage 1; do not assume such defects are present.

After incorporating this review, the parent should replace the draft's pending-review status with a completed status and link this audit. That is a document-status update, not new scientific evidence.

## 5. Residual empirical unknowns

1. Whether an allowed RL policy can produce enough exact hits to learn, especially from a new initialization.
2. Whether its available actions can reach accepted structures across relevant atoms, charges, sizes, rings and novelty regimes.
3. Actual label quality, duplicate/acquisition overlap and exposure through any external assets.
4. Exact held-out MRR, reliable improvement from the claimed RL mechanism, uncertainty and systematic group failures.
5. Available hardware, quota and budget; measured training speed; complete offline submission time, memory use and repair margin.
6. Whether any proposed initialization and deployed components satisfy the user's RL-only scope and competition rules.
7. Hidden class proportions, hidden-label difficulty and eventual competition standing.

Repeated reviews cannot resolve these unknowns. They require the specified evidence, and no such experiment was performed here.

## 6. Corrected verdict

**RL is possible here, but a competitive and timely RL-only solution is still unproven.** Keep it as a candidate for a small, bounded feasibility test after the written design, data checks and resource limits are clear. Do not promise top ten, invent a build schedule, or reject RL solely because the inputs are static or pretrained weights are unavailable.

This review wrote only this audit. It did not build models, run experiments, install software, submit predictions, accept rules, purchase resources, send external messages or spawn agents.
