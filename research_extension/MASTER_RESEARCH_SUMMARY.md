# Master research summary: social media and prediction markets (ECE 473)

**Who and what:**
- **Authors:** Alicia Cheng and Misimi Sanni.
- **Branch:** `final-research-integration`; integrated Dec 15, 2026.
- **Convention:** all percentages are **changes in forecasting error (RMSE), negative = improvement**.
- **Supporting files:**
  - full numbers: [`docs/master_results_table.md`](docs/master_results_table.md);
  - NBA holdout detail: [`docs/15_final_holdout_results.md`](docs/15_final_holdout_results.md);
  - integrity disclosures: [`docs/final_research_integrity.md`](docs/final_research_integrity.md).

## 1. Research objective
**Question:** does public social-media activity contain information that prediction-market prices have not yet absorbed? We test it in two settings:
- live NBA game markets on Polymarket, where the main study holds out 202 games;
- three US Senate markets, as a cross-market comparison.

**Measure:** whether adding social-media features to a model that already sees the market and the game state makes out-of-sample forecasts of the next price change (or trading activity) more accurate.

## 2. Hypotheses

| ID | Hypothesis: adding … improves forecasts | Owner | Evaluation |
|---|---|---|---|
| R2 (original question) | Bluesky activity (8 features) to market + game state (M2), next 1/5/15-min price change | Alicia | Frozen holdout, 149 → 202 games |
| E1 content | Sentiment, predictions, availability, tactical, breaking, opinion and reaction features (15) to M3 | Alicia | Frozen holdout |
| E3 novelty | Potentially new-information features (2) to M3 | Alicia | Frozen holdout |
| E4 credibility | Credible-source features (3) to M3 + content | Alicia | Frozen holdout; plus an event study |
| E5 timing | Recency, non-scoring and decay-weighted features (8) to M3 | Alicia | Frozen holdout |
| Combined | All 45 social features to M2 | Alicia | Frozen holdout |
| Trading (H7) | Activity + content to a trading model (A2), for 5-minute volume, trade count, volatility and buying pressure | Alicia | Frozen holdout |
| E2 cross-platform | Bluesky vs Mastodon activity (4 features each) to M2 | Misimi | Validation only, 62 → 87 games |
| E6 political markets | Social features to a market + news baseline in 3 Senate markets (1 h primary; 6 h and 24 h) | Misimi | Descriptive pilot, one election |

## 3. Data and evaluation samples

**NBA, 2026–27 season, Oct 20 – Dec 13:**
- **Games:** 367 collected; **351 eligible**.

  | Split | Games | Dates |
  |---|---|---|
  | Development | 62 | Oct 21 – Nov 10 |
  | Validation | 87 | Oct 20 – Nov 10 |
  | Test | **202** | Nov 11 – Dec 13 |

  The split manifest was frozen before any evaluation (SHA-256 `d7bb4199…`).
- **Market data:** 49,559 in-game minutes and 895,338 in-game Polymarket trades. Prices are end-of-minute last trades.
- **Bluesky data:** 163,505 posts retrieved by standardized team queries. 97,124 were retained by the relevance rule, and 37,286 are unique in-game posts.
- **Final holdout rows:**
  - price: 27,892 / 27,084 / 25,064 rows at 1 / 5 / 15 min;
  - trading: 27,072 rows.
- **Mastodon (E2):** 1,844 posts from one public server. Only 55 of 12,529 validation minutes had both platforms active.

**Senate (E6):**
- Texas, Michigan and Alaska Democratic-side contracts, Oct 20 – Nov 3, 2026.
- 18,686 trades.
- Bluesky race posts: 12,505 with the initial search, 44,259 with a broader search.
- Training ran to Oct 30 00:00 UTC; evaluation to Nov 4 00:00 UTC.

**Independent reproduction (Misimi).**
- She rebuilt all 149 development and validation games from scratch: 4,080 Bluesky query windows, 403,779 trades.
- **All 36,021 validation targets** (12,529 + 12,181 + 11,311 across the three horizons) exactly matched the archived Phase 1 files.
- Market + game-state forecasts differed by at most 1.11 × 10⁻¹⁶.
- Re-collected Bluesky posts gave slightly different activity forecasts (largest gaps 0.007 / 0.011 / 0.050 log-odds). That is expected, because live search results change.

## 4. Methods (shared core)

**Model and data:**
- **Target:** the change in home-win log-odds over the next 1, 5 or 15 minutes. For trading: future 5-minute volume, trade count, realised volatility and buying pressure.
- **Estimator:** ridge regression (α = 1) with training-only standardization and no tuning. Every pair of models is compared on identical rows.
- **Timing:** social features use only posts already observable, meaning max(created, indexed) ≤ t.

**Inference:**
- 95% paired **whole-game bootstrap** (10,000 draws).
- Game-level **sign-flip** p-values.
- **Holm** correction within each pre-specified family; Benjamini–Hochberg for secondary comparisons.
- Date-cluster bootstrap and date/team sandwich ratios as dependence checks.
- Circular **time-shift placebos** (200 draws).
- Event studies with placebo minutes.

**Decision rules** (NBA holdout, frozen):

| Verdict | Rule |
|---|---|
| Supported | Interval below 0, and Holm p < 0.05 |
| Significantly worse | Interval above 0, and Holm p < 0.05 |
| Negligible | Interval entirely within **±0.5%** (the pre-specified practical threshold) |
| Inconclusive | Anything else |

**E2:** the same estimator and inference, with Holm correction across her 9 planned contrasts, on development → validation only.

**E6:** hourly and minute-bar models. There are no significance tests, because three contracts in one election give no valid basis for them.

## 5. Results

### 5.1 NBA price forecasts: holdout-confirmed null

**Baseline.** The market + game-state model beats "no change" by −1.34% / −1.62% / −2.51% (1 / 5 / 15 min; all p < 0.001). That is on the **log-odds scale** only. On the probability scale it beats no change only at 1 minute (−0.73%), and is worse at 5 and 15 minutes (+0.86%, +1.63%).

| Hypothesis | 1 min | 5 min | 15 min | Verdict (holdout) |
|---|---|---|---|---|
| R2 original activity | +0.010 [−0.002, +0.022] | +0.006 [−0.020, +0.032] | **+0.093** [+0.029, +0.155], Holm p 0.011 | Unsupported: negligible at 1 and 5 min, worse at 15 |
| E1 content | **+0.050** [+0.019, +0.081], Holm p 0.007 | +0.055 [−0.043, +0.156] | **+0.343** [+0.074, +0.628], Holm p 0.031 | Unsupported: worse at 1 and 15 min |
| E3 novelty | +0.001 [−0.004, +0.006] | +0.000 [−0.003, +0.004] | −0.008 [−0.152, +0.134] | Unsupported: negligible at every horizon |
| E4 credibility | +0.009 [−0.003, +0.021] | +0.013 [−0.025, +0.051] | **+0.166** [+0.041, +0.292], Holm p 0.032 | Unsupported: worse at 15 min |
| E5 timing | **+0.025** [+0.008, +0.043], Holm p 0.017 | +0.027 [−0.023, +0.077] | +0.061 [−0.032, +0.153] | Unsupported: worse at 1 min |
| Combined (45 features) | **+0.101** [+0.054, +0.150], Holm p < 0.001 | +0.126 [−0.009, +0.264] | **+0.653** [+0.279, +1.044], Holm p 0.002 | Unsupported: worse at 1 and 15 min |

**Practical significance.** Every price interval lies above −0.5%, so any improvement too small to matter is all that can't be ruled out. Several "significantly worse" intervals are entirely inside +0.5%: statistically detectable, but practically negligible harm.

**Robustness and placebo:**
- The conclusion "no improvement" holds in every pre-specified sensitivity: core-110 games, ESPN-flagged games excluded, OLS, all retrieved posts, and the date-cluster interval.
- Correctly timed social features do no better than time-shifted placebos.

**Validation vs test:**
- No price comparison improved in either sample.
- Validation and test agree in direction for 16 of 19 primary comparisons.
- The penalty from adding features shrinks as training data grows. For example, the combined model at 1 minute goes from +0.31% in validation to +0.10% on test.

### 5.2 Trading behaviour: one suggestive, fragile volatility result

| Target (5 min) | Δ [95% CI] | Holm p | Verdict |
|---|---|---|---|
| Volume | +0.20 [−0.07, +0.49] | 0.49 | Negligible |
| Trade count | +0.16 [−0.28, +0.61] | 0.49 | Inconclusive |
| **Realised volatility** | **−0.43 [−0.70, −0.16]** | **0.014** | **Supported under the pre-specified rule; suggestive and fragile** |
| Buying pressure | +0.15 [−0.06, +0.37] | 0.49 | Negligible |

**The volatility result is not robust evidence of predictive value:**
1. **Not seen in validation:** +0.02% [−0.43, +0.49].
2. **Small:** the point estimate is below the 0.5% practical threshold.
3. **Sensitive to team dependence:** Holm p rises to 0.12–0.18 when games sharing a team are allowed to be correlated (a post-hoc conversion).
4. **Multiplicity:** it is one success among 22 Holm-tested comparisons.
5. **Automated features:** the gain comes mainly from the unverified automated CONTENT features.

**What does support it:**
- it beat all 200 time-shifted placebos (best placebo −0.185%);
- MAE also improved (−0.47%);
- it held in every available sensitivity (core-110 −0.73%, ESPN-excluded −0.44%, all posts −0.35%).

**Missing check:** the OLS sensitivity was **not run** for trading targets.

Full account: [`docs/final_volatility_finding.md`](docs/final_volatility_finding.md).

### 5.3 Event studies (E4 and related): no confirmed post-event price move
- **Credible-source injury posts, pre-specified replication on test:** +0.049 log-odds [−0.004, +0.106], placebo p = 0.055, on 100 events in 64 games. **Not confirmed.**
  - In development + validation it was +0.049 [+0.002, +0.103], one of 18 windows.
  - The events are automated and unverified.
- **Other event types** (potentially novel or repeated availability posts, fan posts, strong sentiment): no move beyond the placebo range.

### 5.4 E2 cross-platform (Misimi): validation-only null
On 62 → 87 validation games, adding Bluesky, Mastodon or both to M2:

| Comparison | 1 min | 5 min | 15 min |
|---|---|---|---|
| Bluesky vs M2 | +0.032 [−0.006, +0.071] | +0.040 [−0.009, +0.091] | +0.160 [+0.046, +0.276] |
| Mastodon vs M2 | +0.022 [−0.007, +0.060] | −0.001 [−0.016, +0.015] | −0.008 [−0.019, +0.003] |
| Both vs Bluesky | +0.025 [−0.005, +0.065] | −0.000 [−0.017, +0.018] | −0.008 [−0.019, +0.001] |

**Significance:** none of the 9 planned contrasts passed Holm (minimum adjusted p = 0.082).

**Forward check** (31 October → 36 November games): +0.012% (Bluesky), +0.003% (Mastodon), +0.003% (both vs Bluesky); none significant.

**Status:** **unsupported, validation-only**. Mastodon coverage is too sparse to rank platforms, and Reddit was unavailable (its research access has a six-month delay). The test games were not used.

### 5.5 E6 political markets (Misimi): descriptive, no support

| Horizon | Initial search vs market + news | Broader search vs market + news | Broader search vs no change |
|---|---|---|---|
| **1 h (primary)** | +0.44 | +0.70 | +4.82 |
| 6 h | +1.41 | −1.13 | −2.83 |
| 24 h | +0.08 | −3.27 | **+38.25** |

**Status: unsupported, descriptive.**
- The primary 1-hour model got worse with both searches.
- The 6-hour improvement fails a wrong-race check: one swapped-race assignment did better than the correct one.
- The 24-hour improvement over the fitted baseline still leaves forecasts 38% worse than no change.
- With one election and three contracts, there are no significance tests and no market-type comparison.

## 6. Status of every hypothesis

| Hypothesis | Status | Evidence level |
|---|---|---|
| R2 original activity (price) | Unsupported (negligible at 1 and 5 min; worse at 15) | Holdout-confirmed |
| E1 content (price) | Unsupported (worse at 1 and 15; negligible at 5) | Holdout-confirmed |
| E3 novelty (price) | Unsupported (negligible) | Holdout-confirmed (automated proxy) |
| E4 credibility (price) | Unsupported (negligible at 1 and 5; worse at 15) | Holdout-confirmed (automated proxy) |
| E5 timing (price) | Unsupported (worse at 1; negligible at 5 and 15) | Holdout-confirmed |
| Combined (price) | Unsupported (worse at 1 and 15; negligible at 5) | Holdout-confirmed |
| Trading: volume, buying pressure | Unsupported (negligible) | Holdout-confirmed |
| Trading: trade count | Inconclusive | Holdout |
| **Trading: 5-minute volatility** | **Supported under the pre-specified rule; suggestive and fragile** | Holdout, not replicated in validation |
| E4 credible-source event replication | Not confirmed | Exploratory replication on holdout |
| E2 cross-platform | Unsupported | Validation-only (exploratory) |
| E6 political markets | Unsupported (primary horizon worse) | Descriptive (exploratory) |

**Overall:**
- At the resolutions we can measure, public social-media posts did not improve forecasts of price changes in live NBA markets. That conclusion is holdout-confirmed and robust across every sensitivity.
- The same held in a small descriptive Senate pilot, and in a validation-only platform comparison.
- The single positive result, a 0.43% gain in 5-minute volatility forecasts, needs replication on new games with human-verified content labels before it is treated as a finding.

## 7. Main limitations
Full list in `docs/final_research_integrity.md` and `docs/15_final_holdout_results.md`, section 8.
- **Market data:** last-trade minute prices; no order books; one-minute resolution.
- **Bluesky coverage:** one sparse platform. Mastodon was thinner still, and Reddit was unavailable.
- **Unverified features:** all content, novelty, credibility and author-role features are automated and not human-verified. The human-validation package (about 110 minutes each) is in `review/human_validation/`.
- **Design:**
  - Development and validation overlap in dates. The test period is strictly later.
  - The study covers one part of one NBA season, and uses linear models only.
  - Holm correction is applied within each family only.
- **Political markets:** one election, three contracts, no inference.
- **Missing sensitivity:** OLS for trading targets was not run.
- **Added after the results:** two analyses (dependence-adjusted Holm p-values, retrospective robustness labels), plus the regenerated placebo values. All are disclosed.
- **Privacy:** post-level data is excluded from the public branch but remains in earlier public commits (`docs/privacy/PRIVACY_REVIEW.md`).
