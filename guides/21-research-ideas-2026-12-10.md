# Enveda CASMI 2026: research for a large gain (10 December)

**Bottom line:** no idea is proven to give a large gain in the 4 days left. 1 new kind of evidence is not in the 0.531 stack: the source organism of each candidate (taxonomy). The first step is 2 leaderboard probes. They measure how much score any re-ranking of the current lists can add.

Written on 2026-12-10 at about 17:00 UTC. Deadline: 14 Dec 23:59 UTC. Team best: 0.531. Gold line: 0.548. Rank 1: 0.578 to 0.591.

## 1. What the past tests tell us

| Type of change | Examples | Public result |
|---|---|---|
| New outside knowledge | VT virtual structures, LOTUS backfill, library additions | Gains (VT about +0.011) |
| Our own models, trained on the competition data | M0 v2 GLACIER, our isomer scorer, DreaMS reorder | Losses (-0.044, -0.005, -0.058) |
| Settings ("knobs") | Popularity weight, swap cap, rank-2 hedges | 0 gain in 8 tries, or a loss |

Rule from this table (a guess, not proven): add outside knowledge that the stack does not have. Do not add more scorers trained on the competition data.

## 2. Research results (2026 papers and repos)

| Source | Main point | Use for us |
|---|---|---|
| [MS-AGG, arXiv 2611.40614](https://arxiv.org/abs/2611.40614) | A learned ranker (LambdaMART) on many scores gives +5.5 to +9 points of top-1 over fixed fusion. A fixed equal-weight fusion gets WORSE when more features are added. | Explains L46: our scorer as a 7th fixed-weight term lost. A learned ranker needs labelled data like the hidden test. We have only 251 timsTOF natural-product molecules. |
| [Audit of 2-stage retrieval, arXiv 2611.28096](https://arxiv.org/abs/2611.28096) | Candidate lists alone (no spectrum) keep much of the accuracy. Rank-1 errors cluster by molecule. Mass-feasibility features add +2.5 points of top-1. | The stack already has fragment and mass checks. Priors matter a lot. |
| [Objective mismatch, arXiv 2602.16507](https://arxiv.org/abs/2602.16507) | Train for retrieval (contrastive loss), not for fingerprint similarity. | Only for new scorers. Low value now. |
| [MSAlign, arXiv 2605.19752](https://arxiv.org/abs/2605.19752) | Best formula-split retrieval in 2026 (top-1 61.3 vs GLACIER 49.9). | Same type as our scorer, which lost on the board. Do not add now. |
| [ModiFinder](https://pypi.org/project/modifinder/) (JASMS, PyPI 1.5.6) | Finds the atom that carries a modification, from a known analog spectrum. | Can choose which derivative to propose for molecules in no database (class 3). Too long for 4 days. |
| [TIMA](https://github.com/taxonomicallyinformedannotation/tima) and [LOTUS](https://doi.org/10.7554/eLife.70780) (CC-BY-4.0) | Re-rank candidates by the source organism: candidates known from the same plant family as other molecules in the sample get a bonus. | **Not in the 0.531 stack.** The stack has a TAX switch only in the VT tier, and it is OFF (VT_CFG has no TAX key). |
| Competitor repos on GitHub | Retrieval + LightGBM ranker, popularity and natural-product priors, class 3 derivative "hedge". | Ideas only. Do not copy code from other teams before 14 Dec (rule risk). |

Reddit and LinkedIn: no useful posts found. Blogs: only the competition launch news.

Checked and dropped:
- Ion mobility (CCS): the test file has no ion-mobility column.
- Rare adducts: in the visible test file, only 4 of 400 molecules have no [M+H]+, [M+Na]+ or [M-H]- spectrum.
- More spectral libraries: the training data already has `pluskal_ms2` (46,825 structures) and `gnps`; the stack has GNPS and MassBank matches.
- Duplicate or short lists: the stack already removes tautomer duplicates and fills lists to 25 (outsider and LOTUS fill).

## 3. Experiments, best first

| # | Experiment | Stage | Possible gain | Cost | Risk |
|---|---|---|---|---|---|
| P1 | Probe "top1": keep only rank 1 | Measure | None (information) | 1 slot, no new code risk | None to the score |
| P2 | Probe "drop1": remove rank 1, ranks 2-25 move up | Measure | None (information) | 1 slot | None to the score |
| E1 | Taxonomy re-rank (TIMA idea) on ranks 1-25, rank 1 changes only with a large margin | Ranking, all classes | About 0 (premise check failed, section 6) | Stopped | - |
| E2 | Learned ranker (LambdaMART) in place of the fixed fusion | Ranking | Large in the paper (+5 to +9 points top-1) | 2 days | High: no good labelled data |
| E3 | Class 3 derivatives with modification-site choice (ModiFinder) | Candidates | Unknown | 3 days or more | High: time |

How to read P1 and P2 (base score M = 0.531):
- tail = M - top1. This is what ranks 2-25 give now.
- P2 (share of molecules 1 swap from rank 1) is about 2 x (drop1 - tail).
- The best possible re-ranking gain is about (share with the answer in ranks 2-25) x (1 - its current value). If top1 is about 0.50, re-ranking has little room, and only new candidates (recall) can give a large gain.

Premise check for E1 (offline, about 1 hour, needs the LOTUS file, CC-BY-4.0, from Zenodo; result in section 6):
1. Get the plant family of each of the 251 `enveda-np-examples` molecules from LOTUS.
2. If many of them share a few families, the hidden test probably does too. Then build E1.
3. If they spread over many families, stop E1.

## 4. Built today (pushed 10 Dec 17:47 UTC)

- `src/tools/make_probe_p531.py` makes `notebooks/casmi-p531-probe-top1` and `notebooks/casmi-p531-probe-drop1`.
- Each is the public 0.531 notebook plus 1 last cell. The pipeline does not change. An empty list gets "C" (methane), which scores 0.
- The cell was tested on a small file: correct output for both modes.

## 6. Result of the E1 premise check (10 Dec, offline)

Script: `src/tools/e1_premise_lotus.py`. Data: LOTUS frozen 2026-04-13 (`260413_frozen_metadata.csv.gz`, 86 MB, Zenodo record 19360665, CC-BY-4.0, md5 checked). Output: `data/work/e1_premise/summary.json`.

- 202 of the 250 `enveda-np-examples` molecules (81%) are in LOTUS with a plant family.
- They sit in big, well-studied families: the top 3 families cover 60% of them, against 24% for random LOTUS molecules.
- The key test ranks each molecule against its LOTUS isomers (same formula, all known natural products; median 21 isomers, 186 molecules):

| Ranking rule | MRR | Rank 1 share |
|---|---|---|
| Random order | 0.24 | 0.04 (expected) |
| Popularity only (number of plant families that report the molecule) | 0.721 | 0.57 |
| Family match with the other np-example molecules | 0.677 | 0.54 |
| Family match divided by popularity | 0.211 | 0.07 |
| Popularity + family match (best of 7 weights) | 0.731 | 0.60 |

**Decision: stop E1.** The family signal is almost all popularity: a well-known molecule is reported from many families, so it matches any family list. After the popularity effect is removed, the family match is no better than random. On top of popularity it adds at most +0.010 MRR, and that number is optimistic (best of 7 weights on the same 186 molecules). The 0.531 stack already has popularity priors.

Proven: the numbers above, on the np-example molecules. Not proven: that the hidden test behaves the same way.

## 7. Result of the 2 probes (12 Dec)

Scores: top1 = **0.488**, drop1 = **0.078**, full stack = 0.531. Script for the limits: `src/tools/probe_math.py`. The molecule counts use about 125 public molecules.

| Place of the right molecule | Share (min to max) | Molecules of about 125 |
|---|---|---|
| Rank 1 | 48.8% | 61 |
| Rank 2 | 4.6% to 7.3% | 6 to 9 |
| Ranks 2 to 25 | 9.5% to 34% | 12 to 42 |
| Not in the list | 17% to 42% | 22 to 52 |

What this shows:
- If every rank-2 answer moves to rank 1 with no error, the gain is +0.023 to +0.036. The best score from this step alone is about 0.567.
- Rank 1 is right about 7 to 11 times as often as rank 2. A swap must be right far more often than a coin toss, or it loses score.
- A gain to 0.550 (gold line on 12 Dec) needs a net 5 correct swaps of the 6 to 9 that are possible. That is not realistic with the present signals.
- Many answers are low in the list or not in the list. A large gain must come from new candidates or from a much better ranker, not from rank-1 swaps.

Limit: these numbers come from the public part only. The private part can differ.

## 8. The change that follows from the probes (12 Dec, WAN)

**What we learned:** when rank 1 is wrong, the right molecule is usually not in our list at all. The best estimate is 38% missing against 13% at ranks 2-25. The estimate uses the rank shape of our practice set. The proven range for "missing" is 17% to 42%.

**The gap:** the 0.531 notebook makes new molecules from similar known ones (the analog channel). For the "weak group" (no library match, positive spectra only) its last step removes them again.

**The change:** `notebooks/casmi-p531-wan`. It puts 5 new analog molecules at ranks 6-10 of the weak lists. Ranks 1-5 and all other lists stay the same.

| Check | Result |
|---|---|
| 85 natural products that we hid from the library | the right molecule is in the top 5 analogs for 58% |
| Cost on the practice set (synthetic molecules) | -0.0010 (0 up, 6 down) |
| Largest possible cost on the public board (`src/tools/weak_math.py`) | -0.0025 |
| Expected public gain | 0 to +0.005, a guess |

Limit: the 58% is too optimistic for the hidden test. The same analog code gave other teams only about +0.005 in total.

**Result of the 12-model test (12 Dec, 19:17 UTC):** `casmi-p532-n12` (59751084) scored 0.532. Its public base also has 0.532, so the 12-model vote adds nothing. This is the same result as all other rank-1 swap tests. Decision: stop the rank-1 swaps.

**Result of the analog insert (13 Dec, 17:38 UTC):** `casmi-p531-wan` (59802242) scored 0.531, the same as its public base. It shows no gain and no loss on the public part. It stays a candidate for the finals, because it has no neon models.

