# The 5-minute volatility result: a suggestive finding that needs replication

**Summary:**
- On the 202 final test games, adding Bluesky activity and content features to a market + game-state model made **5-minute realised-volatility** forecasts **0.43% more accurate**:
  - RMSE 0.3122 → 0.3108;
  - 95% whole-game interval: 0.16% to 0.70% better;
  - Holm-adjusted p = 0.014.
- It is the only one of the 19 pre-specified primary hypotheses that met the "supported" rule.
- It is a **suggestive finding that needs replication, not robust evidence of predictive value**, for four reasons:
  1. it was absent in validation;
  2. its point estimate is below the pre-specified 0.5% practical threshold;
  3. it loses significance when games sharing a team are allowed to be correlated;
  4. it is one success among 22 Holm-tested comparisons.

## 1. Exact specification (frozen before the test; `config/final_holdout_spec_APPROVED.json`, H7)

**Target (rv5).**
- Realised log-odds volatility over the next five minutes: rv5(t) = √( Σₖ₌₁..₅ (Δlogit p₍t+k₎)² ).
- **Price:** p is the end-of-minute last-trade price of the home-win token, clipped to [0.01, 0.99].
- **Coverage:** rv5 is defined only if all five future minutes are in-game. It is computed per game, so it never crosses into another game.
- **Code:** `code/phase2_features.py`: `trading_features()` and `future_window()`.

**Estimator:**
- ridge regression, α = 1, with an intercept;
- `StandardScaler` fitted on training rows only;
- no tuning.

**Samples and rows:**

| Sample | Games | Rows |
|---|---|---|
| Training | 149 (62 development + 87 validation, Oct 20 – Nov 10) | 20,712 |
| Test | 202 (Nov 11 – Dec 13) | 27,072 |

Rows are the in-game minutes where rv5 and every feature of the largest trading model (A2 + ALL) are observed. Both models use identical rows.

**Reference model, A2 (16 features: market history and game state):**

| Group | Features |
|---|---|
| Volume | `lv1`, `lv5`, `lv15`: log1p USDC volume over the last 1, 5 and 15 minutes |
| Trade counts | `lt1`, `lt5`: log1p trades over the last 1 and 5 minutes |
| Past volatility | `rv_past5`, `rv_past15`: realised volatility over the past 5 and 15 minutes |
| Price level | `abs_logit` (\|log-odds\|), `p_var` (p(1 − p)) |
| Buying pressure | `flow_ratio_past5`: net home buying share over the past 5 minutes |
| Game state | `time_left`, `abs_score_diff`, `abs_score_diff_scaled`, `pts_last1`, `pts_last5`, `abs_espn_gap` (\|ESPN win probability − market\|) |

**Augmented model: A2 + ACT + CONTENT (39 features).**
- Social features at minute t use only posts whose `observable_at` = max(created, indexed) is at or before t.
- Only relevance-retained posts from standardized queries are used.
- ACT, the original Bluesky activity (8 features):
  - `log_posts_home`, `log_posts_away`: log1p posts observable in the minute;
  - `abn_home`, `abn_away`: log1p count minus that game's mean over the 120 minutes before tip;
  - `imbalance`, `imbalance_lag1`: log1p home − log1p away, and its lag;
  - `injury_home`, `injury_away`: count of injury-keyword posts.
- CONTENT (15 features; automated, unverified):

| Group | Features | Window |
|---|---|---|
| Sentiment | `sent_net5` (team-targeted VADER, home − away), `sent_intensity5`, `sent_disagree5` | 5 min |
| Predictions | `pred_net15`, `pred_count15` | 15 min |
| Availability | `avail_net15`, `avail_count15` | 15 min |
| Tactical | `tact_count5`, `tact_net5` | 5 min |
| Breaking reports | `break_count15`, `break_net15` | 15 min |
| Opinion | `opin_count5`, `opin_net5` | 5 min |
| Reaction | `react_count5`, `react_net5` | 5 min |

**Feature definitions:** `config/phase2_feature_spec.json`, `data/processed/social/feature_groups.json`, `code/build_social_posts.py` (rules `social_rules_v1`).

## 2. Test result (202 games)

**Main statistics:**

| Statistic | Value |
|---|---|
| RMSE: A2 → A2 + ACT + CONTENT | 0.3122 → 0.3108 |
| **Change in RMSE** | **−0.43% [−0.70, −0.16]** (paired whole-game bootstrap, 10,000 draws) |
| Raw p (game-level sign-flip, 10,000 draws) | 0.0035 |
| **Holm-adjusted p** (family F_H7: vol5, ntr5, rv5, flow5) | **0.014** |
| Change in MAE | −0.47% [−0.85, −0.09] |
| Games where the augmented model had lower RMSE | 124 of 202 |
| Pre-specified verdict | supported (% change < 0, interval below 0, Holm p < 0.05) |

**Other trading targets in the same family:**

| Target | Change in RMSE | Holm p | Verdict |
|---|---|---|---|
| vol5 | +0.20% | 0.49 | negligible |
| ntr5 | +0.16% | 0.49 | inconclusive |
| flow5 | +0.15% | 0.49 | negligible |

**Scale for comparison.** On the same rows:
- market history beats the training mean by 19.0%;
- adding game state helps a further 5.1%.

So the social gain is about one-twelfth of what game state adds.

## 3. All 200 time-shifted placebos

**Method:**
- The ACT and CONTENT features were circularly shifted within each game by at least 30 minutes, in training and test alike.
- The model was refitted 200 times.
- This keeps each game's overall posting level and content mix but breaks their timing.
- File: `results/final/rv5_placebo_draws.csv`.

**Results:**

| | Change in RMSE |
|---|---|
| Actual (correct timing) | **−0.432%** |
| Placebo mean | +0.022% |
| Placebo median | +0.010% |
| Placebo 2.5% and 97.5% | −0.131% and +0.242% |
| Best (lowest) placebo | −0.185% |
| Worst placebo | +0.334% |
| Placebos at or below the actual value | **0 of 200** (p < 0.005, the smallest value 200 draws can resolve) |

**What this shows:** the gain depends on *when* posts appear. It is not explained by game-level differences in how much people post.

**How the per-draw values were obtained:**
- The final run saved only the summary row. The 200 individual values were exported afterwards by `code/export_rv5_placebo_draws.py`.
- That script re-executes the same pre-specified placebo: same frozen panel, rows, models and routine, and seed 473.
- It writes nothing unless the actual value, mean, quantiles and p-value reproduce the logged row to within 10⁻⁹, which they did.
- No model or specification changed.

## 4. Validation and development-internal performance

| Sample | Train → evaluate | Change in RMSE [95% CI] | Raw / Holm p |
|---|---|---|---|
| Development-internal | 31 → 31 development games | +0.03% [−0.79, +0.86] | — |
| Validation (Phase 2) | 62 → 87 games (12,175 rows) | **+0.02% [−0.43, +0.49]**; MAE +0.62%; 45 of 87 games improved | 0.92 / 0.92 |
| **Test** | 149 → 202 games | **−0.43% [−0.70, −0.16]** | 0.0035 / 0.014 |

**The effect was not seen before the test.**
- The validation interval excluded an improvement larger than 0.43%. The test point estimate lies just outside it.
- The test used a larger training set (149 vs 62 games) and a later period. One test sample cannot tell apart:
  - (a) an effect that needs more training data to estimate;
  - (b) a relationship specific to Nov 11 – Dec 13;
  - (c) chance.

## 5. Practical significance (pre-specified threshold: 0.5% RMSE)

- The point estimate (0.43%) is **below** the 0.5% threshold for a practically meaningful effect.
- The interval [0.16%, 0.70%] crosses the threshold. The data can't decide whether the true gain is above or below 0.5%, but they rule out a gain larger than about 0.7%.

## 6. Dependence between games

**Date-cluster bootstrap** (games on the same date resampled together; 31 dates): **[−0.67, −0.20]**. Same-date dependence doesn't change the result.

**Date-and-team sandwich SE ratios** (pre-specified sensitivity):

| Dependence allowed | SE ratio | Holm p after inflating the SE (post-hoc conversion) |
|---|---|---|
| None (games independent; normal approximation) | 1.00 | 0.009 |
| Same date | 0.82 (set to 1) | 0.009 |
| **Shared team** | **1.53** | **0.18** |
| **Same date or shared team** | **1.42** | **0.12** |

**What this means:**
- Games that share a team can share volatility patterns, for example a high-variance team, or a team whose fans post heavily.
- When such games are allowed to be correlated, the result is **no longer significant** after Holm correction. The social features may partly stand in for team identity.
- **The conversion was added after the results were seen.** The SE ratios were pre-specified. Converting them to Holm p-values was a presentation step added afterwards, and is disclosed.
- **The sandwich estimator is approximate.** It is noisy and can be undefined (negative variance, floored at 0, for another comparison).

## 7. Sensitivities (pre-specified)

| Sample | Change in RMSE [95% CI] |
|---|---|
| Main (202 games) | −0.43 [−0.70, −0.16] |
| Core-110 pre-registered cohort (107 games) | −0.73 [−1.10, −0.35] |
| ESPN-flagged games excluded (195) | −0.44 [−0.71, −0.16] |
| All retrieved posts (no relevance filter) | −0.35 [−0.60, −0.11]; Holm p 0.015 |
| OLS instead of ridge | **not run for trading targets** (see below) |

**Missing OLS run:** the approved spec lists "OLS instead of ridge for primary hypotheses". The final run applied it to the price hypotheses only, not to the four H7 trading targets. This omission was found during the handover.
- For price, OLS and ridge agreed to two decimals.
- Running it now would mean a new evaluation on the test games after the results are known, so it was not done. It is recorded as an open item.

## 8. Where the gain comes from (secondary, exploratory)

| Comparison (test, rv5) | Change in RMSE [95% CI] | BH p | Validation |
|---|---|---|---|
| A2 + ACT vs A2 | −0.05 [−0.14, +0.04] | 0.50 | +0.15 |
| A2 + ACT + CONTENT vs A2 + ACT | −0.38 [−0.65, −0.11] | 0.060 | −0.12 |
| A2 + ACT + TIMING vs A2 + ACT | −0.06 [−0.10, −0.01] | 0.17 | +0.10 |
| A2 + ALL (45 features) vs A2 | −0.70 [−1.02, −0.39] | <0.001 | +0.24 |
| A2 + ACT + CONTENT vs A2, **15-minute** volatility (rv15) | −0.15 [−0.39, +0.09] | 0.50 | +1.10 |

**Reading the table:**
- Most of the gain appears when the **automated, unverified CONTENT features** are added. That is why content-classification reliability is the top human-validation priority (`review/human_validation/`).
- The effect does not carry over to 15-minute volatility.
- Which individual features carry the gain was not examined. That would be a post-hoc analysis and must be labelled exploratory.

## 9. Interpretation for the paper

**Suggested wording:**
> In the final holdout, adding Bluesky activity and automated content features improved 5-minute volatility forecasts by 0.43% (95% CI 0.16–0.70%; Holm p = 0.014), beating all 200 time-shifted placebos. The effect was absent in validation (+0.02%), is below our pre-specified 0.5% practical threshold, and is not significant once games sharing a team may be correlated. We therefore treat it as a suggestive, timing-dependent association that requires replication on an independent period with human-verified content labels, not as evidence that social media has practical predictive value for trading activity.

**What would count as replication:**
- a new, untouched set of games (for example, later in the 2026–27 season);
- the same frozen model and features;
- a pre-registered one-sided test;
- inference that allows team-level dependence;
- ideally, human-verified content labels reported alongside.
