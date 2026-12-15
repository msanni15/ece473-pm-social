# Can social posts improve market forecasts?

> **Integration note (Dec 15, 2026, Alicia Cheng, branch `final-research-integration`):**
> - Percentages in this document were converted to the project convention: **percentage change in forecasting error, negative = improvement**. That is minus the "gain" Misimi originally reported, with gain intervals [low, high] becoming [−high, −low].
> - Statements about the 202 NBA test games were updated.
> - Document links were renumbered: 14→16, 15→17, 16→18, 17→19.
> - Everything else is Misimi's original wording. The original is in commit `dce9bf4`; her result CSVs are unchanged in `results/misimi*/`, with standardized copies in `results/misimi_standardized/`.

ECE 473 · Experiments 2 and 6 · Design review · December 14, 2026

**Question for feedback.** Would you keep the three Senate races as a descriptive pilot and reserve a formal comparison of market types for elections on different dates? We want to test whether posts add predictive information beyond public signals. This design cannot identify a causal effect of posting.

## 1. What should a social model beat?

At each cutoff, predict the change in market log-odds using the last observed trade. On identical rows, compare an unchanged price, a market-specific baseline and that baseline plus social features. Use ridge regression with training-only scaling. The primary metric is RMSE, with MAE and probability-scale errors as checks. Count Bluesky posts only after both creation and indexing.

## 2. Politics · Does dispersed information arrive early?

Train on Texas, Michigan and Alaska Senate contracts from October 20–29 UTC. Evaluate from October 30 through November 3. Exclude training targets that cross the cutoff. One hour is primary. Six and 24 hours are exploratory. Control for price history, trading, time and lagged news. Compare volume alone with candidate imbalance, election topics, directional language, first-seen text and source links.

After the pilot, we added controls for other races’ price moves and volatility. We also swapped states’ posts, delayed posts, capped prolific authors and checked nonoverlapping windows. Three races share one election, so we report descriptive estimates without an election-level significance test.

## 3. Basketball · Does the platform matter?

Train on 62 development games and validate on 87 games. A separate October-to-November check removes calendar overlap. Compare Bluesky, Mastodon and both against prices, trades and live game state at 1, 5 and 15 minutes. Use identical activity features, paired game resampling and Holm adjustment across nine contrasts. Reddit’s six-month research delay excludes this season.

## 4. What changes our interpretation?

With broader search coverage, the 24-hour Senate model reduced RMSE 3.27% versus the fitted baseline but had 38.25% higher error than holding price fixed. At six hours it beat both, yet a wrong-state comparison weakened the case for race-specific information. The primary one-hour model lost to both benchmarks.

Only 55 of 12,529 eligible one-minute NBA rows had both platforms active. No planned contrast survived adjustment. We treat the platform comparison as exploratory; it was not evaluated on the 202 test games. **Update, Dec 15, 2026:** the 202 NBA test games have since been evaluated once, under the specification approved by Alicia, for the pre-specified Bluesky hypotheses (Experiments 1, 3, 4 and 5, trading and the combined model; `docs/15_final_holdout_results.md`). Experiments 2 and 6 were not evaluated on them.
