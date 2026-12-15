# 15. Final holdout results (202 test games)

**Run:**
- **Specification:** `config/final_holdout_spec_APPROVED.json` (sha256 `032e8d82…7011`), frozen Dec 15, 2026 at 00:18 UTC, before any test game was scored.
- **Data:** trained once on the 149 development and validation games, then evaluated once on the 202 eligible test games (local dates Nov 11 – Dec 13, 2026).
- **Code:** `code/phase3_holdout.py` (sha256 `7e1683ff…9ac`), unchanged since the hash was logged before the run.

**Nothing changed after the test results were seen:** no model, feature, sample, metric or decision rule.

**Every number here is read from:**
- `results/final/`
- `results/final_allposts/`
- `results/phase2/`

**What was added after the results were seen:** presentation steps only. They are listed in section 9.

## 1. Answer in brief

- **Price forecasts: no.**
  - No Bluesky feature group improved forecasts of the next 1-, 5- or 15-minute change in a game's Polymarket price. That holds in the primary analysis, the secondary comparisons and all four sensitivities.
  - The market + game-state model beats "no change" at every horizon (−1.3% to −2.5% RMSE). Adding Bluesky features on top either changes nothing (novelty, credibility, original activity at 1 and 5 minutes) or makes forecasts slightly worse:
    - content at 1 and 15 minutes;
    - timing at 1 minute;
    - the combined model at 1 and 15 minutes;
    - credibility and original activity at 15 minutes.
- **Trading behaviour: one supported primary result, which is fragile.**
  - Adding Bluesky activity and content improved forecasts of 5-minute realised volatility: −0.43% RMSE [−0.70, −0.16], Holm p = 0.014, with 124 of 202 games improved.
  - It passes the time-shift placebo (placebo mean +0.02%, p < 0.005) and holds in every sensitivity.
  - But it did not appear in validation (+0.02%). It is smaller than the pre-specified 0.5% practical threshold. And its Holm p rises to 0.12–0.18 when games that share a team are allowed to be correlated (section 6.3).
  - Volume, trade count and buying pressure showed no detectable effect.
- **Exploratory credible-source replication: not confirmed.**
  - The 1-minute move after automated "credible-source availability" posts was +0.049 log-odds [−0.004, +0.106], placebo p = 0.055. That is the same point estimate as in development, but the interval now includes 0. The events are automated and unverified.

## 2. Decision rules (frozen) and how to read the verdicts

| Verdict | Rule |
|---|---|
| **Supported** | % RMSE change < 0, 95% whole-game interval entirely below 0, Holm p < 0.05 |
| **Significantly worse** | % change > 0, interval entirely above 0, Holm p < 0.05 |
| **Negligible** | Interval entirely within ±0.5% RMSE: evidence that any effect is too small to matter |
| **Inconclusive** | Otherwise: the interval includes 0 but extends past ±0.5% |

**Non-significance vs negligibility.**
- A non-significant result alone does not show that there is no effect. "Negligible" is the stronger claim: the whole 95% interval lies inside ±0.5% RMSE, so effects large enough to matter are ruled out.
- Several "significantly worse" results also have intervals entirely inside ±0.5% (marked *small* below). They are statistically detectable but practically negligible.
- Only content at 15 minutes and the combined model at 15 minutes have intervals reaching past +0.5%.

**Holm families:** each hypothesis across its horizons (3 tests; H7 across 4 targets); R2 is its own family. Secondary comparisons use Benjamini–Hochberg within each experiment.

## 3. Master final results table (test, 202 games)

**Units:**
- percentage change in pooled RMSE of the target, model vs reference;
- negative = the model with Bluesky features forecasts better;
- 95% paired whole-game bootstrap interval (10,000 draws);
- p = game-level sign-flip test (10,000 draws), Holm-adjusted within the family.

**Rows** (identical for both models of each comparison):
- price: 27,892 / 27,084 / 25,064 minutes at 1 / 5 / 15 minutes;
- trading: 27,072 minutes.

**Full table** (also MAE, probability-scale RMSE/MAE, games improved, date-cluster intervals and SE ratios): `results/final/master_final_results.csv`.

### 3.1 Price: next-h-minute change in home-win log-odds

| Comparison | h | Δ RMSE % [95% CI] | Holm p | Verdict |
|---|---|---|---|---|
| **R1** market + game (M2) vs no change | 1 | −1.34 [−1.71, −1.00] | <0.001 | improves |
| | 5 | −1.62 [−2.26, −1.03] | <0.001 | improves |
| | 15 | −2.51 [−3.59, −1.47] | <0.001 | improves |
| **R2** original activity (M3 vs M2) | 1 | +0.010 [−0.002, +0.022] | 0.21 | negligible |
| | 5 | +0.006 [−0.020, +0.032] | 0.65 | negligible |
| | 15 | +0.093 [+0.029, +0.155] | 0.011 | worse (small) |
| **H1** content (M3+CONTENT vs M3) | 1 | +0.050 [+0.019, +0.081] | 0.007 | worse (small) |
| | 5 | +0.055 [−0.043, +0.156] | 0.27 | negligible |
| | 15 | +0.343 [+0.074, +0.628] | 0.031 | worse |
| **H3** novelty (M3+NOVEL vs M3) | 1 | +0.001 [−0.004, +0.006] | 1.00 | negligible |
| | 5 | +0.000 [−0.003, +0.004] | 1.00 | negligible |
| | 15 | −0.008 [−0.152, +0.134] | 1.00 | negligible |
| **H4** credibility (M3+CONTENT+CRED vs M3+CONTENT) | 1 | +0.009 [−0.003, +0.021] | 0.29 | negligible |
| | 5 | +0.013 [−0.025, +0.051] | 0.50 | negligible |
| | 15 | +0.166 [+0.041, +0.292] | 0.032 | worse (small) |
| **H5** timing (M3+TIMING vs M3) | 1 | +0.025 [+0.008, +0.043] | 0.017 | worse (small) |
| | 5 | +0.027 [−0.023, +0.077] | 0.39 | negligible |
| | 15 | +0.061 [−0.032, +0.153] | 0.39 | negligible |
| **H8** combined, 45 features (M2+ALL vs M2) | 1 | +0.101 [+0.054, +0.150] | <0.001 | worse (small) |
| | 5 | +0.126 [−0.009, +0.264] | 0.069 | negligible |
| | 15 | +0.653 [+0.279, +1.044] | 0.002 | worse |

### 3.2 Trading behaviour: H7 (A2 + ACT + CONTENT vs A2), 5-minute targets

| Target | Δ RMSE % [95% CI] | Holm p | Verdict | Δ MAE % [95% CI] | Games improved |
|---|---|---|---|---|---|
| vol5: log USDC volume, next 5 min | +0.20 [−0.07, +0.49] | 0.49 | negligible | +0.30 [−0.03, +0.64] | 106 / 202 |
| ntr5: log trade count | +0.16 [−0.28, +0.61] | 0.49 | inconclusive | +0.42 [−0.07, +0.92] | 108 / 202 |
| **rv5: realised log-odds volatility** | **−0.43 [−0.70, −0.16]** | **0.014** | **supported** | −0.47 [−0.85, −0.09] | 124 / 202 |
| flow5: net home buying pressure | +0.15 [−0.06, +0.37] | 0.49 | negligible | +0.06 [−0.19, +0.31] | 103 / 202 |

**R7 references:** market history (A1) vs the training mean, and game state (A2 vs A1).
- **Market history is very informative:**

  | Target | A1 vs training mean |
  |---|---|
  | vol5 | −19.8% |
  | ntr5 | −35.1% |
  | rv5 | −19.0% |
  | flow5 | −9.8% |

- **Game state adds more** for vol5 (−1.4%), ntr5 (−4.7%) and rv5 (−5.1%), but not for flow5 (+0.08%, negligible).

### 3.3 Secondary comparisons (exploratory, BH-adjusted)

**Price:** none of the 208 secondary rows improves a price forecast.
- This covers:
  - each content group;
  - repeated, public, credible, fan and automated groups;
  - recency, non-scoring and decay;
  - scoring vs non-scoring minutes;
  - 17 add-one and 17 drop-one ablations.
- No price row has an interval below 0.
- Three drop-one rows are significantly worse after BH, meaning the combined model is *better* without that group:
  - ACT at 1 and 15 minutes;
  - CRED at 15 minutes.

**Trading:** BH-significant improvements:

| Comparison | Target | Δ RMSE % [95% CI] | BH p |
|---|---|---|---|
| A2 + ALL vs A2 | rv5 | −0.70 [−1.02, −0.39] | <0.001 |
| A2 + ACT + TIMING vs A2 + ACT | ntr15 | −0.70 [−0.98, −0.40] | <0.001 |
| A2 + ACT + TIMING vs A2 + ACT | vol15 | −0.34 [−0.54, −0.15] | 0.004 |

These are exploratory. In validation, the same comparisons were +0.24, −0.43 and +0.27 respectively (section 4).

**Figures:**
- `figures/final/fig_final_ablation_test.png`: add-one and drop-one ablations at 1 minute.
- `figures/final/fig_final_trading_test.png`: all trading comparisons.

## 4. Validation vs test

**Table:** `results/final/validation_vs_test.csv`. It has every test row next to its Phase 2 validation result (62 → 87 games) and its development-internal result (31 → 31 games).

**Figure:** `figures/final/fig_final_primary_dev_val_test.png`.

| Comparison | h / target | Dev-internal (31→31) | Validation (62→87) | **Test (149→202)** |
|---|---|---|---|---|
| R1 M2 vs no change | 1 / 5 / 15 | −2.39 / −2.91 / −4.50 | −2.17 / −1.97 / −0.72 | **−1.34 / −1.62 / −2.51** |
| R2 original activity | 1 / 5 / 15 | +0.09 / +0.01 / −0.35 | +0.05 / +0.32 / +1.23 | **+0.01 / +0.01 / +0.09** |
| H1 content | 1 / 5 / 15 | +0.13 / +0.16 / +1.22 | +0.08 / +0.05 / +0.52 | **+0.05 / +0.06 / +0.34** |
| H3 novelty | 1 / 5 / 15 | +0.17 / +0.74 / +0.55 | +0.00 / +0.00 / +0.13 | **+0.00 / +0.00 / −0.01** |
| H4 credibility | 1 / 5 / 15 | −0.01 / −0.01 / −0.00 | +0.08 / +0.13 / −0.10 | **+0.01 / +0.01 / +0.17** |
| H5 timing | 1 / 5 / 15 | −0.07 / +0.07 / +0.25 | +0.08 / +0.34 / +0.53 | **+0.03 / +0.03 / +0.06** |
| H8 combined | 1 / 5 / 15 | +0.47 / +0.97 / +1.07 | +0.31 / +0.99 / +2.09 | **+0.10 / +0.13 / +0.65** |
| H7 trading | vol5 | +0.13 | +1.07 | **+0.20** |
| | ntr5 | −0.57 | +0.80 | **+0.16** |
| | rv5 | +0.03 | +0.02 | **−0.43** |
| | flow5 | +1.04 | +1.06 | **+0.15** |

**Interpretation:**
1. **Price conclusions replicate.**
   - No price comparison improves in any of the three samples.
   - Validation and test agree in direction for 16 of 19 primary rows. The three disagreements:
     - H3 at 15 minutes (both values near zero);
     - H4 at 15 minutes (−0.10 in validation, +0.17 on test);
     - rv5 (+0.02 in validation, −0.43 on test).
2. **The penalty from adding social features shrinks as training data grows.**
   - Example: the combined model at 1 minute goes from +0.47% (31 training games) to +0.31% (62) to +0.10% (149).
   - The pattern fits features that carry little or no information and add estimation noise. With more training data the noise shrinks toward zero, but it never turns into a gain for price.
3. **Trading did not replicate.**
   - In validation, every social trading comparison at 5 minutes was positive (worse). On test, most are close to zero and rv5 improves.
   - The rv5 gain appears only with the largest training set and only in the test period (Nov 11 – Dec 13). One test sample cannot separate two explanations:
     - (a) the relationship needs more training data to estimate;
     - (b) it is specific to that period.
   - So it should be presented as a single pre-specified test result that has not been replicated.
4. **The baseline (R1) is stable.** Market + game state beats no change in all three samples at 1 and 5 minutes. At 15 minutes the validation interval included 0.

## 5. Placebo tests and event studies

### 5.1 Time-shift placebos

**Method:** features are shifted circularly within each game by ≥ 30 minutes (200 draws). The question is whether the correctly timed features do better than misaligned copies.

**Results:** `results/final/placebo_tests.csv`

| Features (base) | Target | Actual Δ RMSE % | Placebo mean [2.5%, 97.5%] | p (placebo ≤ actual) |
|---|---|---|---|---|
| TIMING (M3) | 1-min price | +0.026 | +0.019 [−0.005, +0.052] | 0.73 |
| CONTENT (M3) | 1-min price | +0.050 | +0.049 [+0.007, +0.109] | 0.59 |
| ACT (M2) | 1-min price | +0.010 | +0.014 [−0.007, +0.046] | 0.44 |
| TIMING (M3) | 5-min price | +0.027 | +0.055 [−0.004, +0.152] | 0.26 |
| CONTENT (M3) | 5-min price | +0.055 | +0.159 [+0.033, +0.345] | 0.075 |
| ACT (M2) | 5-min price | +0.006 | +0.020 [−0.003, +0.062] | 0.21 |
| ACT + CONTENT (A2) | vol5 | +0.204 | +0.216 [+0.078, +0.384] | 0.49 |
| **ACT + CONTENT (A2)** | **rv5** | **−0.432** | **+0.022 [−0.131, +0.242]** | **<0.005 (0 of 200)** |

**What this shows:**
- For price, correctly timed social features do no better than misaligned ones. So whatever small penalty they carry comes from adding features, not from timing.
- For rv5, the correctly timed features beat all 200 shifted copies. So the rv5 gain depends on *when* the posts appear, not only on game-level differences in how much people post.

### 5.2 Event studies

**Setup:** definitions and thresholds are fixed from development data.
- **Outcome:** the signed log-odds move in the direction the post implies.
- **Intervals:** 95% game-cluster intervals.
- **Placebo:** random minutes in the same games.

**Files:**
- `results/final/event_studies.csv`
- `results/final/event_paths.csv`
- `figures/final/fig_final_event_paths.png` (development + validation next to test)

| Event (test) | Events (games) | 1-min move [95% CI] | 5-min move [95% CI] | 5-min placebo p |
|---|---|---|---|---|
| Potentially novel availability posts | 204 (116) | +0.004 [−0.046, +0.050] | −0.008 [−0.095, +0.087] | 0.60 |
| Repeated availability posts | 308 (100) | +0.002 [−0.024, +0.031] | −0.017 [−0.081, +0.043] | 0.78 |
| **Credible-source availability posts** | 100 (64) | **+0.049 [−0.004, +0.106]** | +0.026 [−0.082, +0.135] | 0.46 |
| Fan availability posts | 348 (131) | +0.009 [−0.022, +0.042] | +0.004 [−0.061, +0.066] | 0.48 |
| Strong sentiment, no recent scoring | 286 (121) | −0.008 [−0.031, +0.017] | −0.059 [−0.153, +0.021] | 0.88 |
| Attention bursts, no recent scoring (vs matched controls) | 330 (128), 314 matched | — | \|Δ\| difference −0.054 [−0.100, −0.005] | — |

**Credible-source replication** (pre-specified single window):
- **Development + validation:** +0.049 [+0.002, +0.103] on 76 events.
- **Test:** +0.049 [−0.004, +0.106] on 100 events, 1-minute placebo p = 0.055.
- The point estimate is identical, but the interval includes 0 and the placebo p is just above 0.05. So it is **not confirmed at the pre-specified level**.
- It also rests on automated, unverified events: availability detected by regex, author roles by rule.
- It stays an exploratory lead for human-verified events, not evidence that the market under-reacts to credible injury news.

**Attention bursts:** in the test games, bursts without recent scoring were followed by *smaller* absolute 5-minute moves than matched control minutes (−0.054). In validation this was −0.005 [−0.072, +0.062]. It is a single exploratory window without multiplicity correction, and it points opposite to the idea that attention precedes price moves.

**No other event type shows a post-event move beyond the placebo range.**

## 6. Robustness and sensitivity

**Figure:** `figures/final/fig_final_robustness_test.png` shows every primary comparison under each sensitivity.

**Files:**
- `results/final/sensitivity_results.csv`
- `results/final_allposts/master_final_results.csv`
- `results/final/dependence_adjusted_primary.csv`

### 6.1 Pre-specified sample, estimator and post-set sensitivities

| Primary | Main (202) | Core-110 (107) | ESPN-flagged excluded (195) | OLS | All retrieved posts |
|---|---|---|---|---|---|
| H1 content 1 / 5 / 15 | +0.05 / +0.06 / +0.34 | +0.07 / +0.10 / +0.55 | +0.06 / +0.06 / +0.36 | +0.05 / +0.06 / +0.34 | +0.04 / +0.07 / +0.55 |
| H3 novelty 1 / 5 / 15 | 0.00 / 0.00 / −0.01 | 0.00 / 0.00 / −0.03 | 0.00 / 0.00 / −0.02 | 0.00 / 0.00 / −0.01 | +0.01 / +0.02 / +0.03 |
| H4 credibility 1 / 5 / 15 | +0.01 / +0.01 / +0.17 | +0.01 / +0.04 / +0.23 | +0.01 / +0.01 / +0.16 | +0.01 / +0.01 / +0.17 | +0.01 / +0.02 / +0.25 |
| H5 timing 1 / 5 / 15 | +0.03 / +0.03 / +0.06 | +0.01 / −0.00 / +0.11 | +0.03 / +0.02 / +0.07 | +0.03 / +0.03 / +0.06 | +0.04 / +0.05 / +0.12 |
| H8 combined 1 / 5 / 15 | +0.10 / +0.13 / +0.65 | +0.13 / +0.19 / +0.92 | +0.10 / +0.12 / +0.65 | +0.10 / +0.13 / +0.65 | +0.21 / +0.46 / +1.19 |
| R2 original activity 1 / 5 / 15 | +0.01 / +0.01 / +0.09 | +0.01 / −0.01 / +0.05 | +0.01 / +0.01 / +0.09 | +0.01 / +0.01 / +0.09 | +0.10 / +0.23 / +0.42 |
| H7 vol5 | +0.20 | +0.25 | +0.19 | — | +0.09 |
| H7 ntr5 | +0.16 | −0.10 | +0.14 | — | +0.16 |
| **H7 rv5** | **−0.43** [−0.70, −0.16] | **−0.73** [−1.10, −0.35] | **−0.44** [−0.71, −0.16] | — | **−0.35** [−0.60, −0.11] |
| H7 flow5 | +0.15 | +0.24 | +0.15 | — | −0.01 |

**Notes:**
- **No sensitivity reverses a price conclusion.** No price interval falls below 0 in any column.
- **OLS equals ridge** to two decimals. With about 21,000 training rows, α = 1 hardly shrinks the coefficients, so the null result does not depend on regularisation.
- **OLS was not run for the four H7 trading targets.** The spec lists OLS for all primary hypotheses, but the final run applied it to price only. This was found at handover and was not run afterwards (`docs/final_research_integrity.md`, section 6).
- **All retrieved posts** (no relevance filter) makes the original activity features significantly worse at every horizon: +0.10 / +0.23 / +0.42, Holm p ≤ 0.004. That is the same pattern seen in validation. It supports using the relevance rule, but it does not make relevant posts informative.
- **rv5 holds in all four sensitivities.** The core-110 subset (the pre-registered cohort) gives the largest estimate.

### 6.2 Metrics other than log-odds RMSE

**Probability-scale RMSE**
- The social-feature conclusions are the same on the probability scale: no primary price row has an interval below 0, and the combined model at 15 minutes is +1.10% [+0.58, +1.63].
- But the R1 reference **differs**. Market + game state beats no change on the probability scale only at 1 minute (−0.73% [−1.16, −0.31]). At 5 and 15 minutes it is worse (+0.86% [+0.25, +1.46] and +1.63% [+0.62, +2.62]).
- The model targets log-odds changes. Its gains come mostly from minutes near 0 or 1, where log-odds moves are large but probability moves are tiny.
- When the baseline is quoted, the log-odds scale should be named.

**MAE**
- R1 is worse than no change on MAE at 1 and 5 minutes (+4.6%, +2.0%). That is because the median next-minute change is 0 (explained in Phase 1 verification, `docs/11`).
- The social-feature MAE results have the same signs as the RMSE results.
- rv5 also improves on MAE: −0.47% [−0.85, −0.09].

### 6.3 Dependence between games (date and team)

**Date-cluster bootstrap** (games on the same date resampled together; 31 test dates):
- every primary comparison keeps its direction;
- one interval shifts: the combined model at 5 minutes moves entirely above 0, to [+0.01, +0.24] (worse);
- rv5: [−0.67, −0.20].

**Date-or-team sandwich SE ratios** (pre-specified sensitivity):

| Comparison | Same date | Shared team | Date or team |
|---|---|---|---|
| H8 at 1 minute | 0.85 | 1.21 | 1.09 |
| **rv5** | 0.82 | **1.53** | **1.42** |

- **Converting the ratios to p-values.** The ratios were pre-specified, but this conversion was added after the results were seen, as a presentation step:
  - z-tests with the game-level bootstrap SE inflated by each ratio (ratios below 1 set to 1);
  - then Holm within each family.
- **rv5 Holm p:**

  | Dependence allowed | Holm p |
  |---|---|
  | game-independent | 0.009 |
  | same date | 0.009 |
  | shared team | **0.18** |
  | date or team | **0.12** |

- The "worse" price results stay below 0.05, except content at 15 minutes under the shared-team allowance (0.055).
- **So the one supported trading result depends on assuming games are independent across teams.** Two games that share a team may share volatility patterns (for example, a high-variance team), and the social features could be partly picking up team identity.
- **The ratio estimator is noisy.** The indicator-kernel sandwich isn't guaranteed to be positive. For content at 1 minute the date-or-team variance came out negative and was floored at 0, so that ratio is reported as 0.000 and should be read as "undefined", not as "no dependence".

## 7. Final experiment summaries

| Experiment | Question | Test-sample answer |
|---|---|---|
| **R2 / original question** | Does Bluesky posting activity improve minute-level price forecasts beyond market + game state? | **No.** Negligible at 1 and 5 minutes; slightly worse at 15 minutes (+0.09%). Fits the original 66-game null, now on 202 unseen games with an MDE of about 0.05–0.08%. |
| **H1 content** | Do sentiment, predictions, availability, tactical, breaking, opinion and reaction features help? | **No.** Slightly worse at 1 minute (+0.05%) and 15 minutes (+0.34%), negligible at 5 minutes. No individual content group helps (secondary). |
| **H3 novelty** | Do potentially new-information posts help more than repeated ones? | **No.** Negligible at every horizon (intervals within ±0.16%). Novelty is automated and unverified, so this tests the automated novelty proxy, not verified new information. |
| **H4 credibility** | Do posts from credible sources add beyond content? | **No.** Negligible at 1 and 5 minutes; worse at 15 minutes (+0.17%). Credible vs fan is not distinguishable (secondary). Source roles are automated and unverified. |
| **H5 timing** | Do recency, non-scoring timing and decay-weighted attention help? | **No.** Slightly worse at 1 minute (+0.03%), negligible at 5 and 15 minutes; no better than time-shifted placebos. |
| **H8 combined** | Do all 45 social features together help? | **No.** Worse at 1 minute (+0.10%) and 15 minutes (+0.65%), negligible at 5 minutes. Drop-one: removing ACT or CRED makes the combined model better. |
| **H7 trading** | Do social features help forecast trading activity? | **Volatility only, with caveats.** rv5 improves by −0.43% (Holm p 0.014; placebo p < 0.005); not seen in validation; fragile to team dependence; below the 0.5% practical threshold in point estimate. Volume, trade count and buying pressure: no. |
| **Event studies** | Do prices move after specific post types? | **No confirmed move.** The credible-source 1-minute signal is not confirmed (+0.049, CI includes 0, placebo p 0.055). |
| **Experiments 2 and 6** | Reddit cross-platform; political markets | Owned by Misimi; not part of this evaluation. |

**Overall conclusion:**
- During live NBA games, Polymarket prices already contain what public Bluesky posts say, at the one-minute resolution we can measure.
- Forecasts of price changes do not improve with any social feature family we built: activity, content, novelty, credibility, timing or all together.
- The only signal on unseen games is a small improvement in forecasting short-term volatility. It needs replication on an independent period and with verified labels before it is treated as a finding.

## 8. Limitations

**Data and measurement**
1. **Prices are last trades in each minute, not quotes.** There is no order-book or mid-quote history: CLOB price history was retired, and the v2 endpoint has a 300-second minimum. Minutes without a trade carry the last price forward, and thin minutes add noise to the target.
2. **Resolution is one minute.** Basket-level reactions happen within seconds (Phase 1). Any social information absorbed within the same minute can't be detected, so we can only rule out *minute-scale* predictability.
3. **Bluesky is one platform and is sparse**, at about one relevant post every few minutes per team. Retrieval is page 1 of `searchPosts` per window (no cursor), with standardized queries. Bluesky's NBA audience is small and unrepresentative of bettors. Reddit and X were not used here; Reddit is Misimi's Experiment 2.
4. **Timestamps:** `observable_at` = max(created, indexed). Indexing delays are not observed directly.
   - **ESPN play-by-play timing** is wall-clock with known errors. 14 eligible games are flagged (7 in test), and the sensitivity that excludes them changes nothing.
   - **Early-stamped plays:** 6 scoring plays are stamped more than 60 s early.
5. **The relevance rule is validated only partly.** There are 100 human labels (precision 72.6%, recall 83.6%). The 120-post stratified validation is AI-labelled and awaits human verification.

**Classification (automated, unverified)**

6. **All content, sentiment, novelty, credibility and author-role features are rule-based** (VADER plus a sports lexicon, regex, handle/name/bio rules) and **none is human-verified**.
   - A streamlined validation package exists (`review/human_validation/`; files shared privately) but is unlabelled.
   - H3 and H4 therefore test *automated proxies*. A null for "novelty" does not show that verified new information is unhelpful.
   - Author bios are present-day, not as of the game.

**Design and inference**

7. **One season segment** (Oct 20 – Dec 13, 2026). The chronological split means test games come from a later part of the season than training. Results may not carry over to playoffs, other sports or other market structures.
8. **Linear models only.** A ridge with α = 1 is effectively OLS here. Nonlinear interactions (for example, injury news × star player) are not tested. The "no additional models" constraint was pre-specified.
9. **Multiplicity.**
   - Holm control is within each family only. There are 7 families, with no correction across them.
   - There are 22 Holm-tested comparisons (19 primary plus 3 for R2). Under the global null, about one false positive at 5% is expected across them. The single supported result (rv5) should be read in that light.
   - Secondary results are BH-adjusted within each experiment only and are exploratory.
10. **Dependence between games.** Whole-game resampling handles within-game dependence. Correlation across games sharing a team or date is handled only through sensitivities, and the team-dependence sensitivity removes rv5's significance (section 6.3).
11. **Power.** The pre-test MDE for R2 at 1 minute was about 0.05–0.08% RMSE. Effects smaller than that can't be ruled out, but they would be economically negligible (far below the ±0.5% threshold).
12. **The credible-source event study** rests on 100 automated events in 64 games. Its pre-specified replication was not confirmed.

**What the results don't show**
- They don't show that social media never moves prediction markets. They show no *minute-level forecasting gain from public Bluesky posts* during *live NBA games*.
- Slower information (pre-game news), other platforms, verified injury events and markets with less on-field information (Experiment 6: political markets) are still open questions.

## 9. Reproducibility: scripts, frozen configurations and run order

**Frozen inputs** (hashes in the approved spec and `logs/experiment_log.md`):

| File | SHA-256 (first 8) |
|---|---|
| `config/phase1_config.json` | 7da485d6 |
| `config/phase2_feature_spec.json` | cd3b0a09 |
| `config/phase2_metrics_addendum.json` | 70fd9e56 |
| `config/final_holdout_spec_APPROVED.json` | 032e8d82 |
| `data/processed/expanded/split_manifest.csv` | d7bb4199 |
| `data/processed/social/feature_groups.json` | dbc1d4db |
| `code/build_social_posts.py` | 1faa61bc |
| `code/phase2_features.py` | a5100cdd |
| `code/phase3_holdout.py` | 7e1683ff |

**Run order** (from `research_extension/`, with the Phase 1/2 data in place; archive A):

```bash
.venv/bin/python code/phase3_holdout.py --mode rehearsal      # dev -> val; reproduces Phase 2 exactly
.venv/bin/python code/phase3_holdout.py --mode devinternal    # 31 -> 31 development games
.venv/bin/python code/phase3_holdout.py --mode final          # 149 -> 202; writes results/final/
.venv/bin/python code/phase3_allposts.py                      # builds minute_panel_allposts.parquet
.venv/bin/python code/phase3_holdout.py --mode final --skip-extras \
    --panel data/processed/social/minute_panel_allposts.parquet --out results/final_allposts
cd code && ../.venv/bin/python phase3_report.py               # validation_vs_test.csv + figures/final/
```

**What the holdout script checks:**
- `phase3_holdout.py` refuses to run if the approved spec's hash has changed.
- The rehearsal reproduced the Phase 2 primary and placebo results exactly (max difference 0.0) before the test split was loaded.

**Outputs:**

| File | Contents |
|---|---|
| `results/final/master_final_results.csv` | All 247 test comparisons (primary, reference, secondary) |
| `results/final/validation_vs_test.csv` | Each test row with its validation and dev-internal result |
| `results/final/sensitivity_results.csv` | Core-110, ESPN-excluded, OLS |
| `results/final_allposts/` | All-retrieved-posts sensitivity |
| `results/final/placebo_tests.csv`, `event_studies.csv`, `event_paths.csv` | Placebos and event studies |
| `results/final/dependence_adjusted_primary.csv` | Holm p under date/team SE inflation (added after the results were seen; presentation only) |
| `results/final/price_predictions_h{1,5,15}.parquet` | Row-level test predictions for every model (not in git) |
| `figures/final/` | 5 figures (primary CI plot, ablation, trading, event paths, robustness) |

**Added after the test results were seen:**
- **Two analyses:**
  - the dependence-adjusted Holm conversion (`dependence_adjusted_primary.csv`);
  - the cross-sensitivity robustness summary (`fig_final_robustness_test.png` and the robust/fragile labels in `consolidated_results.csv`).
- **Presentation and reproduction steps:**
  - figure layout fixes;
  - the consolidated table (`code/final_consolidated_table.py`);
  - the rv5 placebo per-draw export (`code/export_rv5_placebo_draws.py`; a deterministic re-execution that reproduced the logged summary exactly).

None of these refits a model or changes a pre-specified test statistic. The full list is in `docs/final_research_integrity.md`, section 5.
