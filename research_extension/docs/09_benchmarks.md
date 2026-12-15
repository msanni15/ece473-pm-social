# Benchmark models on the corrected dataset (development → validation)

> **Status update (Dec 15, 2026):**
> - The 202 NBA test games have since been evaluated **once**, for the pre-specified hypotheses, under `config/final_holdout_spec_APPROVED.json` (`docs/15_final_holdout_results.md`).
> - Statements below about the test games, and paths to review files, describe the state when this document was written. The current human-validation package is `review/human_validation/`.
> - The master summary is `MASTER_RESEARCH_SUMMARY.md`.

## Design
- **Training:** the 62 eligible development games.
- **Evaluation:** the 87 eligible validation games, evaluated **once**.
- **Test games:** not loaded for modelling (the code asserts this).
- **Data:** corrected throughout (trade-only prices, observable-time posts, standardised queries with the relevance rule).
- **Model:** ridge α = 1; OLS gives the same results to 0.03 points.
- **Inference:** whole-game bootstrap (10,000 draws), game-level sign-flip p-values, and Holm correction within the Bluesky family (M3 vs M2 × 3 horizons).

**Results files** (`results/phase1/benchmarks/`):
- `benchmark_comparisons.csv`: all comparisons, sensitivities, training-size runs and OLS;
- `benchmark_absolute_errors.csv`: absolute errors;
- `validation_predictions_h*.parquet`: predictions.

## Absolute errors (log-odds), validation, 87 games
| Horizon | Rows | M0 RMSE | M1 RMSE | M2 RMSE | M3 RMSE | M0 MAE | M2 MAE | M3 MAE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 min | 12,529 | 0.2644 | 0.2641 | 0.2587 | 0.2588 | 0.1436 | 0.1501 | 0.1504 |
| 5 min | 12,181 | 0.5869 | 0.5837 | 0.5753 | 0.5772 | 0.3686 | 0.3779 | 0.3786 |
| 15 min | 11,311 | 1.0268 | 1.0247 | 1.0194 | 1.0320 | 0.6778 | 0.6860 | 0.6966 |

## Paired comparisons (% change in RMSE, 95% whole-game interval)
| Horizon | M1 vs M0 (market) | M2 vs M0 (market + game) | M2 vs M1 (game state added) | **M3 vs M2 (Bluesky added)** | Bluesky: sign-flip p / Holm p | Games where Bluesky helped |
|---|---|---|---|---|---|---:|
| 1 min | −0.13 [−0.40, +0.14] | **−2.17 [−2.95, −1.29]** | −2.04 [−2.74, −1.24] | **+0.05 [+0.01, +0.11]** | 0.040 / 0.040 | 37/87 |
| 5 min | −0.53 [−0.95, −0.12] | **−1.97 [−2.99, −0.98]** | −1.44 [−2.29, −0.60] | **+0.32 [+0.09, +0.56]** | 0.008 / 0.017 | 36/87 |
| 15 min | −0.21 [−1.05, +0.56] | −0.72 [−3.12, +1.40] | −0.51 [−2.32, +1.10] | **+1.23 [+0.43, +2.11]** | 0.006 / 0.017 | 34/87 |

**MAE % change, M2 vs M0:** +4.5 (1 min), +2.5 (5 min) and +1.2 (15 min). In other words, worse than no change by absolute error.

## Pre-specified sensitivities (M3 vs M2, RMSE %)
| Analysis | Games | 1 min | 5 min | 15 min |
|---|---:|---|---|---|
| Primary | 87 | +0.05 [+0.01, +0.11] | +0.32 [+0.09, +0.56] | +1.23 [+0.43, +2.11] |
| Include games failing only E3 (trade coverage) | 94 | +0.04 [−0.00, +0.09] | +0.35 [+0.08, +0.62] | +1.23 [+0.36, +2.15] |
| All retrieved posts (no relevance rule) | 87 | +0.06 [−0.06, +0.19] | −0.02 [−0.14, +0.09] | +0.04 [−0.11, +0.20] |
| Exclude ESPN-flagged games | 81 | +0.05 [+0.00, +0.10] | +0.21 [−0.01, +0.43] | +0.83 [+0.03, +1.71] |

**Market + game vs no change (M2 vs M0, 1 min)** stays significant across all sensitivities: −2.08% with low-trade games included, and −2.51% excluding ESPN-flagged games.

## Effect of sample size, with no new social information (validation, RMSE %)
| Training games | M2 vs M0, 1 min | M3 vs M2, 1 min | M3 vs M2, 5 min | M3 vs M2, 15 min |
|---:|---|---|---|---|
| 8 (pilot) | −0.31 [−1.39, +0.97] | +0.24 [+0.07, +0.42] | +0.71 [+0.12, +1.47] | +2.69 [+0.22, +6.41] |
| 31 (pilot + October) | −1.95 [−2.77, −1.02] | +0.14 [+0.03, +0.27] | +0.13 [+0.00, +0.26] | +0.92 [+0.37, +1.54] |
| 62 (all development) | −2.17 [−2.95, −1.29] | +0.05 [+0.01, +0.11] | +0.32 [+0.09, +0.56] | +1.23 [+0.43, +2.11] |

**Evaluation size:** with 87 validation games, the 95% interval for the 1-minute Bluesky comparison spans 0.10 points. On the corrected data it spanned 0.28 points in the original 34-game test (0.54 with the original features).

## Interpretation (exploratory; validation was used once, test untouched)
1. **Market + game state** beats no change on new games at 1 and 5 minutes (−2.2%, −2.0% RMSE). This replicates the corrected development result in a larger, independent set of games. It does **not** hold at 15 minutes, and it **reverses under MAE**: the model wins on large moves and loses on typical ones. Most of the gain comes from game state, especially ESPN's win probability (M2 vs M1).
2. **The original Bluesky activity features don't improve forecasts on new games.**
   - **With relevance-filtered posts,** they make forecasts slightly but significantly **worse** at every horizon. This survives Holm correction, and the harm grows with horizon.
   - **With all retrieved posts,** the effect is indistinguishable from zero.
   - **Taken together:** these features carry no stable predictive information about price changes. Adding them mostly adds estimation noise, which shrinks as the training set grows (+0.24% → +0.14% → +0.05% at 1 minute) but never turns into a gain.
3. **Phase 2 implication.** Every new feature group must beat M2 on the frozen test split. Each group should be added parsimoniously (few features, or one pre-specified summary per group), because with about 60 training games even 8 extra features cost accuracy. If an experiment needs a model with a heavier penalty, its alpha should be tuned on the **validation** split, and that tuning must be reported.
