# Research-integrity disclosures (final handover, Dec 15, 2026)

Everything below must be carried into the paper. It is written so it can be quoted.

## 1. All negative and inconclusive results are kept and reported

**Nothing has been dropped.**
- Every comparison that was run is in the result files, including those that made forecasts worse or were inconclusive:
  - `results/final/master_final_results.csv`: all 247 test comparisons;
  - `results/phase2/master_results.csv`: validation;
  - `results/phase1/`: benchmarks.
- The consolidated table (`results/final/consolidated_results.csv`, `docs/final_consolidated_table.md`) lists every primary and reference comparison, whatever the outcome.

**Negative and inconclusive primary results on the 202 test games:**
- No Bluesky feature set improved **price** forecasts at 1, 5 or 15 minutes. That covers the original activity features, content, novelty, credibility, timing and all 45 features together. No improvement appears in any primary or secondary comparison, or in any sensitivity.
- **Significantly worse** (Holm p < 0.05):
  - content at 1 and 15 minutes;
  - timing at 1 minute;
  - all features at 1 and 15 minutes;
  - credibility at 15 minutes;
  - original activity at 15 minutes.
  - Several of these intervals lie entirely within ±0.5%, so the harm is statistically detectable but practically negligible.
- **Negligible** (interval within ±0.5%): novelty at every horizon, and most 5-minute comparisons.
- **Trading:**
  - volume and buying pressure: negligible;
  - trade count: inconclusive;
  - volatility: the only supported primary, and fragile (`docs/final_volatility_finding.md`).
- **Event studies:** no confirmed post-event price move. The credible-source 1-minute replication was **not confirmed** (+0.049 [−0.004, +0.107], placebo p = 0.055).
- **Phase 1 and Phase 2 results** remain in their original files and docs (`docs/09`, `docs/14`). Several Phase 2 validation comparisons were significantly worse; none improved.

**Non-significant does not mean negligible.**
- "Negligible" is claimed only when the whole 95% interval lies within ±0.5% RMSE.
- A non-significant interval that extends beyond ±0.5% is called **inconclusive**, not "no effect".

## 2. Development and validation overlap in time

**The overlap:**
- Development games: 62 eligible, Oct 21 – Nov 10. Validation games: 87 eligible, Oct 20 – Nov 10.
- **12 of the 16 validation dates are also development dates.** 66 of the 87 validation games were played on a date with an eligible development game.
- So development → validation was **not a forward-in-time test**. Games on the same night share news cycles, market conditions and Bluesky traffic.

**Why it matters:**
- Phase 2 validation results may be correlated with development in ways a later period would not be.
- The validation sample was also used twice:
  1. once for the Phase 1 M0–M3 benchmarks;
  2. once for the Phase 2 experiments.

**What mitigates it:**
- The **final test is strictly later**: Nov 11 – Dec 13, with every development and validation game on or before Nov 10.
- It was trained on development + validation and evaluated once.
- Two forward checks inside the earlier data were run:
  - development-internal (Oct → Nov development games, `results/final_devinternal/`);
  - Misimi's 31 October development → 36 November validation check (no corrected effect).

## 3. Automated classifications are unverified

**What is automated:**
- All content, sentiment, prediction, availability, novelty, credibility and author-role features were produced by fixed rules:
  - VADER plus a sports lexicon;
  - regular expressions;
  - handle, name and present-day bio cues.
- These are `social_rules_v1`, frozen before any Phase 2 model was fitted.
- **None has been checked by a person.**
- The 120-post relevance validation has only AI-assisted labels. The only human-verified social labels are the 100 pilot posts from November.

**What this means for the hypotheses:**
- H3 (novelty) and H4 (credibility) test **automated proxies**. A null result does not show that verified new information, or verified credible sources, are uninformative.
- The one supported result (5-minute volatility) relies mainly on the automated CONTENT features.
- The credible-source event studies rest on automated events.
- Author bios are present-day, not as of the games.
- A first look at the candidate files suggests the availability rule has false positives. Some flagged "injury/availability" posts describe scoring runs. The human check will measure how many.

**What happens next:**
- The human validation package is `review/human_validation/`.
- Its results will be reported as an **independent reliability assessment**. They will not be used to change any evaluated model.
- Any re-analysis with corrected labels will be labelled exploratory and would need new, untouched games for confirmation.

## 4. Log-odds scale versus probability scale

- **Primary metric:** RMSE of the next-h-minute change in home-win **log-odds**. Probability-scale RMSE and MAE were pre-specified as secondary metrics and are reported for every price comparison.
- **The social-feature conclusions are the same on both scales.** No improvement appears on either.
- **The baseline differs by scale.** Market + game state beats "no change" on log-odds RMSE at every horizon (−1.34%, −1.62%, −2.51%). On the **probability scale** it does so only at 1 minute (−0.73%). It is **worse** at 5 minutes (+0.86% [+0.25, +1.46]) and 15 minutes (+1.63% [+0.62, +2.62]).
  - The model is fitted to log-odds changes, and its gains come mostly from minutes near 0 or 1, where log-odds moves are large but probability moves are small.
  - Any statement that "the baseline beats no change" must name the log-odds scale.
- **MAE:** the baseline is also worse than no change on MAE at 1 and 5 minutes (+4.6%, +2.0%), because the median next-minute change is exactly 0 (`docs/11`).

## 5. What was added after the final results were seen

The final test was run once, at 00:26 UTC on Dec 15, 2026. Its specification was frozen at 00:18 UTC.

**Two analyses were added after the results were seen.** Neither refits a model or changes any pre-specified test statistic:

| # | Analysis | What it does | Effect on conclusions | Files |
|---|---|---|---|---|
| 1 | **Dependence-adjusted Holm p-values** | Converts the pre-specified date and team SE ratios into Holm-adjusted p-values (normal approximation; ratios below 1 set to 1) | The volatility result's Holm p rises to 0.12 (date or team) and 0.18 (shared team), so it is no longer significant under team dependence. The "worse" price results stay below 0.05, except content at 15 minutes under shared team (0.055). | `results/final/dependence_adjusted_primary.csv` |
| 2 | **Cross-sensitivity robustness summary** | A figure of every primary result under every pre-specified sensitivity, plus robust or fragile labels in the consolidated table. The label definitions were written after the results were seen. | Describes the results; changes none of them | `figures/final/fig_final_robustness_test.png`, `results/final/consolidated_results.csv` (`robustness`, `category_stability`) |

**Other post-test steps** (presentation, reproduction or validation material; no new inference):
- **Figure layout fixes** in `code/phase3_report.py`.
- **Export of the 200 rv5 placebo values** (`code/export_rv5_placebo_draws.py`). It deterministically re-executes the pre-specified placebo: same data, rows, models and seed. It writes nothing unless the logged summary reproduces exactly (to within 10⁻⁹), which it did.
- **The consolidated table** (`code/final_consolidated_table.py`) and the docs `docs/15_final_holdout_results.md`, `docs/final_*.md` and `FINAL_SUMMARY.md`.
- **The test-period credible-source verification file** (`review/human_validation/*/P2b_credible_injury_test.csv`). It is material for human validation, not an analysis.

## 6. A pre-specified sensitivity that was not run

- **What's missing:** the approved spec lists "OLS instead of ridge for primary hypotheses". The final run applied it to the 15 price primaries and to R2, but **not to the four H7 trading targets**. The gap was found while preparing this handover.
- **Why it wasn't run:** running it now would be an extra evaluation on the test games after the results are known. Under the instruction not to rerun the test sample, it was not done.
- **How much it likely matters:** for price, OLS and ridge agreed to two decimals. With about 21,000 training rows, α = 1 barely shrinks the coefficients.
- **Status:** recorded as an open item. If it is ever run, it must be reported as a late-completed sensitivity.

## 7. Other limitations to disclose

**Data and timing**
- **Prices:** last trades only; no order books (the CLOB price history was retired).
- **Resolution:** one minute. Basket-level reactions happen within seconds.
- **Bluesky:** a single, sparse platform. Retrieval is page 1 per search window.
- **Timestamps:** `observable_at` = max(created, indexed).
- **ESPN play-by-play:** wall-clock timing has known errors. The 14 flagged games were handled as a sensitivity.
- **Scope:** one part of one NBA season. Linear models only, with no other model classes, as pre-specified.

**Inference**
- **Multiplicity:**
  - Holm correction is applied within each of the 7 families only, covering 22 Holm-tested comparisons. With that many tests, about one false positive is expected at 5% under the global null.
  - Secondary results are BH-adjusted within each experiment and are exploratory.
- **Dependence:** whole-game resampling covers dependence within a game. Correlation between games that share a date or team is handled only through sensitivities.
- **Claims:** no causal claim. Forecasting gains are not trading profits.

**Data sharing**
- **The repository is public** (github.com/msanni15/ece473-pm-social). The review files contain public Bluesky post text, handles and present-day bios. Misimi's notes recommend sharing only aggregates.
- Whether to keep the review files public is a human decision (see the handover).

## 8. Outstanding cross-platform and cross-market experiments (Misimi)

**Where her work is:** Experiments 2 (cross-platform) and 6 (political markets) are Misimi's. Her exploratory results are on the branch `misimi/experiments-6-2`, in her `docs/14`–`17` there. They are not part of this branch's final evaluation.

**Experiment 6 (three Senate markets):**
- The 1-hour primary got worse with Bluesky.
- The 24-hour gain over the fitted baseline (+3.27%) is still 38% worse than no change.
- The 6-hour gain fails a wrong-race check.
- With one election, there is no significance testing.

**Experiment 2 (platforms):**
- Reddit was not feasible: its research access has a six-month delay.
- The Mastodon substitute was too sparse: only 55 of 12,529 validation minutes had both platforms.
- No platform beat the market + game-state model after Holm correction.
- She also rebuilt the 149 training games independently, and they matched our Phase 1 targets exactly.

**Things to coordinate with Misimi:**
- **Her docs are out of date on the test games.** They say the 202 test games are "reserved" or "sealed", and that they should be used only after both partners freeze specifications. The test evaluation has now been run, with Alicia's approval of the spec, for Experiments 1, 3, 4, 5, H7 and H8. Her platform comparison was not part of it.
- **Any confirmatory test of her platform comparison** should freeze its plan first. Ideally it should use new, untouched games, because the test games have already been used for Bluesky activity features that overlap hers.
- **Her branch conflicts with ours in one file,** `logs/experiment_log.md` (both appended entries).
- **Her doc numbers 14–17 collide with ours** (14, 15).
- **Her sign convention is the opposite of ours:** her "gain" is positive when forecasts are better; our Δ RMSE is negative when they are better. The paper needs one convention.

## 9. AI assistance

- The course permits AI use.
- **What the AI did:** the analysis code, documentation and the 120-post relevance labels were produced with an AI coding assistant.
- **How the relevance labels are marked:** they are labelled as AI-assisted and sealed (`review_sealed/`).
- **For the paper:** its AI-use statement should say this. Commits are authored by the human team members, without AI co-author trailers, at Alicia's request.
