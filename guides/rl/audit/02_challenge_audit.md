# Agent 2: challenge audit

Completed: 18 October 2026. Scope: challenge the original RL assessment and [Agent 1's audit](01_source_audit.md). No modeling code, experiments, installations, submissions, or rule acceptance were performed. Proposed tests below have not been run.

## Decision

There is a valid way to formulate a computational RL task here. That does not establish that RL is an effective or affordable competition strategy. Confidence is high in that distinction. Competitive suitability and completion within the available resources remain unproven. The existing evidence supports a bounded feasibility investigation, not a commitment to an RL build or a rank forecast.

Agent 1 correctly repairs the original claims about mandatory pretrained weights, one-step RL, zero-reward interpretation, arbitrary seed counts, and unsupported calendar estimates. Its remaining material gaps are validation across novelty regimes, the precise reward interface, credit across an ordered list, fair attribution, and the difference between an available RL component and an end-to-end RL-only solution.

## Evidence status and access limits

- On 17 October, my web search extraction independently exposed the official [data description](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/data) and [overview/evaluation](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/overview). Direct page opens were empty. Search indexing is not a guarantee of live page freshness.
- On 18 October I read Agent 1's saved audit and inspected the authors' OMG repository and reward code. The in-app browser was unavailable. Direct rules and organizer-discussion extraction had returned empty content or errors. I did not repeatedly retry or independently verify the full rules or metric v14 implementation today.
- Agent 1's exact rule clauses, leaderboard values, account status, and metric implementation details remain its **17 October snapshot**. There is no conflicting evidence here, but they must not be relabeled as fresh observations by Agent 2. The deadline snapshot is 14 December 2026, 23:59 UTC, or 15 December, 05:29 IST. Any remaining-day figure must use the current date, 18 October, and the actual clock.
- No dataset contents, policy performance, hardware, quotas, or timing have been measured. Files created for this audit mean the project folder is no longer empty. Its earlier emptiness says nothing about work stored elsewhere.

## Ranked issues and decisions

### 1. The policy could receive answer information through the environment

**Priority:** critical before implementation. **Type:** engineering risk, not an observed defect.

**Evidence:** Agent 1 says spectra plus a partial molecule can be state, and training labels can supply rewards. That is incomplete. The [official test columns](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/data) omit structure, formula, and label-derived precursor error. The original design does not specify whether rewards, success termination, or answer-derived action restrictions affect later guesses.

**Correction:** Separate the private training answer and reward calculator from everything the deployed policy sees. State must also account for previous guesses, list position, remaining budget, and any history that changes legal actions. Training correctness must not change the next observation, allowed actions, stopping rule, or later-guess decisions. Labels may change learning updates between training episodes; that is the purpose of training. They must not provide a hidden oracle while producing a submission list.

**Decision changed:** An apparently successful simulator result is invalid if the deployed policy lacks any input that enabled it.

**Smallest next check:** Write the data-flow contract now. A later implementation check should freeze weights and random choices, hold spectra fixed, change only the private answer, and confirm that the complete generated list stays identical before learning updates. This is a proposed check, not a run result.

### 2. A 25-guess terminal reward is not yet a buildable learning design

**Priority:** critical feasibility gap. **Type:** mathematical deduction plus unknown empirical difficulty.

**Evidence:** The [official metric](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/overview#evaluation) rewards only the first correct guess, with value 1 divided by its position. It gives no structural partial credit. The original plan constructs up to 25 whole molecules before assigning this reward.

**Correction:** Define how reward reaches the actions responsible for success. Under a plain terminal-reward policy-gradient estimator, a batch with all zero returns contains no positive task-success signal. Entropy or other added terms can still update the policy; zero observed successes do not prove mathematical impossibility. Twenty-five long constructions can amplify the search and credit problem. A full-list episode is one design choice, not a competition requirement.

For an append-only list, let R_i be reciprocal rank after i guesses. Reward increments R_i minus R_(i-1), summed without discounting, equal the final R_25. This is an exact decomposition, not a measured remedy for sparse reward. Rewarding every matching duplicate, using an arbitrary discount, or adding unexamined formula/length bonuses changes the objective. A later correct guess after an earlier correct guess has zero marginal score.

**Decision changed:** Do not declare the environment ready merely because a reward function exists. Learnability and objective alignment remain open gates.

**Smallest next check:** Specify the return, stopping rules, and credit assignment on paper for first-hit ranks 1, 2, and 25, no hit, and duplicates. After separate authorization, measure successful-reward frequency and learning on a small reachable task. Keep any shaping signal separate from exact held-out MRR and test whether its gains transfer.

### 3. Grouping every molecule out of training covers only part of the real task

**Priority:** high. **Type:** verified task fact plus validation recommendation.

**Evidence:** The [data page](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/data) explicitly includes molecules with public spectra, known structures without public spectra, and novel structures, with hidden proportions. Agent 1's grouped-structure recommendation is right for unseen-structure testing but does not fully represent the first two settings.

**Correction:** Use distinct validation regimes for the same RL route: independent spectra of known structures; withheld labeled spectra where structure exposure is declared; and entirely withheld identities or chemical families. In the first regime, public training spectra of the same molecule can be legitimate. Exact duplicates and the same experimental acquisition crossing the split are still invalid. In the novel regime, remove equivalent identities from all policy training, reward tuning, and accessible answer-derived assets. Use scorer-equivalent identity grouping. A withheld-family set remains a proxy for true novelty.

**Decision changed:** A policy that works on known molecules must not be rejected solely for not generalizing to unseen molecules, nor promoted as novel-molecule evidence. Blanket separation can hide a real strength; blanket overlap can manufacture one.

**Smallest next check:** Write an exposure table for each validation regime: what spectra, structures, weights, rewards, and configuration selection have seen. Do not invent the hidden regime weights or collapse results into one purported hidden-test score.

### 4. Sequential construction is valid RL, but does not establish an RL advantage

**Priority:** high. **Type:** conceptual correction and engineering recommendation.

**Evidence:** Agent 1 correctly says that constructed transitions need neither a laboratory nor logged action histories. However, the competition provides fixed inputs and evaluates a final answer list. No inspected source supplies an active measurement interface.

**Correction:** A construction policy can make real sequential decisions because each action changes later choices. This is a computational environment, not new physical evidence. Its reward-trained one-step counterpart can also be a contextual bandit, meaning one decision per reward. Neither label proves superiority. Generating fresh construction trajectories from a known simulator is also different from learning only from a fixed log of past behavior; calling it offline RL merely because spectra are fixed would obscure that distinction.

**Decision changed:** Retain RL as formally possible, but keep the claim of practical value unresolved. No non-RL alternative is needed to establish this limit.

**Smallest next check:** Identify the exact sequential dependence the chosen policy exploits, and compare the claimed RL mechanism with an appropriate simpler RL ablation at equal evaluation and compute budgets. This must be a targeted comparison, not a requirement to build many methods.

### 5. The frozen-policy control is useful but its interpretation was too broad

**Priority:** high. **Type:** experimental-design recommendation.

**Evidence:** Agent 1 correctly limits the frozen comparison to an update effect. The original plan would nevertheless accept any held-out gain over identical starting weights without defining reward, exploration, or computation controls.

**Correction:** A frozen starting policy is a valid reference for whether training helped. It is not evidence that a particular RL component is responsible, that the same compute could not yield comparable gains through another RL setting, or that the final score is competitive. Evaluation sampling and all non-policy changes must be matched. If the claim concerns reward shaping or multi-step state, ablate precisely that feature within RL. A negative-control reward can diagnose suspicious learning but is not a competitive baseline.

**Decision changed:** Narrow the claims supported by each comparison. Do not impose a non-RL benchmark, which would violate the requested scope.

**Smallest next check:** Predeclare one testable RL claim, a paired control, an evaluation budget, and the minimum improvement worth its compute. Freeze the confirmation set before choosing settings. Repeated seeds measure training variation; resampling molecules measures evaluation-set uncertainty. Neither substitutes for the other, and neither measures the unknown hidden distribution.

### 6. From-scratch RL is allowed, but neither reviewer has demonstrated a viable cold start

**Priority:** high. **Type:** corrected assumption plus unknown.

**Evidence:** Agent 1 is right that pretrained weights are optional. The original hard stop when no reusable policy exists was unjustified. Conversely, saying that random initialization is possible does not show that rare exact-match rewards can teach molecular construction within the budget.

**Correction:** Treat initialization as a design choice with separate provenance and learning-cost checks. A valid-action mask or a bounded RL curriculum can be considered within RL, but neither guarantees useful exploration. Do not quietly rely on a separately trained non-RL predictor or ranker to fill the missing function.

**Decision changed:** Replace the mandatory-pretraining gate with a measured route-specific learning-and-cost gate. A cold-start failure rejects the tested configuration, not all RL.

**Smallest next check:** State how the first informative rewards can arise, what legal actions can reach, and what limited diagnostic would distinguish a reward bug, an unreachable answer, and inadequate exploration. Budget that diagnostic before a full build.

### 7. OMG supports a narrower claim than the earlier discussion might suggest

**Priority:** high if used to justify the route. **Type:** verified source-code reading plus applicability limit.

**Evidence:** The [authors' README](https://github.com/HassounLab/OMG) splits generation and ranking and requires Formula in custom inputs. I checked the potentially misleading [OMGmass reward component](https://github.com/HassounLab/OMG/blob/main/comp_custom_OMGmass.py): it takes both formula and mass and tests both. The [formula component](https://github.com/HassounLab/OMG/blob/main/comp_custom_OMGformula.py) rewards formula-related properties. Neither is the competition's exact structure reward. The [generation script](https://github.com/HassounLab/OMG/blob/main/src/step1.py) configures transfer-learning epochs and RL stages, including formula-related stages. These files were read, not run.

**Correction:** Agent 1's formula requirement survives this challenge. But the stronger missing point is that successfully optimizing known formula/mass does not establish learning to identify the correct structure from spectra with exact MRR reward. An entire hybrid system's score cannot be assigned to its RL part. The presence of a mass-named file does not provide a formula-free ready route.

**Decision changed:** Keep OMG as evidence that related RL components exist. It cannot certify an eligible, practical, RL-only CASMI solution, and no performance transfer is established.

**Smallest next check:** List every input and output of any reused RL component, the reward it actually optimizes, and how its ranked list would be produced within the RL-only scope. Audit exact artifacts and their training provenance. Stop considering a dependency if a required function cannot be supplied under the scope and budget.

### 8. Action restrictions can silently make relevant answers impossible

**Priority:** high. **Type:** engineering risk grounded in documented inputs.

**Evidence:** The [data page](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/data) describes several adducts and a wide mass range. The test formula is unavailable. The original answer says to restrict chemically invalid actions but leaves the supported chemistry unspecified.

**Correction:** Valid chemistry and a reachable competition answer are different requirements. Fixed atom vocabularies, unsupported charges or ring actions, short horizons, true-formula restrictions, and overly tight observed-mass restrictions can exclude answers before learning begins. Data-reported precision does not establish an error-free constraint for every record.

**Decision changed:** A high validity rate can coexist with guaranteed zero recovery for excluded structures. Such failure requires a supported RL alternative or rejection of the affected route.

**Smallest next check:** Define reachability by chemistry and size, and plan an audit against labeled structures. Report unsupported identities explicitly. Check mass constraints with only deployment-available inputs; do not use label-derived correction fields. The first implementation must inspect actual schema because documentation headings are not a schema guarantee.

### 9. Unknown hardware makes the calendar plan non-actionable

**Priority:** high. **Type:** resource unknown and arithmetic deduction.

**Evidence:** The [submission execution limit](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/overview#code-requirements) is nine offline hours. It does not guarantee accelerator type, training quota, memory, or budget. Agent 1 correctly identifies the earlier 17-to-31-day schedule as unsupported.

**Correction:** Separate training once from adapting a policy separately for each hidden molecule. Both can be called RL, but they have different execution costs and reward availability. For the host's approximate 400-molecule test size, nine hours divided by 400 is approximately 81 seconds per molecule on average, including all overhead. This is a planning envelope, not an enforced per-molecule limit or a timing measurement. Parallel processing and uneven molecule costs alter scheduling, not the total cap.

**Decision changed:** Do not state that a complete prototype or competitive build fits merely because roughly eight weeks remain. Do not import research-script iteration counts as an estimate of runtime.

**Smallest next check:** Inventory available resources and specify the inference computation first. Only later, after authorization, time representative small and large cases, including loading, spectra aggregation, reward work, generation, and output. Estimate the full run from these observations, with a repair reserve. Stage durations must remain unknown until then.

### 10. Safety and rank gates need decision rules that do not overreact to noise

**Priority:** medium to high. **Type:** statistical and selection recommendation.

**Evidence:** Agent 1 rightly rejects automatic catastrophe claims from tiny subgroups and public top-10 thresholds as necessary or sufficient. Neither assessment defines how failures or uncertainty alter selection.

**Correction:** Specify the important failure conditions and minimum informative group sizes before inspecting outcomes. Report each RL policy's per-molecule failures and whether an independently checked RL alternative actually covers them. A small positive aggregate confidence interval cannot excuse a meaningful systematic zero. Conversely, zero successes in a handful of cases is insufficient to establish systematic zero. More seeds alone do not fix repeated reuse of the same confirmation data.

Public scores are selection feedback even when they are not gradient rewards. Choosing many settings after viewing them can overfit. Keeping two final submissions preserves two alternatives; it does not combine them into a per-molecule hedge. Any combined policy or routing rule is a new deployed system and needs its own validation.

**Decision changed:** Use a decision ledger with absolute scores, paired changes, failure coverage, costs, and evidence quality. Keep a lower public-score RL policy only when there is independent evidence for its complementary value. Do not assign a private-rank probability from current scores.

**Smallest next check:** Predeclare the confirmation and leaderboard-use policy, failure triggers, and selection criteria. Explicitly mark the public figures in Agent 1's report as a dated reference until refreshed.

### 11. Provenance and licensing must remain artifact-specific

**Priority:** high before adopting external components. **Type:** source-verification limitation and practical recommendation.

**Evidence:** Agent 1 records a named NIST exception, derivative-training requirements, winner licensing, and sharing rules from the official [rules](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/rules) and [host clarification](https://www.kaggle.com/competitions/enveda-CASMI26-molecule-id-mass-spectra/discussion/749217). I could not independently read those full sources on this resumed turn.

**Correction:** Do not broaden those records into claims that all NIST mentions are prohibited or that public code alone establishes weight eligibility. Code license, data permission, weight provenance, offline dependencies, and winner deliverables are distinct questions. A winner license should not be paraphrased as permission to relicense every third-party dependency. There is no verified external artifact approved for this route yet.

**Decision changed:** Eligibility remains conditional for every proposed external policy or reward component. No claim of a rules breach is supported merely by a dataset name appearing in a repository.

**Smallest next check:** Preserve the exact clauses and named exceptions in a provenance table before adopting an artifact. If the full rule text cannot be read, keep the relevant eligibility conclusion open instead of replacing it with a generic Kaggle rule.

## Handoff to Agent 3

1. Recheck the boundary between what is proven possible and what is demonstrated useful. The revised verdict must not accidentally turn the constructed-environment argument into evidence of competitive fit.
2. Verify the proposed reward decomposition mathematically, including the undiscounted and append-only conditions. Confirm that the answer-swap leakage check freezes weights and applies before training updates.
3. Resolve whether the validation plan represents known structures as well as unseen ones without claiming the hidden mixture is known.
4. Confirm that any reference to OMG stays limited to its inspected components and different reward. Its mass component still requires formula.
5. Preserve Agent 1's exact-rule and metric-code observations as dated source evidence. I have not independently refreshed those clauses, the leaderboard, or account status on 18 October.
6. Remove calendar promises, mandatory pretrained weights, unconditional subgroup-zero rejection, and any promise of rank 1 to 10. Keep a concrete resource-and-environment specification as the immediate action. No training should start under the current instruction.

The smallest immediate authorized action is a written environment, reward, validation, and resource specification that resolves the above unknowns. It does not require writing modeling code or running an experiment.
