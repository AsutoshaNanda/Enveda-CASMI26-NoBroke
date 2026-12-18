# Agent 3: independent adjudication

Completed 18 October 2026, approximately 03:50 IST. This review adjudicates the original answer and [Agent 1](01_source_audit.md) and [Agent 2](02_challenge_audit.md). No modeling code, experiments, installations, submissions, or rule acceptance were performed. All proposed implementation checks remain unrun.

## Verdict

**A computational RL formulation is supported; a good competition strategy is not yet established.** Confidence is high that valid sequential construction and reward learning can be defined. Confidence in a positive practical-fit recommendation is low because no competition-specific learning or performance has been measured. Buildability within the remaining calendar is unproven, with low confidence in any positive completion forecast.

The evidence supports a written feasibility specification followed, only after further authorization, by a bounded RL diagnostic. It does not support committing to a full build, declaring RL unsuitable in principle, or forecasting ranks 1 to 10.

The final deadline is **14 December 2026, 23:59 UTC / 15 December, 05:29 IST**. At the checked clock time of 18 October, 03:41 IST, about **58 days and 2 hours** remained. The earlier rounded 58-day figure should not automatically become 57 just because the local date changed. Entry and team mergers close 7 December, 23:59 UTC. Stage runtimes remain unknown; calendar availability is not measured engineering or training capacity.

## Source verification and evidence ledger

Direct web extraction returned empty Kaggle pages. Browser access subsequently worked, and I independently read the official pages listed below on **18 October**. These are refreshed observations, not repetitions of Agent 1's 17 October snapshot. Dataset numbers remain host-reported, not independently counted.

| Observation and source | Evidence quality | Decision changed and smallest next action |
|---|---|---|
| [Overview](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/overview) still specifies ranked lists of at most 25 structures, reciprocal rank of the first correct guess, one row per molecule, and the deadlines above. | Official live page, independently read. | Use molecule-level MRR and current deadlines. Do not optimize per-spectrum accuracy as the final objective. |
| [Code requirements](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/overview#code-requirements) require notebook submission, internet disabled, nine-hour CPU or GPU execution, and `submission.csv`. | Official live page. | Specify the entire offline execution before estimating cost. These limits do not establish available training hardware or quota. |
| [Data](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/data) describes fixed spectra, about 2.5 million training spectra, about 275,000 structures, and visible test examples drawn from training that are replaced in scoring. | Official description; files not inspected. | Labels can supply training rewards, but counts establish neither RL interaction history nor reward sufficiency. Visible-test results cannot establish independent performance. |
| The same page describes approximately 400 hidden molecules, 1,500 spectra, 1 to 16 spectra per molecule, timsTOF measurements, and masses from 157 to 1,159 Da. | Official description. | Aggregate the molecule's available spectra and audit large cases and relevant chemistry. Nine hours / 400 is approximately 81 seconds per molecule including overhead, an arithmetic planning envelope, not a measured or imposed per-molecule limit. |
| The same page defines three classes: public reference spectra; known structure in PubChem or COCONUT without public spectra; and a structure absent from PubChem. Their proportions and identities are hidden. | Official live page. | Evaluate declared exposure regimes separately. Do not invent mixture weights or equate absence from PubChem with absence from every possible external asset. |
| The same page lists **ten adducts**, but its column table still says **seven**. The training heading says **18 columns**, while the 12 test columns plus listed additional columns imply **20** when `inchikey` and `inchikey14` are counted separately. | Direct documentation inconsistency, independently observed. | Do not implement from the headings. Inspect actual file names, types, nulls, adduct values, and counts before building an environment. This is not evidence that the actual files have a wrong schema. |
| [Metric notebook v14](https://www.kaggle.com/code/metric/casmi-mean-reciprocal-rank) remains version 14 of 14. Its code removes stereochemistry before tautomer canonicalization and then compares InChIKey14, using RDKit 2026.03.3. | Official notebook code read, not executed. | Pin the scorer and group splits using scorer-equivalent identities. The supplied raw `inchikey14` column is not proven equivalent to this processing. |
| Metric code deliberately uses heavy-atom composition rather than complete formula as its cheap matching check, because accepted protonation/charge variants can differ in hydrogen count. | Official code and explanatory comments; no local validation. | Reward and reachability must target an accepted scorer-equivalent answer. Requiring exact raw formula equality can reject answers the scorer accepts. Do not impose label-derived formula restrictions on the policy. |
| Metric code rejects empty candidate lists, nulls, repeated submission IDs, absent columns, and more than 25 parsed guesses. Missing solution IDs receive zero in this function; malformed guesses that parse to `None` are nonmatches. The published contract still requires every ID once. | Official code read and contract checked. | Validate the full submission contract. Do not exploit implementation gaps or assume every possible parsing exception was tested. |
| [Rules](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/rules) confirm five daily submissions and two final selections, winner training/inference code and environment documentation, MIT as the winner license type, and prohibitions on human labeling of test/validation records and private code/data sharing outside teams. | Official live clauses. | Preserve training records and provenance from the first artifact; plan deliberate final selections. No rule acceptance or submission was performed. |
| Rules include separate treatment for commercially available third-party software and an exception from the winner open-source grant for incompatible input-data/pretrained-model licenses. They also state requirements for open-source code and access to external data/tools. | Official live clauses. | Check code, data, weights, and winner obligations separately. “Every dependency must be relicensed MIT” is not supported. Exceptions do not authorize use of prohibited artifacts. |
| [Host clarification](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/discussion/749217) confirms that NIST-derived training of weights matters, with the GNPS-NIST14-MATCHES exception; undocumented third-party derivatives are not permitted. | Live host replies, independently read. | Audit actual training provenance, not filenames alone. Public code availability is insufficient for an undocumented checkpoint. |
| The same thread explicitly approves three named official DreaMS/GLACIER/ICEBERG checkpoints in the host's reply. | Live host reply; exact artifacts were not independently audited here. | Do not claim that no external artifact has host approval. This is a source correction, **not a recommendation to use non-RL components**. No suitable end-to-end RL route has been established. |
| [Staff rescore notice](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/discussion/749430) confirms older notebooks were rescored after metric and hidden-test changes. It does not fully enumerate those changes. | Official staff notice read today. | Compare current scorer versions and rescored results; do not infer more about the change. |
| [Leaderboard](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/leaderboard) today displays approximately 0.495 at rank 1 and 0.464 at rank 10, with approximately 31% public and 69% private data. | Direct live display, rounded and volatile. | These are context, not thresholds proving or excluding private top 10. Public-feedback selection must be limited and documented. |
| [OMG README](https://github.com/HassounLab/OMG/blob/main/README.md) requires formula in custom inputs and separates generation from learned ranking. [Its mass reward code](https://github.com/HassounLab/OMG/blob/main/comp_custom_OMGmass.py) requires formula and mass and rewards their match. | Authors' source code independently read; never run here. | OMG supports existence of related RL components. It does not establish exact-structure reward learning from competition inputs or a complete RL-only solution. Audit reused components individually. |

Agent 1's earlier local-folder and account-submission observations remain its **17 October snapshot**. I read the two audit files now present in the workspace; the folder is no longer empty. No inference follows about work elsewhere. I did not independently refresh account submission history. Compute, budget, quotas, actual dataset contents, learning signal and policy performance remain unknown.

## Accepted corrections

1. **Constructed RL is legitimate.** Computational actions that change partial molecules and later legal choices form sequential interaction. Physical measurements and logged action histories are not prerequisites. A reward-trained one-step policy can also be RL, commonly called a contextual bandit. Fixed spectra do not make sampled construction trajectories “offline RL” in the fixed-behavior-log sense.
2. **Pretrained weights are optional.** Their absence must not automatically reject RL. Newly initialized policies face a separate, unmeasured exploration and cost problem. A small initial failure rejects the tested configuration unless evidence supports a broader conclusion.
3. **Rewards must be available at the right time.** Training labels can provide exact rewards. At submission time, exact hidden-answer rewards are unavailable. Per-molecule adaptation would therefore require a separately justified, deployable reward and would count inside the nine-hour execution. Do not carry training-only answer feedback into deployment.
4. **The three exposure regimes matter.** Known molecules with independent spectra, structure-exposed molecules with held-out spectra, and entirely withheld identities/families answer different questions. Entirely withheld families are a proxy for novelty, not a replica of the hidden set. Structure overlap is legitimate in an explicitly known-structure regime; duplicate/acquisition leakage is not.
5. **A frozen policy is a narrow control.** It can show whether reward-based updates helped. It cannot by itself establish the value of a particular RL mechanism, compute efficiency, or top-10 quality. Match inference candidates, search budget, preprocessing, scorer and evaluation records. Measure training cost separately; do not claim a frozen policy has equal training compute. If claiming shaping or sequential dependence helps, compare that feature to a targeted RL control at a declared budget.
6. **Separate submissions are alternatives, not per-molecule insurance.** Two selected entries do not automatically combine their successful guesses. A combined policy or routing rule creates a new system requiring independent validation. A lower public-score policy can remain useful only with evidence for complementary failures or better survival under relevant shifts.

## Reward mathematics and leakage contract

Agent 2's proposed decomposition is correct under its stated conditions. Let `R_i` be the reciprocal rank of the first correct answer in an **append-only** prefix of length `i`, with `R_0 = 0`. Set `r_i = R_i - R_(i-1)`. Then the **undiscounted** sum telescopes to `R_k`, for any legal final list length `k <= 25`.

| List event | Nonzero increment | Total return |
|---|---:|---:|
| First hit at rank 1 | `r_1 = 1` | 1 |
| First hit at rank 2 | `r_2 = 1/2` | 1/2 |
| First hit at rank 25 | `r_25 = 1/25` | 1/25 |
| No hit | None | 0 |
| A duplicate hit after a prior hit | None for the duplicate | Unchanged |

This proves objective equality, not improved learning. It still supplies no partial credit for a nearly correct molecule. Discounting by a factor below 1 generally changes the objective by adding preference for earlier reward times unless explicitly compensated; reordering requires a separately specified objective. A completed list of 25 molecules is not mandatory. Any shorter-list stopping rule must be based only on deployment-available information.

The private answer may enter the training reward calculator and training updates. It must not enter the actor's observations, validity masks, correctness-based stopping, candidate pruning, later-guess decisions, or submission-time adaptation. Full history need not appear as a literal feature vector if a recurrent policy represents it, but the specification must account for whatever history changes decisions and legal actions. Training-only reward components or privileged critics require a separate data path and cannot become unavailable inputs at deployment.

The proposed **answer-swap check** is sound: freeze weights, randomness, spectra and every deployment-visible input; change only the private evaluator answer; generate the full list without learning updates. The list and its stopping behavior should be identical. Passing this is necessary, not sufficient: it does not detect contaminated training weights or repeated tuning on a confirmation set. If incremental rewards are supplied to a recurrent actor, this check can expose that leakage. Computing incremental rewards privately for training does not itself leak them.

**Qualification to the zero-reward claim:** with plain return-weighted REINFORCE and no baseline or other loss, all-zero returns produce no task gradient. A learned value baseline, entropy term, regularizer or retained past information can still cause updates. The defensible general wording is **“the batch contains no observed positive task-success signal,”** not “no RL update can occur.” A bounded reachable-task diagnostic should separate reward bugs, unreachable answers and poor exploration before rejecting that route.

## Reviewer overstatements to prevent

| Do not say | Correct wording |
|---|---|
| No interactive environment means RL is unsupported. | No supplied measurement interaction was documented. A constructed computational RL environment is possible; its practical value is unmeasured. |
| One-step reward learning is not genuine RL. | A one-step bandit is a valid reward-learning formulation, but provides no evidence of sequential benefit. |
| An eligible pretrained RL policy is required. | A permitted initialization and a measured learning/cost path are required; pretraining is one possible choice. |
| All structures must be held out for every useful evaluation. | Strict identity separation tests unseen-structure generalization. Known-structure tests require independent measurements with exposure declared. |
| Three seeds or a positive confidence interval proves reliability. | Seeds probe training variation. Molecule-level sampling probes uncertainty in the chosen evaluation set. Neither establishes hidden-distribution survival or an adequate absolute score. |
| Every zero subgroup must immediately reject RL. | Report group size and uncertainty. Repeated, well-supported zero-recovery conditions require mitigation or route rejection; tiny groups justify targeted diagnosis. |
| No external artifacts are approved. | Some exact artifacts have host approval. No suitable, eligible RL-only route has been established here. |
| Winning means every dependency must be MIT. | The rules identify an MIT winner license and specific third-party/input exceptions. Inspect each artifact and applicable clause. |
| The novel class is absent from every public resource. | The host's explicit definition says absent from PubChem. Broader absence is unverified. |
| Two final entries repair each other's molecule failures. | They preserve separate alternatives. Any per-molecule combination must itself be defined and tested. |
| The complete build takes 17 to 31 days. | No empirical basis exists for those durations. Resource discovery and measured throughput must come first. |

## Revised gates for the RL route

These are proposed decisions and tests, not measured results. Durations are **unknown until the resource and timing gates pass**. A fixed diagnostic budget and a repair reserve should be chosen before training. A 7 December freeze is an optional scheduling choice, not a competition requirement or proven necessary date.

| Stage | Pass evidence | Stop or reopen evidence | Next action |
|---|---|---|---|
| 0. Written resource and environment specification | Actual available hardware/quota/budget; deployable observations and actions; exact scorer; initialization/provenance; reward timing; train-once versus submission-adaptation choice. | Essential resources or permitted components absent; a required input exists only in training labels; budget unresolved. | Resolve the specific gap before implementation. This is the current authorized next step. |
| 1. Environment and reference policy | Actual schema checked; scorer-aligned identity; reachable accepted structures across chemistry/size groups; deterministic validity rules; no answer leakage; end-to-end offline reference outputs. | Important structures excluded; scorer mismatch; answer-swap failure; unsupported deployed inputs. | Repair the environment or reject that configuration before interpreting learning. |
| 2. Bounded controlled RL diagnostic | Predeclared paired comparison, equal inference budget, exact held-out MRR improvement of useful size, informative reward frequency, measured training and full-execution cost. | Only proxy or training reward improves; repeated reachable-case learning failure; forecast consumes confirmation and submission reserve. | Diagnose once within the budget; advance only on evidence or change the RL mechanism materially. |
| 3. Independent confirmation | Frozen settings tested on untouched molecule sets and repeated training runs; separate exposure regimes; adequate molecule-level uncertainty and absolute scores. | Effect reverses, depends on contamination, or lacks meaningful confirmation. | Reopen the affected claim; do not keep reusing the failed confirmation set as if untouched. |
| 4. Shift, failure and final selection | Per-policy/per-regime/per-size/per-adduct results with sample sizes; invalid/duplicate rates; complementary failure evidence; bounded runtime; decision ledger. | Meaningful unresolved systematic failure or evidence that the favored policy is brittle. | Validate an independent RL alternative or reject that route. Do not substitute aggregate MRR for this decision. |
| 5. Full submission validation | Exact packaging, every ID once, legal candidate count, complete offline execution within nine hours with measured reserve, successful scoring, explicit final selection. | Runtime/format/provenance failure or unresolved contradiction with strongest evidence. | Repair and recheck if time permits. No submission is authorized by this audit request. |

For uncertainty, count molecules rather than spectra as independent evaluation units, and account for related chemical families or acquisition groups when relevant. Set a smallest worthwhile gain and an adequate group size before examining results. Do not treat resampling as a guarantee: it represents the sampled population, not unknown class proportions or every future shift.

For ranks 1 to 10, the missing evidence is an actual eligible RL submission plus independently confirmed absolute local performance, execution success, and survival across relevant exposure/chemistry regimes. Current public proximity is supporting evidence only. There is no defensible private-rank probability or promise from the available evidence.

## Handoff to Agent 4

Independently review the integrated final draft after the parent incorporates these findings. Check that it:

- distinguishes refreshed 18 October official observations from 17 October account/local snapshots and unmeasured engineering judgments;
- preserves the ten-versus-seven adduct and 18-versus-20 column documentation discrepancies without inventing actual file contents;
- separates valid RL formulation from proven practical fit, and does not require pretrained weights;
- keeps exact scorer-equivalent reward, answer isolation, per-regime validation, matched inference controls, uncertainty, and runtime gates;
- limits OMG to the inspected formula/mass reward and hybrid pipeline evidence;
- retains rule exceptions and exact artifact provenance, without recommending non-RL models;
- treats two final submissions as separately evaluated alternatives;
- uses approximately 58 days remaining at the checked time, removes unsupported stage-duration promises, and does not claim any experiment or performance result.

The review sequence should end with corrections and clearly stated unknowns. Another review does not turn missing empirical evidence into measured support.
