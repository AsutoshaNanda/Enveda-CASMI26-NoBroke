# The winning plan: attack the rival plans, then improve round by round

**Bottom line:** we do not invent a new pipeline. We take the strongest rival plan (the public 0.509 pipeline), find its weak points with our validation, and attack only those weak points. Each round of the champion-challenger loop tests 1 idea. An idea that wins becomes the new champion. An idea that loses gives a lesson, and the lesson changes the process.

Written on 2026-11-27. Code: `src/valid/` (`run`, `weakness`, `loop`). Logs: `logs/champion.json`, `logs/challenger-queue.csv`, `logs/lessons.md`.

## 1. The rival plans and their weak points

| Rival | Who | Strong point | Weak point (evidence) | How we use the weak point |
|---|---|---|---|---|
| R1 "copy and tune" | Most of the 772 teams at 0.509, and the 0.51x copies | A strong base (0.509) | They tune on about 125 public molecules. 1 molecule is about 0.004. Our test (lesson L2) shows that a worse change can show +0.007 on a public-size board. | We tune only on 100 simulated private boards. We select robust changes, not lucky ones. |
| R1 | the same | — | Equal outputs give equal private scores. Equal scores go in order of submission time. | A plain copy cannot win. We need real changes. |
| R1 | the same | — | The virtual-structure layer can break the Class 3 rule (thread 761952, no answer). | 1 of our 2 final selections has no virtual-structure layer. |
| R1 | the same | — | In the "weak group", the answer is at rank 1 or missing. Re-ranking gives 0.000. | Our weak-point report splits "order" points from "recall" points. Recall ideas (Q06, Q10) attack this group. |
| R1 | the same | — | Some attached datasets hold random demo weights (thread 761171). | Phase 3 checks each of the 16 inputs. |
| R2 "top 10" | Teams at 0.527 to 0.562 | Methods that are not public, probably better models and candidates | Not known. A guess: the private part (69%) can change their order, and the final rules check can remove teams that use data that is not allowed. | We cannot copy them. We stay fully within the rules, and we choose robust changes. |
| R3 "our own new methods" | Us (M0, M1) | New ideas that no public notebook uses | Not proven. Costly in GPU time. Some public models saw our practice structures, so the practice level is too high. | Time boxes and kill rules for each idea. Compare in pairs only. |
| R4 "more virtual structures" | Copies of the 0.509 layer | More candidates | The same rule risk. More candidates can also add noise. | Test on edge_absent3 and on the class 3 slice before we accept. |

## 2. The winning formula

1. **Base:** the public 0.509 pipeline (rival R1). Queue item Q01 measures it on our practice suites. It then becomes the champion.
2. **Attack R1's weak points:** calibrate its settings on private-size boards (Q04, Q05, Q09), and add recall for the weak group (Q06, Q10).
3. **Add what no rival has:** M0 (GLACIER tuned on timsTOF) and M1 (a reader trained on simulated spectra), within their time boxes.
4. **Defend:** 2 final selections (with and without the virtual-structure layer), a full rules check, and the Kaggle format check before each submission.

## 3. The process: 1 round of the loop

| Step | Command or file | Rule |
|---|---|---|
| 1. Find the weak points of the champion | `python -m valid.weakness --method CHAMPION` | Work on the slices with the most lost points. |
| 2. Pick the challenger | `python -m valid.loop --status` | Take the open item with the best value = expected gain × chance of success ÷ hours. |
| 3. Build it within its time box | the queue column `time_box_hours` | If the time box ends, stop and log it. |
| 4. Test it | `python -m valid.loop --challenge NAME --queue-id QXX` | Full tier: 5 draws, 7 edge suites, 100 private boards. |
| 5. Decide | automatic | ACCEPT: P(gain > 0) of 90% or more by structure resampling, no class loses more than 0.01, no edge suite loses more than 0.01. |
| 6. Learn | `logs/lessons.md` | Write what we learned. Each lesson must change a setting, a check, a rule or the queue. |
| 7. Update the queue | `logs/challenger-queue.csv` | Change the chance and cost of similar ideas, using the result. |

**Every 3 days:** read all lessons. Change the rules of the process. Remove queue items that lessons proved weak.

**Efficient use of time:**
- GPU work (M0 on Colab, Q01 on Kaggle) runs in the background. The fast calibrations run at the same time on this computer.
- Cheap items with a high value go first. Expensive items (M1) start only if a cheap check passes, for example "the cosine rises".
- Each idea is 1 change only. 2 changes in 1 test cannot show which change helped.

## 4. The queue today (all numbers are guesses until tested)

| Order | Item | Why this order |
|---|---|---|
| 1 | Q01: the 0.509 pipeline on the practice suites | All later items need the real champion. |
| 2 | Q04, Q05, Q09: calibrations | Cheap (2 to 4 hours). They attack the public-board tuning of R1. |
| 3 | Q07, Q08: peak filters | Cheap. They also apply to our own models. |
| 4 | Q02: M0 (Colab) | It runs in the background from the start. Its kill rule is the cosine check. |
| 5 | Q06, Q10: recall for the weak group | These attack the largest lost points, but the chance of success is low. |
| 6 | Q03: M1 | The largest possible gain, but the highest cost. Start it only if M0 passes its cosine check. |

## 5. Is this approach good? An honest check (27 Nov)

**Yes, with 4 limits.** It attacks the main risk (public-board noise), and it uses standard, sound statistics. It does not create points by itself; the ideas create the points.

| Limit | Status |
|---|---|
| The practice set may not match the hidden test. | Open. Gate 2 needs 2 real board scores. |
| Many tests on the same structures can pass an idea by luck. | Fixed: a sealed final exam of 400 new structures (L9). |
| The 100 boards are not 100 independent tests. | Fixed: structure resampling is the main rule (L12). |
| There is time for only about 5 to 10 rounds with the slow pipeline. | Open. The queue order by value is the defense. |

During this check, the process found 3 more faults in itself (L10, L11, L12) and fixed them.

## 6. What the loop already proved (test rounds, 27 Nov)

- The champion is the test method `libsearch10`. Expected practice score 0.249 under the guessed class mix.
- The challenger `libsearch3` was rejected: -0.006, P(gain > 0) = 0%. It also lost on the shift and single-spectrum suites.
- The reverse test was accepted: +0.006, P(gain > 0) = 100%. The sealed set confirmed it (+0.009). So the rule can pass a real gain and stop a real loss.
- Its weak-point report: 97% of the lost points are "recall" points. The answer is not in the list at all.
- 8 lessons are in the log. 2 of them came from faults that the process found itself (L1 a leak, L8 a hidden error).

## 7. What is not done, and the risks

- **Q01 is not done.** The 0.509 pipeline needs about 6 hours on a Kaggle T4 for 400 molecules. Our suites have 1,250 molecules. Next step: make a 400-molecule version of the suites for slow methods. Group A gets all of its 250 molecules.
- The practice level is too high for public models that saw our structures. The pairs still work.
- The class mix is a guess until Gate 2. Gate 2 needs 2 real board scores, and those need your yes to submit.
- The chances and costs in the queue are guesses. The loop corrects them after each round.
