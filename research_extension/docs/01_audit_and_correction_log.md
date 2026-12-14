# Methodological audit and correction log

**Scope.** This audit covers the original 66-game study:
- development (pilot) 8 games;
- the October 24-game extension;
- the November 34-game replication.

All analyses below run on those 66 games. The November test games were already examined by the original study, so **every corrected result here is exploratory**.

**Reproduction first.** The original outputs reproduce from the repository:
- forecasting results to within 1.6 × 10⁻¹² (floating-point rounding);
- the scoring-reaction and human-review outputs byte for byte;
- 47 of 47 tests pass.

The originals are saved in `reproduction/original_outputs/`. My framework (`code/rx_framework.py`) reproduces the published November comparison exactly: **−2.584% [−4.086, −0.962]** for market + game vs no change, and **−0.073% [−0.349, +0.189]** for Bluesky, on the same 4,661 rows.

## Summary of findings and actions

| # | Issue | Evidence | Severity | Action | Effect on results |
|---|---|---|---|---|---|
| 1.1 | **Inconsistent search queries.** 11 teams were searched by nickname, 19 by quoted full name (OKC by "OKC Thunder"). | In-game posts per minute: 0.53 for nickname teams vs 0.041 for full-name teams, a **12.8×** gap. Half the team-games had almost no signal, and the "imbalance" feature partly measured which query was used. | **High** (measurement validity) | Every team now gets the same query types (full name, nickname, one alias where common), with one uniform relevance rule; all posts are kept with flags. All 66 games were re-collected; the original data is untouched. | Gap falls to **1.6×**; full-name teams go from 0.041 to 0.384 posts per minute; no team-game has zero in-game posts. Bluesky effect: **−0.054% → +0.103%** [−0.030, +0.261]. Still a null; the original null was not caused by sparse coverage. |
| 1.2 | **Look-ahead in post timing.** Posts were binned at min(created, indexed); `created_at` is set by the client. | 244 of 7,472 in-game posts (3.3%) were counted a minute before Bluesky indexed them. 426 posts carry a `created_at` later than their `indexed_at` (client clock skew). 99th percentile indexing delay: 279 s. | Medium | Primary rule is now `observable_at = max(created, indexed)`. ESPN and Polymarket alignment checked (see below). | Bluesky effect −0.054% → **−0.033%**, games improved 20 → 17. The look-ahead slightly flattered Bluesky; the conclusion is unchanged. |
| 1.3 | **Extreme observations dominate RMSE.** | The top 1% of minutes give 36% of the squared error; 11% of minutes sit at the 1%/99% clip; 18.7% of 1-minute changes are exactly zero. | Medium (interpretation) | RMSE stays primary; MAE added. Pre-specified sensitivities: excluding prices outside 5–95%; excluding minutes at the clip; target winsorised at the training 0.5/99.5% quantiles; probability-scale errors; game stage; probability range. | **The market + game gain depends on the metric.** RMSE −2.21% (CI excludes 0), but **MAE +8.4% worse**, and on the probability scale −1.14% [−2.64, +0.84]. The model helps on large moves near the clip and hurts on typical minutes, where "no change" is best. Bluesky is ≈0 in every subset. |
| 1.4 | **Game selection and liquidity.** The pilot was chosen for liquidity (listed volume ≥ $250k). | Median in-game volume: $6,268/min in the pilot vs $3,726 (Oct) and $2,596 (Nov). | Medium | Objective eligibility rules for the expanded data, fixed before collection (`config/phase1_config.json`); no exclusions based on social activity or results. | Market + game gain by test-game liquidity: high −3.29%, middle −2.01%, low −1.02% [−3.49, +2.26]. Trained on the 8 pilot games alone, the model is **worse** than no change (+0.82%) and Bluesky is **significantly worse** (+0.60% [+0.23, +1.05]): small, unrepresentative training samples overfit. |
| 1.5 | **Last-trade bounce.** | Lag-1 autocorrelation of 1-minute log-odds changes: −0.048 for last trade, +0.010 for median of the last 5 trades, +0.165 for minute VWAP. | Low | Bounce-resistant price (median of last 5 trades) as a sensitivity; ablation of the market model. | **Bounce does not explain the gain.** Price lags alone: +0.02% (no gain). Median-of-5 price: −2.69%. Last-trade features with a median-of-5 target: −2.00%. The gain comes mostly from **ESPN's win probability minus the market price**: alone −1.51%; removing it shrinks the full model's gain to −1.13%. VWAP prices give a spurious −11% (the known VWAP timing artefact), so VWAP is not used. |
| 1.6 | **Price history retired.** CLOB 1-minute prices return HTTP 410. | See `03_polymarket_diagnosis.md`. | High (data) | Trade-only prices for all games; v2 5-minute prices used only as a reference. | −2.219% → −2.208%; Bluesky −0.054% → −0.055%. Negligible. |
| 1.7 | **Statistical power.** | Bootstrap SE of the Bluesky comparison: 0.07–0.14% at 34 games. | High (interpretation) | MDE analysis (`10_power_assessment.md`). | 80% power to detect a Bluesky improvement only if it is ≥ about **0.21%** (1 min, corrected data). "No detectable improvement" is the right wording, not "no effect". |
| 1.8 | **Sample rule.** The original kept only minutes with both 1- and 5-minute targets available. | This drops the last 5 in-game minutes even for the 1-minute target. | Low | Phase 1 uses rows with that horizon's target (the same rows for all models within a horizon). | −2.584% → −2.219% for market + game at 1 minute (4,661 → 4,797 rows). Reported separately so it isn't mixed up with the data corrections. |
| 1.9 | **Dependence.** | Minutes are serially dependent within games; teams repeat across games (up to 8 games per team); there are only 17 dates. | Medium | Whole-game bootstrap plus date-cluster sensitivity, kept. Game-level sign-flip randomisation p-values added. | Date-cluster intervals are similar to game intervals. Shared teams remain a caveat. |
| 1.10 | **Inference in the pilot.** | The pilot's Diebold–Mariano tests pooled minutes without adjusting for game clustering; the "imbalance" p = 0.01 did not survive Holm correction (0.234). | Low (superseded) | Game-level inference only. | Pilot-era p-values should not be cited as evidence. |

## Other checks (no correction needed)
- **Leakage in features.** Every feature at minute t uses data time-stamped inside or before minute t of the same game. Lags are computed within games. Targets use t+1 … t+h and are dropped if they would end after the final play. Scaling is fitted on training games only. The abnormal-attention baseline uses only the 120 pre-tip minutes. No feature uses later games, retrieval-time engagement, or final scores.
- **ESPN timestamps.** In the 66-game event study, the price is already +0.23 points toward the scorer 1 second **before** the ESPN timestamp. That fits ESPN logging plays a few seconds late, not leakage. It would favour the game-state baseline slightly, not Bluesky.
- **Polymarket timestamps.** Trade times are to the second. 99% of in-game minutes contain a trade, and the final price matches the winner in all original games.
- **Model and tuning.** Ridge α = 1 is fixed, not tuned, so no test-set tuning occurred. OLS gives the same conclusions.
- **Conclusions vs evidence.**
  - "Bluesky adds no measurable forecasting value": **supported**, and now robust to corrected queries and timing.
  - "Market + game beats no change": **supported for RMSE only.** It is reversed for MAE and not significant on the probability scale. It should be stated with that qualification.
  - "The market reacts within seconds": supported (66-game event study).
- **Reproducibility.** Results reproduce exactly. One limitation: the original collector can no longer refetch uncached prices (CLOB retired).

## Correction log (chronological)
| Date | Change | Justification | Decided before seeing its effect on the forecasts? |
|---|---|---|---|
| Dec 14 | `observable_at` = max(created, indexed) | A post can't be found before it is indexed | Yes (rule fixed in config before the comparison) |
| Dec 14 | Standardised queries (`std1`) and the uniform relevance rule | Equal treatment of teams | Yes (config frozen and hashed before collection) |
| Dec 14 | Trade-only prices | CLOB retired; one price rule for all games | Yes (forced by data availability) |
| Dec 14 | Rows per horizon, not the joint 1+5-minute rule | Avoid dropping valid 1-minute targets | Yes |
| Dec 14 | MAE and the pre-specified extreme-value sensitivities | Comparability with RMSE plus robustness | Yes |
| Dec 14 | Relevance rule validated after the fact (AI-assisted labels, 120 posts) | Validation only; **the rule was not changed** after seeing the labels | n/a |

The relevance rule's measured trade-off is ~84% precision vs ~67% with no rule, while losing ~1/3 of relevant nickname-only posts. It is reported, not tuned. A refined rule, for example treating `#Nickname` hashtags as context, should be validated on a fresh, **human**-labelled sample before use.
