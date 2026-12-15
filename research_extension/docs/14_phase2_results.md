# Phase 2 results: Experiments 1, 3, 4, 5, the trading extension and combined models

> **Status update (Dec 15, 2026):**
> - The 202 NBA test games have since been evaluated **once**, for the pre-specified hypotheses, under `config/final_holdout_spec_APPROVED.json` (`docs/15_final_holdout_results.md`).
> - Statements below about the test games, and paths to review files, describe the state when this document was written. The current human-validation package is `review/human_validation/`.
> - The master summary is `MASTER_RESEARCH_SUMMARY.md`.

**Status: development → validation only.**
- **Training:** the 62 eligible development games.
- **Evaluation:** the 87 validation games, from 16 dates. The validation split was used once before, for the M0–M3 benchmarks.
- **Test games:** none of the 202 has been evaluated.
- **Label:** every result here is **exploratory**. The confirmatory test is the frozen holdout once `config/final_holdout_spec_PROPOSED.json` is approved.
- **Feature definitions:** frozen before any Phase 2 model (`config/phase2_feature_spec.json`, SHA-256 `cd3b0a09…`).
- **Models:** ridge α = 1, identical rows for every comparison within a horizon, whole-game bootstrap (10,000 draws).

**Rows evaluated:** 12,529 (1 min), 12,181 (5 min) and 11,311 (15 min) in-game minutes.

**Data:**
- `results/phase2/master_results.csv`: every comparison, with MAE, probability-scale errors, date-bootstrap intervals, Holm and BH p-values, and the date/team dependence ratio.
- `placebo_tests.csv`;
- `event_studies.csv`, `event_paths.csv`;
- figures in `figures/phase2/`.

**Code:** `code/build_social_posts.py`, `phase2_features.py`, `phase2_experiments.py`, `phase2_events.py`, `phase2_figures.py`.

## Headline
**No social-media feature group improves forecasts of NBA market prices, on any horizon:**
- content, novelty, source credibility and timing were tested individually, in combination, and on top of posting activity;
- not one of about 200 comparisons has a 95% interval entirely below zero (i.e. an improvement);
- several make forecasts **significantly worse**, consistent with adding noise that the model fits in training;
- the harm grows with the number of features and with the horizon (combined model: +0.31%, +0.99% and +2.09% RMSE at 1, 5 and 15 minutes);
- **trading volume, trade counts and volatility are not predicted better** either, and net buying pressure is predicted slightly worse.

## Common setup
- **M2** = market + game state (the Phase 1 baseline).
- **M3** = M2 + original posting activity (ACT, corrected data).
- **Change** = % change in validation RMSE of the model versus its reference. Negative = improvement.
- **Intervals** are 95% whole-game bootstrap intervals.
- **"Holm p"** is the sign-flip p-value, Holm-adjusted within each experiment's 3 horizons.
- **Dependence ratio:** for the primary comparisons, the standard error allowing correlation between games that share a date or team, divided by the independent-games standard error. It ranges 0.27–1.32 (median about 0.8), so the intervals are not too narrow.

## Experiment 1: content analysis
**Hypothesis:** directional semantic content (team-specific sentiment, predictions, availability, tactics, breaking news, opinions, reactions) adds predictive value beyond posting activity.

**Features:** 15 features in 7 groups (`phase2_feature_spec.json`), signed home-minus-away where directional, over 5- or 15-minute windows.

| Comparison | 1 min | 5 min | 15 min |
|---|---|---|---|
| **M3 + CONTENT vs M3 (primary)** | +0.08 [+0.01, +0.16], Holm p 0.13 | +0.05 [−0.20, +0.31], p 0.71 | +0.52 [−0.21, +1.37], p 0.38 |
| M2 + CONTENT vs M2 | +0.09 [+0.01, +0.18] | — | — |
| Single groups vs M3 (1 min) | All between −0.004 and +0.05; every interval includes 0 | | |

- **Absolute RMSE at 1 minute:** 0.2588 (M3) vs 0.2590 (M3 + CONTENT).
- **MAE:** +0.48%.
- **Probability-scale RMSE:** +0.08%.
- **Interpretation:** content adds no forecasting value, and the 1-minute interval sits slightly on the harmful side (not significant after Holm). Separating sentiment toward the home team from sentiment toward the away team (`sent_net5`) didn't help either: +0.001%.

## Experiment 3: information novelty
**Hypothesis:** genuinely new information predicts better than repeated information or reactions to known events.

**Classes:** reaction to a public event (30.7k posts), repeated information (5.6k), general opinion (55.1k), potentially novel (3.5k, **unverified**).

**Independently verified new information: none.** It is pending human verification (`review/phase2/novel_events_verification.csv`, 150 candidates), so verified-novelty analyses are **blocked**, not negative.

| Comparison | 1 min | 5 min | 15 min |
|---|---|---|---|
| **M3 + NOVEL vs M3 (primary)** | +0.000 [−0.01, +0.01], p 1.00 | +0.003 [−0.03, +0.03] | +0.13 [−0.12, +0.41] |
| M3 + NOVEL vs M3 + REPEAT | −0.003 [−0.02, +0.01] | | |
| M3 + REPEAT / + PUBLIC vs M3 | +0.003 / −0.004, both near 0 | | |

**Interpretation:** potentially novel posts are rare: a novelty signal is present in about 18% of in-game minutes. They carry no measurable forecasting value, and neither do repeats or reactions. The event study (below) looks at price paths around them directly.

## Experiment 4: source credibility
**Hypothesis:** information from credible sources (official, journalist, analyst) predicts better than comparable information from general users.

**Author roles** are rule-based, using handle, name, present-day bio and Bluesky verification. They are unverified, with 200 accounts queued for human review. Follower and engagement counts are never used.

| Comparison | 1 min | 5 min | 15 min |
|---|---|---|---|
| **M3 + CONTENT + CRED vs M3 + CONTENT (primary)** | **+0.08 [+0.02, +0.14], Holm p 0.024** | +0.13 [−0.02, +0.29] | −0.10 [−0.21, +0.01] |
| M3 + CRED vs M3 + FAN | +0.02 [−0.05, +0.10] | | |

- **Interpretation:** credible-source features slightly **worsen** 1-minute forecasts, and the drop-one analysis confirms they are the most harmful group inside the combined model.
- **A small exploratory signal:** at 15 minutes they reduce **probability-scale** RMSE by 0.17% [−0.30, −0.04]. The primary log-odds metric is −0.10%, not significant. This is not evidence of value without the test set.

## Experiment 5: information timing
**Hypothesis:** social media helps more when information is prompt and not already captured by public game events.

**Features:**
- recency (posts in this minute, 1–4 and 5–14 minutes ago);
- posts not within 120 s after a scoring play;
- exponentially decayed attention and sentiment.

| Comparison | 1 min | 5 min | 15 min |
|---|---|---|---|
| **M3 + TIMING vs M3 (primary)** | +0.08 [+0.01, +0.16], Holm p 0.050 | **+0.34 [+0.12, +0.59], p 0.010** | **+0.53 [+0.11, +1.08], p 0.047** |
| M3 + TIMING vs M3, non-scoring minutes | +0.19 [+0.05, +0.34] | +0.47 [+0.13, +0.90] | |
| M3 + TIMING vs M3, scoring minutes | +0.05 [−0.03, +0.13] | +0.29 [+0.07, +0.52] | |

**Placebo test:** timing features circularly shifted within each game by at least 30 minutes, refitted 200 times.

| Horizon | Correctly timed | Placebo mean [2.5%, 97.5%] |
|---|---|---|
| 1 min | +0.08% | +0.06% [0.00, +0.16] |
| 5 min | +0.34% | +0.15% [−0.06, +0.45] |

**Correctly timed features do no better than misaligned ones.**

**Interpretation:** the hypothesis is not supported. Timing-sensitive features are significantly harmful at 5 and 15 minutes, including in non-scoring periods, where social media was expected to help most.

## Trading-behaviour extension
**Hypothesis:** social media predicts trading participation and volatility better than it predicts price direction.

**Targets** (next 5 minutes):
- log volume, log trade count;
- realised volatility (root sum of squared 1-minute log-odds changes);
- net buying pressure for the home side.

**Baselines:** A1 = market history; A2 = A1 + game state.

| Target | A1 vs training mean | A2 vs A1 | **A2 + ACT + CONTENT vs A2 (primary)** |
|---|---|---|---|
| Volume (5 min) | −22.9% | −1.0% | +1.07 [−0.09, +2.65], Holm p 0.48 |
| Trade count (5 min) | −33.9% | −2.8% | +0.80 [−0.28, +2.31], p 0.51 |
| Realised volatility (5 min) | −20.3% | −5.2% | +0.02 [−0.43, +0.49], p 0.92 |
| Net buying pressure (5 min) | −9.1% | +1.0% | **+1.06 [+0.31, +1.81], p 0.027** |

- **Interpretation:** market history and game state predict trading activity strongly (20–34% better than a constant). Social media adds nothing on top.
- **Placebo, volatility:** correctly timed features are less harmful than misaligned ones (+0.02% vs placebo mean +0.39%, p = 0.03). This hints at weak timing-specific information about volatility, but it does not amount to an improvement over A2.
- **Placebo, volume:** the opposite (p = 0.995).
- **Verdict:** the hypothesis that social media predicts activity better than direction is **not supported**.

## Combined models and ablations (1-minute horizon unless stated)
**M2 + ALL vs M2 (primary):** +0.31 [+0.16, +0.47], +0.99 [+0.49, +1.53] and +2.09 [+0.95, +3.35] at 1, 5 and 15 minutes, all with Holm p ≤ 0.001.

**Add-one** (each group alone added to M2): every group lies between −0.001% and +0.07%. None improves. ACT (+0.05) and RECENCY (+0.06) are significantly worse.

**Drop-one** (the full model vs the full model without the group): removing **CRED** (+0.07 [+0.03, +0.13]) or **AVAIL** (+0.05 [+0.01, +0.09]) makes the combined model better. Removing any other group changes nothing.

**Overlap vs incremental information:**
- The sum of the individual add-one changes is +0.28%, close to the combined +0.31%.
- So the harm is roughly additive across groups. There is no hidden complementary information that appears only in combination.

## Robustness and sensitivity
**Validation games on dates without any development game** (9–15 games depending on horizon): same directions, wider intervals, none an improvement.

**MAE and probability scale:**
- Social models are worse on MAE in almost every comparison.
- Probability-scale RMSE gives the same conclusions, except the exploratory 15-minute credibility note above.

**Date-cluster bootstrap:** close to the game-cluster intervals (`date_ci_*` columns).

**ESPN flags:** handled as in Phase 1. The primary results are not sensitive to the flagged games (Phase 1 benchmarks).

## Event studies
Development + validation games, in-game minutes only (`results/phase2/event_studies.csv`, `event_paths.csv`, `figures/phase2/fig_p2_event_paths.png`).
- **Units:** log-odds, moved in the direction the post implies. At a 50% price, 0.05 log-odds ≈ 1.25 percentage points.
- **Intervals:** game-cluster bootstrap.
- **Placebo:** the same events at random in-game minutes of the same game, at least 30 minutes away (200 draws).

| Study | Events (games) | 5 min before | 1 min after | 5 min after | Placebo, 5 min after (2.5–97.5%) |
|---|---|---|---|---|---|
| (a) Attention bursts with no scoring in t−2…t, vs matched control minutes; outcome = difference in \|5-min move\| | 343 matched (103) | — | same-minute \|move\| −0.020 [−0.039, −0.002] | **−0.005 [−0.072, +0.062]** | — |
| (b) Potentially novel availability posts (unverified) | 165 (98) | +0.068 [−0.019, +0.154] | −0.013 [−0.048, +0.022] | **−0.001 [−0.060, +0.066]** | +0.024 (−0.057, +0.137) |
| (b′) Repeated availability information | 155 (76) | −0.028 | +0.035 | −0.020 [−0.138, +0.093] | −0.004 (−0.092, +0.102) |
| (c) Availability posts from credible sources | 76 (50) | −0.033 | **+0.049 [+0.002, +0.103]** | −0.092 [−0.298, +0.088] | −0.017 (−0.141, +0.134) |
| (c′) Availability posts from general fans | 191 (100) | +0.044 | −0.010 | −0.049 [−0.106, +0.004] | +0.004 (−0.082, +0.106) |
| (d) Strong team sentiment with no recent scoring | 220 (88) | +0.044 [−0.014, +0.107] | +0.013 | +0.014 [−0.056, +0.079] | +0.033 (−0.032, +0.111) |

**Interpretation:**
- **Attention bursts** with no recent scoring are not followed by larger price moves than comparable minutes. If anything, they happen in slightly calmer minutes.
- **Prices don't move in the implied direction after** potentially novel or credible availability posts, or after strong sentiment, beyond the placebo range. The 5-minute moves are all within placebo intervals.
- **Prices sometimes move before the posts:** the 5-minute pre-trends lean in the implied direction (+0.07 for novel posts, +0.04 for fan and sentiment posts), though not significantly. This fits posts *following* market-relevant events rather than leading them.
- **Sentiment tracks the price:** for strong sentiment, the average path (`fig_p2_event_paths.png`) rises about 0.18 log-odds in the sentiment's direction over the **10 minutes before** the sentiment burst. Fans turn positive on a team after its price has already risen.
- **One exploratory signal:** the first minute after credible availability posts shows a small move in the implied direction (+0.049 log-odds ≈ 1.2 points at a 50% price). It's one of 18 windows tested here, it reverses by 5 minutes, and it rests on 76 unverified events. Treat it as a lead for human-verified events, not as a finding.
- **Verified new information isn't available yet**, so the decisive novelty event study (verified announcement times vs post times vs price-adjustment times) is **blocked pending human verification**.

## Limitations
1. **Automated labels are unverified:**
   - content, sentiment, novelty and author roles are rule-based;
   - human validation files are prepared but not yet labelled;
   - the relevance rule has about 84% estimated precision.
   Measurement error would push estimated effects toward zero; it can't produce the significant *worsening*, which comes from the fitted models.
2. **Linear models with a fixed penalty:**
   - ridge α = 1, untuned, by design;
   - with 62 training games, larger feature groups overfit;
   - a more heavily regularised or nonlinear model might extract a little more, but any such model is a post-validation choice, and the add-one results suggest little signal to extract.
3. **Bluesky only:** a small share of sports discussion, minute-level timing. The cross-platform question is Experiment 2 (Misimi).
4. **Exploratory status:**
   - the validation split has now been used twice (benchmarks, Phase 2);
   - development and validation share dates;
   - only the 202-game test can confirm.
5. **Prediction, not causation.** Placebos and event studies describe timing; they don't identify effects.
