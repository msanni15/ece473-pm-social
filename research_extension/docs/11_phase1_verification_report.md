# Phase 1 verification report

> **Status update (Dec 15, 2026):**
> - The 202 NBA test games have since been evaluated **once**, for the pre-specified hypotheses, under `config/final_holdout_spec_APPROVED.json` (`docs/15_final_holdout_results.md`).
> - Statements below about the test games, and paths to review files, describe the state when this document was written. The current human-validation package is `review/human_validation/`.
> - The master summary is `MASTER_RESEARCH_SUMMARY.md`.

**Scope.** This report covers the targeted checks requested after Phase 1.

**Test games stay untouched.** No test game was used for evaluation, feature selection, tuning or redesign in this verification. Test games appear only in row counts and data-integrity checks.

**Code and outputs:**
- code: `code/verify_splits.py`, `verify_inference.py`, `verify_alignment.py`, `prepare_relevance_review.py`, `score_relevance_review.py`;
- outputs: `results/phase1/verification/`.

## 1. Chronological splits: verified, with one qualification
| Split | Eligible / candidates | Local dates | First tip-off → last final play (UTC) | Dates | In-game minutes | Model rows (1 / 5 / 15 min) | Core-110 games |
|---|---|---|---|---:|---:|---|---:|
| Development (the original 66) | 62 / 66 | Oct 21 – Nov 10 | Oct 21 23:44 → Nov 11 04:43 | 17 | 8,849 | 8,787 / 8,539 / 7,919 | 0 |
| Validation | 87 / 94 | Oct 20 – Nov 10 | Oct 20 19:08 → Nov 11 06:31 | 16 | 12,616 | 12,529 / 12,181 / 11,311 | 0 |
| Test | 202 / 208 | Nov 11 – Dec 13 | Nov 12 00:10 → Dec 14 04:31 | 31 | 28,094 | 27,892 / 27,084 / 25,064 | 107 |

**What checks out:**
- **Manifest:** its SHA-256 still matches the frozen value (`d7bb4199…`).
- **Development:** it equals the original 66 games exactly.
- **Core 110:** all 110 frozen games are in test; none moved to development or validation. 107 are eligible: 2 fail the trade-coverage rule, and 1 is the duplicate Polymarket listing `nba-tor-sas-2026-12-03`.
- **Test is strictly after development and validation.** The first test tip-off (Nov 12 00:10 UTC, local date Nov 11) is about 18 hours after the last non-test game ends (Nov 11 06:31 UTC). No dates are shared.

**Qualification: development and validation overlap in time.**
- They share 12 of their dates, and 60 of the 87 validation games were played while a development game was in progress.
- **Why:** the split rule puts all non-original games up to Nov 10 into validation, and the original 66 were themselves a selection from those dates.
- **Fine for model selection and tuning:** validation is still separate games, with no game in both splits.
- **Not a test of generalisation over time:** only the test split provides that.

**Reconciling "only 208 games after Nov 10":**

| Count | Oct 20 – Nov 10 | Nov 11 – Dec 13 | Total |
|---|---:|---:|---:|
| NBA games actually played (ESPN; none on Nov 3, Nov 26 or Dec 9) | 160 | 210 | 370 |
| Polymarket NBA game listings marked **closed** (the frozen universe) | 160 | 208 | 368 |
| … of which duplicate listings | 0 | 1 | 1 |
| Games with Polymarket markets **not marked closed** (outside the frozen universe) | 0 | 3 | 3 |
| Eligible | 149 | 202 | 351 |

**The 3 games outside the frozen universe:** `nba-chi-cha-2026-11-25`, `nba-min-sac-2026-11-29` and `nba-nop-sac-2026-11-30`. Each has $1.8–3.3M of volume, but its Polymarket event is still `closed=false`. They are a 1.4% coverage gap, recorded as a data-availability issue. Adding them would require a documented amendment.

**"Only 208 after Nov 10" means 208 closed Polymarket listings:** 207 distinct games plus 1 duplicate, out of 210 games played. It is not the number of NBA games played.

**Test-usage audit (manual review of every script):**
| Script | Reads test games? | Purpose | Fits or scores models on test? |
|---|---|---|---|
| `collect_expanded.py`, `build_dataset.py` | Yes | Collection, eligibility, manifest | No |
| `espn_consistency_audit.py`, `verify_alignment.py`, `phase1_coverage_summary.py` | Yes | Data quality only | No |
| `verify_splits.py` | Yes | Row counts only | No |
| `phase1_corrections.py`, `phase1_power.py`, `audit_checks.py`, `phase1_query_validation.py` | No (original 66 only) | Corrections, power, audit | — |
| `phase1_benchmarks.py`, `verify_inference.py` | No | Development → validation | No (benchmarks assert that no test game is modelled) |

**Two disclosures:**
1. **Some test-split facts have been seen**, such as coverage, final prices and ESPN flags, but no forecasting outcome has. The relevance-rule review sample was drawn from the original 66 games only.
2. **Validation was used once, for the M0–M3 benchmarks.** The pre-specified sensitivities included the ESPN-flag exclusion, which was decided after the ESPN audit but before the benchmarks were run.

## 2. Statistical power: 0.08% verified (from development data), with a range
**Method:**
- For a comparison (e.g. M3 vs M2), take each game's paired sums of squared errors.
- Resample whole games with replacement to size G (4,000 draws), and take the standard deviation of the % RMSE change as SE(G).
- MDE = (z₀.₉₇₅ + z₀.₈₀) × SE(G) = 2.80 × SE: a **two-sided 5% test with 80% power**.
- **Assumptions:** games are independent and alike; minutes within a game are freely dependent, because games are the resampling unit; the model is fitted once.

**Data:** development and validation only.
1. The corrected November comparison inside the 66 development games (34 test games inside development).
2. The 87-game development → validation predictions.

**Minimum detectable Bluesky improvement (M3 vs M2), 1 minute:**
| Test games | From development data (34 games) | From validation data (87 games) | Naive scaling of the original 0.385% |
|---:|---:|---:|---:|
| 34 | 0.205% | 0.115% | 0.385% |
| 87 | 0.126% | 0.072% | 0.240% |
| 110 | 0.109% | 0.064% | 0.214% |
| 149 | 0.094% | 0.055% | 0.184% |
| **202** | **0.081%** | **0.047%** | **0.158%** |
| 250 | 0.073% | 0.043% | 0.142% |
| 351 | 0.061% | 0.036% | 0.120% |

Full table, all horizons and comparisons: `results/phase1/verification/power_verification.csv`.

**At 202 test games, under other assumptions** (development / validation estimates):
- 90% power: 0.094 / 0.055;
- Holm across 3 horizons: 0.094 / 0.055;
- allowing dependence between games that share a date or team: 0.100 / 0.044.
- **5-minute horizon:** 0.13 / 0.22.
- **15-minute horizon:** 0.38 / 0.78.

**Why 0.08% is not 0.4% × √(34/202) = 0.16%:**
- **Same scaling law, different starting variance.** The 0.385% came from the **original** Bluesky features, whose game-to-game variability in loss differences was about twice that of the corrected features: bootstrap SE 0.137 vs 0.073 at 34 games.
- **The likely reason:** the original sparse features (abnormal attention and imbalance for teams with near-zero counts) occasionally produced erratic forecasts.
- **Applying 1/√G to the corrected SE gives:** 0.205 × √(34/202) = 0.084%, which matches the resampling estimate.
- **The validation estimate is lower still at 1 minute** (better-behaved games), but higher at 5 and 15 minutes.

**Recommendation:** plan Phase 2 with conservative MDEs at 202 test games: **about 0.10% (1 min), 0.25% (5 min), 0.9% (15 min)**. Larger samples narrow intervals; they don't guarantee significance, and effects this small are not economically meaningful.

## 3. Bluesky search validation: method verified, human labels pending
- **Method and coverage:** see `docs/12_search_methodology.md`. The gap between the best- and worst-covered teams fell from **53× to 6.7×** on the 66 games (4.2× across all 351). No team-game has zero in-game posts. Some nickname teams lost posts because of the relevance rule's recall cost.
- **Human review package** (`review/`):
  - a blind sheet (`relevance_review_TEMPLATE.csv`, 120 posts, with links);
  - the annotation guide (`ANNOTATION_GUIDE.md`);
  - the AI labels and sample design, stored separately and **sealed**.
- **Scoring script:** `code/score_relevance_review.py` computes inter-rater agreement and kappa, agreement with the AI labels, and stratum-weighted precision and recall of the rule with bootstrap intervals. It treats "ambiguous" three ways. It was tested end-to-end on synthetic labels, and the test outputs were deleted.
- **Two separate questions.** The review measures the **relevance of retrieved posts**. **Historical search coverage** (posts search never returned) can't be measured after the fact; only a live firehose recording could measure it. What we can show is that the collection was complete for what search exposes: 0 failed windows, 0 windows still full at one minute, and 98% of posts recovered on a re-run.

## 4. Price reconstruction and timestamps: verified
| Check | Result |
|---|---|
| Price at the end of minute t, recomputed independently as the last trade **strictly before** the end of the minute, vs stored prices | **0 mismatches in 121,110 game-minutes** (all games). No future trades are used. |
| Minutes without a trade | 3.9% of in-game minutes carry the previous trade price forward, flagged `price_observed=false`. Longest gap: median 1 minute, max 14. Prices never carry across games, and there are no in-game minutes before the first trade. |
| Outcome tokens | 100% of markets map tokens to team nicknames by outcome label, and every trade is on a known token. In 53,485 minutes where both tokens traded, the home-implied prices differ by a median of 1.0 cent (95th percentile 2.5 cents, i.e. the spread). Disagreements over 10 cents occur in 0.09% of mid-priced minutes. |
| Identical observations | Every validation comparison uses the same rows for M0–M3 (no missing values, no duplicates). `model_rows` requires every feature of every compared model. |
| Bluesky timing | `observable_at` = max(created, indexed) is never earlier than either timestamp. 4.5% of posts move to a later minute; 0.39% have a creation time more than 60 s after indexing (client clock ahead); 1.7% were indexed more than 60 s after creation. |
| ESPN timing | Scoring plays stamped more than 60 s before the previous scoring play: **6 in 5 games** (all splits). Late-logged plays (e.g. replay reviews) are used only from their logged time, which is conservative. One game (`nba-mem-gsw-2026-10-23`) has a first-quarter entry logged at game end, already flagged. |

**Remaining uncertainty in when information became available (documented, not correctable):**
- **Trades:** timestamps are whole seconds, so ordering within a second is unknown. The time Polymarket's servers recorded a trade may differ from when other traders could see it.
- **Bluesky:** `indexedAt` is when Bluesky indexed the post; the separate search index may lag further, by an unknown amount. Creation times are set by the client.
- **ESPN:** wall-clock times appear to lag the actual events by a few seconds; prices move about 0.2 points before the recorded scoring time.

## 5. RMSE vs MAE: explained
**The data** (validation, 1 minute):
- 17% of next-minute changes are exactly 0 and the median change is 0;
- 43% of absolute changes are below 0.05 log-odds;
- the distribution is extremely heavy-tailed (kurtosis 18).

**Within each tenth of M2's predictions, the *mean* next change tracks the prediction closely,** from −0.117 vs −0.111 to +0.097 vs +0.094, while the *median* next change is **exactly 0 in every tenth**.

**Why the two metrics disagree:**
- Squared error is minimised by the conditional mean, which M2 estimates well.
- Absolute error is minimised by the conditional median, and for this target that is essentially "no change".

**Where the effects come from:**
- M2 has a lower absolute error than no change in only 40% of minutes.
- Its entire squared-error gain comes from the largest-move tenth of minutes (|change| > 0.37 log-odds): 126% of the net reduction, with the smaller-move minutes partly offsetting it.
- Its MAE loss comes from the many zero and near-zero minutes.

**The metrics measure different things; they don't contradict each other.**

**Probability scale** (validation, M2 vs M0): −1.9% [−2.7, −1.1] at 1 minute, −0.1% [−1.0, +0.9] at 5 minutes, **+2.4% [+0.9, +3.6]** at 15 minutes. M3 vs M2: +0.07%, +0.30% and +1.20% [+0.15, +2.38].

**Fixed for Phase 2** (`config/phase2_metrics_addendum.json`):
- RMSE (log-odds) remains primary;
- MAE (log-odds), RMSE (probability) and MAE (probability) are always reported on the identical rows.

## 6. Statistical inference: verified, with a sensitivity check added
- **Pairing:** every comparison pairs the two models' forecasts on the same rows (checked in §4). Intervals resample **whole games**, which allows any dependence between minutes within a game, including overlapping 5- and 15-minute targets.
- **Dependence between games.** I computed a sandwich SE (from each game's influence on the % change) that allows correlation between games sharing a **date**, a **team**, or either.

| Comparison (1 min) | SE assuming independent games | Same date | Shared team | Date or team |
|---|---:|---:|---:|---:|
| M3 vs M2, development (34 games) | 0.072 | ×1.05 | ×1.19 | **×1.23** |
| M3 vs M2, validation (87 games) | 0.026 | ×0.98 | ×0.95 | ×0.94 |
| M2 vs M0, validation | 0.431 | ×1.06 | ×0.90 | ×0.97 |

(Factors below 1 indicate negative correlation between related games.)

**How much it matters:** dependence between games inflates uncertainty by **at most about 1.2×** in these data, and the earlier conclusions don't change.

**Recommendation:**
- **Primary:** keep the whole-game bootstrap.
- **Always report alongside it:**
  1. the **date-cluster bootstrap**, already computed by `compare`;
  2. the **date-or-team sandwich SE**.
- **Not needed:** block bootstrap within games (games are already the resampling unit), and full two-way clustering by team (30 teams, each in many games), which would be unstable.

## 7. Verdict
**Verified:**
- the split integrity, including the untouched test split and the core 110;
- price reconstruction with no look-ahead, and token mapping;
- identical-row comparisons;
- game-clustered inference;
- the 0.08% MDE, from development data;
- reproducibility of the Phase 1 results.

**Needing qualification:**
- **Validation overlaps development in time** (same dates and evenings).
- **The MDE depends on the data used to estimate it:** 0.05–0.10% at 1 minute, much larger at 15 minutes.
- **Market + game state wins on RMSE but not on MAE,** and on the probability scale only at 1 minute.
- **The relevance rule's precision and recall rest on AI labels** until human labels exist.

**Remaining concerns:**
1. Human relevance labels are needed.
2. ESPN play-by-play errors: 14 eligible games flagged. For Phase 2, take the game end and final score from ESPN's sequence order and header.
3. There are 3 unresolved Polymarket games, a 1.4% gap.
4. The thin-trading exclusion makes the sample lean toward liquid games.
5. Historical Bluesky search coverage can't be measured.

**Recommendation: accept the 351-game sample and the frozen 62 / 87 / 202 split.**
- The test split is clean and strictly later.
- Its power is adequate for effects of about 0.1% at 1–5 minutes, and coarse at 15 minutes.
- If more test games are wanted, extend the test period past Dec 13 under the same rules, as a documented amendment.

**Outstanding data-availability issues:**
- Reddit and X access, for the cross-platform experiment;
- no historical order books;
- Polymarket price history is coarser than before (5-minute buckets, 15-day spans per request); trades remain the primary source.
