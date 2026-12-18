# Agent 1: source audit

Audit date: 17 October 2026. Scope: the preceding RL assessment of Enveda CASMI26. No modeling code or experiments were run. This file records Agent 1's handoff for later reviewers; its judgments still require review.

## Main finding

The factual competition summary mostly checks out. The main weaknesses are unsupported decision gates, incomplete validation design, and treating a hybrid research system as evidence for a strictly RL route.

Agent 1 reports independently inspecting the official pages in the browser, complete metric notebook version 14, cited organizer discussions, current leaderboard, account submission history, and local folder.

## Verified facts and their limits

1. The [official timeline](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/overview#timeline) gives final submission as 14 December 2026, 23:59 UTC, or 15 December, 05:29 IST. Entry and team mergers close 7 December, 23:59 UTC. About 58 days remain on 17 October. Organizers may change dates.
2. The [data page](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/data) specifies fixed spectra and up to 25 ranked structures per molecule, aggregating its spectra. No interactive measurement interface or recorded action/reward histories were documented in inspected sources. This is a bounded absence finding, not proof that constructed RL is impossible.
3. The same page reports about 2.5 million spectra and 275,000 structures, with 275,810 in its library-count note. Files were not downloaded or independently counted. Counts do not establish sufficient RL learning signal.
4. Visible test.parquet contains training examples and is replaced during rerun. Visible-test accuracy is not independent performance evidence.
5. Hidden data are described as about 1,500 spectra and 400 molecules, 1 to 16 spectra per molecule, median 3; masses 157 to 1,159 Da, median 348; ten specified adducts; all timsTOF. Action limits, spectrum aggregation, runtime and validation need to reflect this.
6. Three novelty classes are official, with hidden proportions. enveda-180 matches the instrument but covers synthetic drug-like chemistry. enveda-np-examples contains 1,151 spectra of 250 common natural products measured with the test pipeline. These compounds occur in other libraries, so this is a useful validation anchor, not a complete simulation of novel test chemistry.
7. [Metric notebook v14](https://www.kaggle.com/code/metric/casmi-mean-reciprocal-rank) first removes stereochemistry, then canonicalizes tautomers, then compares the first 14 InChIKey characters. RDKit is 2026.03.3. Supplied inchikey14 values are not automatically scorer-equivalent. Reward and split grouping should follow the current scorer's identity rule.
8. The metric treats unparseable guesses as nonmatches; repeated guesses consume ranks without adding credit. Empty candidate lists, nulls, repeated IDs, missing required columns and over 25 parsed guesses are errors. It gives missing solution IDs zero rather than explicitly rejecting them, although the [submission instructions](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/overview#evaluation) require every ID once. Follow the published contract, not implementation gaps.
9. [Code requirements](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/overview#code-requirements) and [rules](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/rules) confirm nine-hour offline submission execution, five daily submissions, and two final selections. Nine hours is not a training hardware or quota guarantee.
10. The [host clarification](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/discussion/749217) focuses on whether prohibited NIST-derived data trained weights. GNPS-NIST14-MATCHES is the stated exception. Third-party derivatives require original training code and access to permitted training data. Mention of NIST in an archive or evaluation alone does not establish prohibited weight training.
11. Rules also prohibit human labeling/prediction of validation or test records and private code sharing outside teams. Winners need training/inference code, environment documentation and reproducibility, with the stated MIT winner license. These requirements apply to RL weights, rewards, external components and training records.
12. The [staff rescore notice](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/discussion/749430) confirms notebooks predating changes to the metric and hidden test were rescored. It does not explain all changes. Pin scorer versions and date comparisons.
13. The [live leaderboard](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/leaderboard) displayed about 0.495 at rank 1 and 0.464 at rank 10, with 31% public and 69% private. These are rounded, volatile public observations, not necessary or sufficient thresholds for private top 10.
14. Before this review created documentation, ~/Study/Comps/Enveda was empty. The [account submissions page](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/submissions) said No submissions found. Neither observation proves there is no work elsewhere.
15. The [published OMG abstract](https://pubmed.ncbi.nlm.nih.gov/40955540/) and [authors' repository](https://github.com/HassounLab/OMG) describe transfer learning, RL and separate learned ranking. They require target formula and report CANOPUS/MassSpecGym results. Competition test columns lack formula. This establishes neither a ready eligible RL-only CASMI26 system nor a score forecast.

## Engineering judgments to correct

1. A pretrained RL policy is not mandatory. RL can start from a newly initialized policy. Existing weights are a possible acceleration. Replace the hard gate with whether a permitted policy and reward system can produce useful learning within a measured budget.
2. A constructed environment is legitimate. Spectra plus a partial molecule can be state; legal construction actions change later states; training labels can supply terminal rewards. This needs neither laboratory interaction nor logged action histories. It is a constructed computational environment, not an interactive experiment supplied by Kaggle.
3. A one-step policy can still be RL: a contextual bandit learns one action from reward. It does not establish a multi-step advantage. Avoid implying that all one-step reward learning is mislabeled RL.
4. Zero early exact reward is a warning, not a proof that RL fails. Diagnose exploration, excessive horizon, reachability and reward bugs on simple solvable cases, then consider a bounded RL curriculum or reward-shaping alternative. Stop the specific route if checks fail or measured costs exceed the remaining budget.
5. Beating a frozen starting policy shows an update effect, not competitive quality or efficient compute use. Track matched sampling budget, training cost, held-out exact MRR and seed variation. Three seeds is a proposed minimum, not a guarantee.
6. Validation needs separate tests: group equivalent structures and all their spectra across libraries; audit external-weight overlap; include instrument-matched natural products and unfamiliar families; check adducts and large molecules. No local weighted average exactly predicts the hidden score because novelty proportions are unknown.
7. Zero on a tiny subgroup is not automatically catastrophic. Report subgroup size and uncertainty. Repeated, adequately sampled failures require action.
8. Earlier stage durations totaling 17 to 31 days had no architecture, throughput, hardware, budget or team-capacity basis. They were labeled estimates, but were unsupported estimates. A 7 December freeze is a planning choice.
9. Near-public-top-10 performance is supporting evidence, not a hard prerequisite. Preserve lower-public-score policies if independent tests show complementary survival. A near-top-10 public score also does not establish private top 10.

## Handoff to Agent 2

Challenge whether the reward and complete 25-answer episode are learnable, how to isolate RL benefit fairly, and whether an RL-only solution has actually been specified. OMG's hybrid pipeline must not silently fill these gaps.

## Access limits

Plain web extraction returned empty Kaggle pages; browser access exposed official content and the complete metric code. The ACS page returned 403, so the full paper was not inspected. PubMed's abstract was read. Dataset contents, resource availability and RL performance remain unmeasured. Reading metric code is not executing or validating it locally.
