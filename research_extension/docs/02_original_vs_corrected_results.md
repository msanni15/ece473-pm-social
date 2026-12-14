# Original vs corrected results (original 66 games, EXPLORATORY)

## Design held fixed
- **Split:** train on the pilot + October games (32), test on the November games (34).
- **Model:** ridge α = 1, scaling fitted on training data only. OLS results are in the CSV.
- **Inference:** whole-game paired bootstrap, 10,000 draws, seed 473, plus game-level sign-flip p-values.

**Exploratory label.** The 34 test games were examined by the original study, so these comparisons show how each correction moves the estimates. They are not fresh confirmatory tests.

**Data:**
- `results/phase1/corrections/variant_comparisons.csv` (all horizons, OLS and ridge);
- `sensitivity_extremes_stages_liquidity.csv`;
- `price_measurement_bounce.csv`.

**Models:**
- M0: no change.
- M1: market features.
- M2: market + game state.
- M3: M2 + the original Bluesky activity features.

Negative = lower error than the reference.

## 1-minute horizon (primary)

| Version | Rows | M2 vs M0: RMSE % [95% CI] | M2 vs M0: MAE % | M3 vs M2 (Bluesky): RMSE % [95% CI] | Bluesky p (sign-flip) | Games where Bluesky helped |
|---|---:|---|---:|---|---:|---:|
| Original, exact published sample rule | 4,661 | −2.58 [−4.09, −0.96] | +7.60 | −0.07 [−0.35, +0.19] | 0.60 | 19/34 |
| Original, Phase 1 row rule (1.8) | 4,797 | −2.22 [−3.36, −1.05] | +7.78 | −0.05 [−0.29, +0.18] | 0.65 | 20/34 |
| + trade-only prices (1.6) | 4,797 | −2.21 [−3.34, −1.04] | +8.41 | −0.06 [−0.30, +0.18] | 0.65 | 19/34 |
| + observable-time post timestamps (1.2) | 4,797 | −2.22 [−3.36, −1.05] | +7.78 | −0.03 [−0.28, +0.20] | 0.78 | 17/34 |
| + standardised queries and relevance rule (1.1) | 4,797 | −2.22 [−3.36, −1.05] | +7.78 | +0.10 [−0.03, +0.26] | 0.15 | 17/34 |
| Standardised queries, no relevance rule (sensitivity) | 4,797 | −2.22 | +7.78 | +0.14 [−0.20, +0.59] | 0.57 | 22/34 |
| **All corrections** | 4,797 | **−2.21 [−3.34, −1.04]** | **+8.41** | **+0.10 [−0.03, +0.26]** | 0.14 | 18/34 |

## All horizons, all corrections (`V4_all_corrections`)

| Horizon | Rows | M1 vs M0 RMSE % | M2 vs M0 RMSE % [CI] | M2 vs M0 MAE % | M3 vs M2 RMSE % [CI] |
|---|---:|---:|---|---:|---|
| 1 min | 4,797 | +0.02 | −2.21 [−3.34, −1.04] | +8.41 | +0.10 [−0.03, +0.26] |
| 5 min | 4,661 | −0.88 | −2.63 [−3.70, −1.56] | +4.48 | −0.04 [−0.25, +0.19] |
| 15 min | 4,321 | −1.63 | −4.08 [−6.36, −1.83] | +1.69 | −0.40 [−1.04, +0.28] |

## What each correction changed, and why
1. **Sample rule (−2.58 → −2.22).**
   - **Why it moved:** the original kept only minutes where both the 1- and 5-minute targets existed, which drops the last five minutes of each game. Those late minutes, where prices are near 0 or 1, are where "no change" does relatively well, because large final moves are hard to predict.
   - **What it shows:** keeping them makes the market + game gain smaller. This is a sample definition, not a data error.
2. **Trade-only prices (negligible).** The retired CLOB series filled only about 1% of in-game minutes.
3. **Observable-time timestamps (Bluesky −0.05 → −0.03).** About 3% of posts move one minute later. The small apparent Bluesky gain shrinks, consistent with a little look-ahead in the original timing.
4. **Standardised queries (Bluesky → +0.10).**
   - **More data:** in-game Bluesky volume roughly doubles overall, and increases about 9× for the teams originally searched by full name.
   - **No gain:** with far better coverage, the Bluesky features still don't reduce forecast error. The point estimate now leans slightly **worse**, though the interval includes zero.
   - **Why it matters:** this rules out the explanation that the original null came from near-empty data for half the teams.
   - **No relevance filter:** the estimate is noisier, with a wider interval.
5. **All corrections combined.** Conclusions are unchanged and more robust:
   - Bluesky activity adds no detectable improvement at 1, 5 or 15 minutes.
   - Every 95% interval includes zero.
   - The 1-minute interval is now narrow: −0.03% to +0.26%.

## Sensitivity of the market + game gain (all corrections, 1 minute)

| Analysis | M2 vs M0 RMSE % [CI] | MAE % | M3 vs M2 RMSE % [CI] |
|---|---|---:|---|
| All rows | −2.21 [−3.34, −1.04] | +8.41 | +0.10 [−0.03, +0.26] |
| Exclude prices outside 5–95% | −1.88 [−3.24, −0.66] | +3.11 | +0.08 [−0.07, +0.29] |
| Exclude minutes at the 1%/99% clip | −2.89 [−4.08, −1.77] | +2.21 | +0.08 [−0.05, +0.24] |
| Winsorised target (training 0.5/99.5%) | −2.55 [−3.68, −1.37] | +7.22 | +0.11 [−0.06, +0.31] |
| Probability scale | −1.14 [−2.64, +0.84] | +4.29 | +0.14 [−0.07, +0.42] |
| Q1 / Q2 / Q3 | −3.32 / −2.60 / −2.64 | +4.3 / +3.0 / +9.9 | +0.12 / +0.11 / +0.25 [+0.01, +0.53] |
| Q4 first 6 min / last 6 min | −3.43 / −1.07 [−2.56, +0.59] | +4.9 / +17.6 | +0.02 / +0.06 |
| Price in 0.7–0.9 | −4.60 [−6.00, −3.45] | −2.54 | +0.04 |
| Test liquidity: high / middle / low | −3.29 / −2.01 / −1.02 [−3.49, +2.26] | +3.0 / +8.1 / +14.8 | +0.06 / +0.12 / +0.14 |
| Train on October only / pilot only | −2.33 / **+0.82** | +7.4 / +18.6 | +0.15 / **+0.60 [+0.23, +1.05]** |

The subsets were pre-specified, but they are many. The one nominally significant Bluesky subset (Q3, +0.25%, *worse*) would not survive multiple-testing correction.

## Price measurement (1.5)
| Price used for features and target | Lag-1 autocorrelation | M1 vs M0 | M2 vs M0 | Price lags only | ESPN gap only |
|---|---:|---:|---:|---:|---:|
| Last trade (primary) | −0.048 | +0.02 | −2.21 | +0.19 | −1.51 |
| Median of the last 5 trades | +0.010 | +0.01 | −2.69 | +0.21 | −1.66 |
| Minute VWAP (artefact-prone) | +0.165 | −0.87 | −11.11 | −0.53 | −5.43 |
| Last-trade features, median-of-5 target | — | −0.23 | −2.00 | — | — |

**Bounce does not explain the market model's gain:**
- the price-lag features alone don't beat "no change";
- the gain survives a bounce-resistant price.

**Where the gain comes from:** the market moves toward ESPN's win probability. VWAP inflates predictability (the averaging artefact found in Milestone II) and is not used.

## Interpretation for the paper
- **Bluesky null:** "Bluesky activity features did not detectably improve next-minute forecasts" is robust to every correction. The corrected interval rules out improvements larger than about 0.03%; the point estimate is slightly worse than without Bluesky.
- **Market + game state:** "Market + game state beats no change" needs a qualifier:
  - it holds for squared error (dominated by large moves and minutes near the clip);
  - it is reversed for absolute error;
  - it is not significant on the probability scale;
  - it is largest in liquid games and mid-to-late game states.
