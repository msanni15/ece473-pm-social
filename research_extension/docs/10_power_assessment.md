# Statistical power assessment

> **Status update (Dec 15, 2026):**
> - The 202 NBA test games have since been evaluated **once**, for the pre-specified hypotheses, under `config/final_holdout_spec_APPROVED.json` (`docs/15_final_holdout_results.md`).
> - Statements below about the test games, and paths to review files, describe the state when this document was written. The current human-validation package is `review/human_validation/`.
> - The master summary is `MASTER_RESEARCH_SUMMARY.md`.

**Method** (`code/phase1_power.py` → `results/phase1/power/`):
- **Data:** the corrected November evaluation (all corrections, 34 test games), using each game's paired squared errors.
- **Resampling:** whole test games are resampled with replacement for sample sizes G = 34 … 368, with 4,000 draws per G.
- **Detectable effect:** the minimum detectable effect (MDE) is (z₀.₉₇₅ + z₀.₈₀) × SE(G) = 2.80 × SE, for a two-sided 5% test with 80% power.

**Assumptions:**
- Future test games resemble the November games in how much they vary from one another.
- The model is fitted once on the training games.

## 1. Minimum detectable change in forecast error (% of pooled RMSE)

**Bluesky increment (M3 vs M2), the primary comparison for every later experiment:**

| Test games | 1 min | 5 min | 15 min |
|---:|---:|---:|---:|
| 34 (original test) | 0.21% | 0.31% | 0.92% |
| 66 | 0.14% | 0.23% | 0.67% |
| 84 (proposed validation) | 0.13% | 0.20% | 0.59% |
| 110 (pre-registered core test) | 0.11% | 0.17% | 0.52% |
| 150 | 0.09% | 0.15% | 0.44% |
| 250 (proposed test) | **0.07%** | **0.11%** | **0.34%** |
| 368 (all candidates) | 0.06% | 0.09% | 0.28% |

**Market + game vs no change (M2 vs M0):** 1.6% at 34 games, 1.0% at 84, 0.60% at 250.

**What this means:**
- **Original test:** the 34-game test could reliably detect a Bluesky improvement only if it exceeded about 0.21% (corrected data; 0.39% with the original features).
- **Observed effects:** the corrected estimates are +0.10% (1 min), −0.04% (5 min) and −0.40% (15 min). All are inside their intervals.
- **With 250 test games:** an improvement of 0.07% or more at 1 minute would be detected 80% of the time. Effects as small as the current 5-minute estimate (0.04%) would still go undetected.
- **More games narrow the interval; they don't create significance.** If the true effect is near zero, a larger test should simply give a tighter interval around zero, which is itself informative.
- **Practical significance:** a 0.07% reduction in RMSE is economically negligible for a forecaster, because last-trade prices move in one-cent ticks. A sample large enough to detect it does not make it practically important.

## 2. Coverage of rarer information events
**What counts as an event here:** these are **keyword candidates**, not verified events. Counts are from the 66 original games, using standardised queries, relevance-retained posts, and observable time inside the game.

| Candidate type (per 66 games) | Count | Per game | Expected at 250 games | Expected at 368 |
|---|---:|---:|---:|---:|
| All in-game posts | 9,182 | 139 | ~34,800 | ~51,200 |
| Availability / lineup / injury keywords | 429 | 6.5 | ~1,625 | ~2,390 |
| Original injury-keyword pattern | 246 | 3.7 | ~930 | ~1,370 |
| "Breaking" / "report" / "sources" style | 108 | 1.6 | ~410 | ~600 |
| Games with ≥1 availability-keyword post | 61 / 66 | — | — | — |
| ESPN scoring plays (comparison) | 7,692 | 117 | ~29,100 | ~42,900 |

**Event-study MDE.** The outcome is the move in log-odds over the 5 minutes after the event, compared with one matched control minute per event. In-game standard deviations: 0.43 for absolute moves and 0.54 for signed moves.

| Events | MDE, absolute 5-min move (log-odds) | MDE, signed 5-min move |
|---:|---:|---:|
| 108 ("breaking" candidates, 66 games) | 0.16 | 0.21 |
| 410 ("breaking" candidates, 250 games) | 0.08 | 0.11 |
| 1,625 (availability candidates, 250 games) | 0.04 | 0.05 |

**Total games vs eligible events.** These are not the same thing:
- most candidate posts will not be genuine new information;
- the 66-game human review found only **3 of 100** posts flagged as novel, and none was verified as first publication.

**If genuinely new announcements are about 1 in 50 candidates:**
- 250 games would yield roughly 30–35 verified events;
- the MDE for the signed 5-minute move would then be about 0.37 log-odds, roughly 9 percentage points at a 50% price;
- only large market reactions would be detectable.

**Requirement for the novelty and timing experiments:** a verification step with human-labelled event lists, and pre-registered event definitions. Their power depends on the number of **verified** events, not on the number of games.

## 3. Implications for the split
**Proposed split:** 66 development / 84 validation / 250 test.
- **Benchmark comparisons:** the test half-width is about 0.05% (1 min), 3× tighter than the original test.
- **Rare-event experiments:** these will remain under-powered unless verified events are much more frequent than in the pilot review. Plan to report them as estimates with intervals, not as tests expected to reject.
