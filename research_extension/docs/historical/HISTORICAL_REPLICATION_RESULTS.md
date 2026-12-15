# Historical NBA replication: results

**Branch:** `historical-nba-replication`. **Date:** Dec 15, 2026.
**Specification:** `config/historical_replication_spec.json` (SHA-256 `c613dbc4…`), frozen before any historical result. Nothing was changed after results were seen.
**Preserved:** the 202-game holdout and the original 351-game results were not rerun or modified. The 351 games from 2026-27 appear below only as **previously evaluated** games, never as unseen ones.

**Units.** Δ = % change in forecast error (RMSE) when the social features are added; **negative = improvement**. Intervals are 95% paired whole-game bootstraps. "Holm p" is the sign-flip p-value, Holm-adjusted within the pre-specified family.

## Summary

1. **The 5-minute volatility (rv5) result does not replicate.** On 1,972 forward-chained historical games, adding Bluesky activity and content changes rv5 forecast error by **+0.03% [−0.02, +0.09]** (Holm p = 0.53). The 202-game holdout found −0.43% [−0.70, −0.16]. The historical study could detect an effect of 0.13%, so it had ample power to find an effect of the original size.
2. **No Bluesky feature improves price forecasts.** Across all directional price hypotheses and horizons, no social feature set improves forecasts. Nine price comparisons are significantly *worse* after Holm correction, each by less than 0.2%, and six of them survive every robustness check. The trade-count target (ntr5) is also significantly worse (+0.41%), but that result fails three robustness checks.
3. **The market baseline replicates strongly.** The market + game-state model beats "no change" by **−5.1%, −2.5% and −1.9%** at 1, 5 and 15 minutes.
4. **High-activity games, credible-source injury posts, and the season and phase splits show no consistent social signal.** The only exploratory pattern is in the playoffs: social features help rv5 and volume forecasts in 163 postseason games but not in the regular season. This is a retrospective subgroup, not a confirmed finding.

## 1. Checks before evaluation

**Bluesky activity.** These counts are relevant in-game posts per game for the 2,071 eligible games.

| Season | Games | 10–24 posts | 25–49 | ≥ 50 | Median |
|---|---|---|---|---|---|
| 2024-25 regular | 739 | 5 | 39 | 695 | 121 |
| 2024-25 postseason | 72 | 0 | 0 | 72 | 280 |
| 2025-26 regular | 1,169 | 22 | 178 | 969 | 86 |
| 2025-26 postseason | 91 | 0 | 0 | 91 | 288 |
| **Total** | **2,071** | 27 | 217 | 1,827 | |

- **Every eligible game has at least 10 relevant in-game posts.** As a result, the pre-specified "zero" and "low (1–9)" attention groups are empty, and the "social-active" sample equals the full sample.
- **Zero activity versus failed collection:**
  - no eligible game has zero observed posts;
  - one game had a failed search window and is excluded under rule E4;
  - 5 of 56,304 search windows (in 3 games) were still full at the finest split, so post counts for those games are lower bounds.
- **The 2023-24 playoffs contribute no games.** Their markets were too thin to pass the frozen trade-coverage rule (E3).

**Prices.** These were checked in `code/historical_price_check.py`.
- **Independent recomputation:** recomputing every minute price from the raw trades with separate code matches all **523,381** trade minutes exactly, across 2,072 games.
- **Gaps above 3 cents against the Hugging Face (HF) snapshot (19% of snapshot points):**
  - The snapshot samples a price a few seconds into each minute. Compared with our last trade at that exact moment, 80% of these gaps fall within 3 cents.
  - The gaps sit in fast-moving minutes: the median price range within the minute is 6 cents for these points, against 1 cent for the others.
  - In a few games, the snapshot series never converges to the winner, while ours does.
  - No game has its two teams' prices swapped.
  - Our final price agrees with ESPN's winner in 100% of eligible games.

**Sample and power.**
- **Design:** each month is forecast with a model trained only on earlier months. 19 months are tested; October–November 2024 (98 games) is used only for training.
- **Historical test pool: 1,972 games.** That is 273,044 one-minute rows (265,156 at 5 minutes, 245,436 at 15 minutes).

  | Season | Test games |
  |---|---|
  | 2024-25 regular | 641 |
  | 2024-25 postseason | 72 |
  | 2025-26 regular | 1,168 |
  | 2025-26 postseason | 91 |

- **Smallest detectable effect** (80% power, α = .05; scaled from the holdout's standard errors before any historical result):

  | Comparison | Smallest detectable effect |
  |---|---|
  | rv5 | 0.13% (0.15% at the strictest Holm level) |
  | Price hypotheses, 1 minute | 0.002–0.022% |
  | Price hypotheses, 15 minutes | 0.04–0.18% |

## 2. Significant findings

These are historical-pool primary and reference comparisons with Holm p < .05, plus the rv5 primary regardless of significance. The robustness checks were defined in the experiment log before any historical result was seen:

- **(a)** the OLS refit agrees in direction;
- **(b)** the date-clustered interval excludes 0 in the same direction;
- **(c)** Holm p < .05 when games sharing a team, or a date or team, are treated as dependent;
- **(d)** the placebo is passed (applies to improvements only);
- **(e)** the sign is the same in every season and phase;
- **(f)** the sign is the same in the previously evaluated 2026-27 games.

| Finding (added features vs baseline) | Games | Δ RMSE % [95% CI] | Holm p | Survives robustness? |
|---|---|---|---|---|
| **rv5, 5 min: activity + content vs trading baseline** (priority replication) | 1,972 | **+0.03 [−0.02, +0.09]** | 0.53 | not significant |
| Market + game state vs no change, price 1 min (reference) | 1,972 | −5.09 [−5.46, −4.73] | <0.001 | not fully assessed (only (b) computed; passes) |
| Market + game state vs no change, price 5 min | 1,972 | −2.55 [−2.82, −2.30] | <0.001 | not fully assessed (only (b) computed; passes) |
| Market + game state vs no change, price 15 min | 1,972 | −1.86 [−2.13, −1.59] | <0.001 | not fully assessed (only (b) computed; passes) |
| Content (M3+CONTENT vs M3), price 1 min | 1,972 | +0.014 [+0.005, +0.023] (worse) | 0.003 | no: fails (e), (f) |
| Content, price 5 min | 1,972 | +0.032 [+0.010, +0.055] (worse) | 0.006 | **yes** |
| Content, price 15 min | 1,972 | +0.120 [+0.052, +0.187] (worse) | 0.002 | **yes** |
| Credibility (CONTENT+CRED vs CONTENT), price 1 min | 1,972 | +0.007 [+0.002, +0.012] (worse) | 0.012 | no: fails (e), (f) |
| Timing (M3+TIMING vs M3), price 1 min | 1,972 | +0.013 [+0.006, +0.021] (worse) | 0.002 | **yes** |
| Timing, price 5 min | 1,972 | +0.018 [+0.005, +0.031] (worse) | 0.011 | **yes** |
| All social features (M2+ALL vs M2), price 1 min | 1,972 | +0.075 [+0.012, +0.137] (worse) | 0.017 | **yes** |
| All social features, price 5 min | 1,972 | +0.114 [+0.059, +0.171] (worse) | <0.001 | no: fails (f) |
| All social features, price 15 min | 1,972 | +0.198 [+0.104, +0.291] (worse) | <0.001 | **yes** |
| Trade count (ntr5), 5 min: activity + content vs trading baseline | 1,972 | +0.41 [+0.27, +0.55] (worse) | <0.001 | no: fails (c), (e), (f) |

**Reading the table:**
- **The robust findings say social features make price forecasts slightly worse.** Six "worse" results pass every check. All are well inside the ±0.5% band the spec treats as practically negligible. This is consistent with the social features adding noise rather than information.
- **No social feature produces a robust improvement.**
- **R1 rows:** R1 was not broken down by season or refit with OLS, so four of its checks were not computed. They are not counted as passes.

Generated version: `docs/historical/historical_tables.md` and `results/historical/significant_findings.csv`.

## 3. Results in the requested order

### 3.1 Five-minute volatility (rv5)

| Sample | Games | Δ RMSE % [95% CI] |
|---|---|---|
| 202-game holdout (2026-27) | 202 | −0.43 [−0.70, −0.16] |
| **Historical pool (2024-26)** | **1,972** | **+0.03 [−0.02, +0.09]**, Holm p 0.53 |
| OLS refit | 1,972 | +0.03 [−0.02, +0.09] |
| Date-clustered interval | 1,972 | [−0.03, +0.10] |
| 2026-27, previously evaluated (forward-chained) | 351 | −0.29 [−0.36, −0.21] |

- **The holdout effect lies well outside the historical interval.** The historical study was powered to detect 0.13%.
- **The effect shows up only in 2026-27 games.** It appears there again under forward chaining, but those games were evaluated before, so this is not independent confirmation.
- **Possible explanations (not tested):**
  - the relationship may be specific to the 2026-27 season;
  - posts collected live in 2026-27 may differ from posts retrieved by search months later, because of deletions or changes to the search index;
  - chance.

### 3.2 High-social-media-activity games

| Comparison | Games with ≥ 50 posts | Δ RMSE % [95% CI] |
|---|---|---|
| rv5 | 1,736 | +0.02 [−0.05, +0.08] |
| Activity (M3 vs M2), price 1 min | 1,736 | +0.04 [−0.02, +0.10] |
| All social features, price 1 min | 1,736 | +0.08 [+0.02, +0.16] (worse) |
| ntr5 | 1,736 | +0.56 [+0.40, +0.72] (worse) |

Restricting to busier games does not reveal a benefit. The medium group (10–49 posts, 236 test games) is the only alternative available, because the zero and low groups are empty. It shows ntr5 −0.72 [−1.00, −0.43] and rv5 +0.18 [+0.02, +0.40]. These are retrospective subgroups and inference uses raw p-values.

### 3.3 Directional price hypotheses (H1, H3, H4, H5, H8; reference R2)

- **No hypothesis is supported at any horizon** (see the table in section 2).
- **Original activity (R2, M3 vs M2):** +0.03 / +0.01 / +0.02% at 1 / 5 / 15 minutes; Holm p 0.82; negligible.
- **Novelty (H3):** +0.002 / +0.010 / +0.017%; Holm p 0.07; negligible.
- **Credibility at 5 and 15 minutes:** not significant.
- **Content, timing and the combined set:** significantly but negligibly worse (section 2).
- **The secondary single-feature additions and drop-one comparisons** (`results/historical/primary_summary.csv` and `master_historical_results.csv`) show the same pattern: none improves after Benjamini–Hochberg (BH) correction.

### 3.4 Credible-source injury announcements (event study)

| Sample | Events | Games | Signed log-odds move after 1 min [95% CI] | Placebo p |
|---|---|---|---|---|
| 202-game holdout | 100 | 64 | +0.049 [−0.004, +0.106] | 0.055 |
| **Historical pool** | **597** | **459** | **+0.009 [−0.010, +0.028]** | **0.235** |

- **Not replicated.** With six times as many events, the price does not move measurably in the direction the post implies within one minute.
- **Fan and "potentially novel" availability posts are also null** (placebo p 0.20 and 0.34 at 5 minutes).

### 3.5 Regular season versus playoffs (exploratory)

| Comparison | Regular season (1,809 games) | Postseason (163 games) |
|---|---|---|
| rv5 | +0.06 [+0.01, +0.12] | −0.34 [−0.57, −0.13] |
| Log volume (vol5) | +0.40 [+0.30, +0.50] | −4.36 [−5.31, −3.49] |
| Trade count (ntr5) | +0.49 [+0.35, +0.63] | −0.72 [−1.67, +0.18] |
| Activity, price 1 min | +0.02 [−0.03, +0.09] | +0.12 [−0.05, +0.30] |

- **Social features help the trading targets in the playoffs and not in the regular season.** The playoff volume effect is large and appears in both seasons (−4.4% in 2024-25 and −4.2% in 2025-26).
- **It is retrospective and not pre-registered as confirmatory.** Postseason games have two to three times the posts of regular-season games and are rare in training. A plausible reading is that game-level attention captures playoff trading levels that the market-only baseline misses, rather than minute-level information. We did not test this, so it should be presented as a hypothesis for future work, not a finding.
- **Price forecasts show no playoff benefit.**

### 3.6 Cross-season generalizability

| Comparison | 2024-25 regular | 2024-25 post | 2025-26 regular | 2025-26 post | 2026-27 (prev. eval.) |
|---|---|---|---|---|---|
| rv5 | −0.04 [−0.14, +0.07] | −0.28 [−0.73, +0.16] | +0.13 [+0.06, +0.21] | −0.39 [−0.60, −0.20] | −0.29 [−0.36, −0.21] |
| Content, price 1 min | +0.029 [+0.008, +0.050] | +0.030 [−0.011, +0.074] | +0.005 [−0.002, +0.011] | −0.015 [−0.057, +0.022] | −0.004 [−0.014, +0.006] |
| All social, price 1 min | +0.10 [−0.04, +0.26] | +0.19 [−0.13, +0.54] | +0.05 [+0.00, +0.09] | +0.13 [−0.03, +0.30] | +0.01 [−0.02, +0.05] |

- **The rv5 effect changes sign across seasons.** It is not a stable property of these markets.
- **Price results are null or slightly worse in every season.**
- See `figures/historical/fig_hist_periods.png`.

### 3.7 Dependence-adjusted inference and placebos

- **Dependence** (`results/historical/dependence_adjusted_primary.csv`; standard errors inflated by sandwich ratios for same-date, shared-team, and date-or-team dependence):
  - All price-hypothesis conclusions are unchanged.
  - ntr5 loses significance under date-or-team dependence (Holm p 0.072).
  - Trading-target standard errors grow the most: for vol5 the date-or-team ratio reaches 3.0.
- **Placebos** (forward-chained, 200 within-game circular shifts of at least 30 minutes): **still running at the time of writing.** Results will be added to `results/historical/placebo_*.csv` and this section. They cannot change the findings table: the placebo check applies only to improvements, and no social-feature comparison improved.

## 4. Comparison across studies

| Comparison | 66-game study (published) | 202-game holdout | 2026-27 re-evaluated | **Historical pool** |
|---|---|---|---|---|
| Market vs no change, 1 min | −2.58 [−4.09, −0.96] | −1.34 [−1.71, −1.00] | — | **−5.09 [−5.46, −4.73]** |
| Activity (R2), 1 min | −0.07 [−0.35, +0.19] | +0.01 [−0.00, +0.02] | +0.01 [−0.02, +0.05] | **+0.03 [−0.03, +0.09]** |
| Activity (R2), 5 min | +0.15 [−0.24, +0.53] | +0.01 [−0.02, +0.03] | −0.00 [−0.05, +0.04] | **+0.01 [−0.03, +0.05]** |
| vol5 | +0.35 [−0.33, +0.98] | +0.20 [−0.07, +0.49] | −0.09 [−0.22, +0.04] | **−0.005 [−0.13, +0.13]** |
| rv5 | — | −0.43 [−0.70, −0.16] | −0.29 [−0.36, −0.21] | **+0.03 [−0.02, +0.09]** |

The full table, including the 351-game validation stage, is in `results/historical/comparison_66_351_historical.csv`.

**Overall conclusion across all three studies:** live NBA prediction markets already contain the information in Bluesky posts. The 66-game, 202-game and 1,972-game studies all find that social activity and content do not improve one- to fifteen-minute price forecasts. The one positive holdout result, rv5, does not carry over to the 2024-26 seasons.

## 5. Limitations

- **The low-attention comparison was not possible.** Every eligible game had at least 10 posts, so the zero and low attention groups are empty.
- **No 2023-24 playoff games were eligible.**
- **Queries were limited to the frozen std1 set:** team names, nicknames and one alias. Player names and hashtags were not added. Posts were retrieved historically, so deleted posts and accounts are missing.
- **Author categories use present-day profiles.** Credibility labels for 2024-26 posts may differ from what the accounts looked like at the time.
- **Prices are trade-based** (no order books). The snapshot's quote series was used only as a reference check, never as a model input.
- **Conditional analyses are retrospective** (attention groups, season/phase, high activity) and use raw p-values.
- **The 2026-27 games were evaluated before,** so agreement or disagreement there is not independent evidence.
- **Placebo results are pending** at the time of writing (section 3.7).

## 6. Files

- **Code:** `code/historical_{collect,build,validate,price_check,evaluate,report}.py`.
- **Aggregate results:** `results/historical/`. This includes `master_historical_results.csv` (592 rows), `significant_findings.csv`, `comparison_66_351_historical.csv`, `event_studies.csv`, `dependence_adjusted_primary.csv`, coverage, eligibility, validation and power files.
- **Figures:** `figures/historical/` (eligibility funnel, primary versus holdout, attention subsets, seasons).
- **Privacy:** raw posts, post-level features, author tables and per-game market data stay in git-ignored `data/historical/` on Alicia's machine.
