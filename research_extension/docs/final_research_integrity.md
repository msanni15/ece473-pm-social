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
- **Event studies:** no confirmed post-event price move. The credible-source 1-minute replication was **not confirmed** (+0.049 [−0.004, +0.106], placebo p = 0.055).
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
- **The package:** the streamlined human-validation package is `review/human_validation/`, about 110 minutes per researcher. Its sampling protocol (`config/human_validation_sampling_protocol.json`) was frozen and hashed before any sample was drawn. Both researchers get identical blinded samples, and the automated labels are sealed.
- **How results will be reported:** as an **independent reliability assessment**. They will not be used to change any evaluated model.
- **Re-analysis:** any re-analysis with corrected labels will be labelled exploratory and would need new, untouched games for confirmation.
- **Sample-size limits:** reduced samples (80, 120, 30, 20 and 20 items) can reveal gross unreliability but not small differences between categories. Per-category precision rests on 6–20 items, and T3–T5 proportions carry intervals of about ±0.15–0.22.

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
- **The test-period credible-source verification file** (now inside the streamlined package, task T3). It is material for human validation, not an analysis.

**Added at integration (Dec 15, 2026, branch `final-research-integration`).** Presentation, privacy and validation material only. No model was refitted and no result changed:
- **Misimi's E2 and E6 percentages** were converted to the project convention by sign reversal. Her CSVs are unchanged; standardized copies are in `results/misimi_standardized/`, with an exact-negation check.
- **The master results table and summary** (`code/master_results_table.py`, `MASTER_RESEARCH_SUMMARY.md`) and the E2/E6 figure.
- **The privacy clean-up** (`docs/privacy/`). Removing post text and URIs from nine row-level CSVs changes no aggregate result. The original hashes are recorded.
- **The streamlined human-validation samples**, drawn under a protocol frozen beforehand.
- **A consistency check** (`code/verify_final_consistency.py`). It confirms that frozen files and all original result files are byte-identical to their pre-integration commits.

## 6. A pre-specified sensitivity that was not run

- **What's missing:** the approved spec lists "OLS instead of ridge for primary hypotheses". The final run applied it to the 15 price primaries and to R2, but **not to the four H7 trading targets**. The gap was found while preparing this handover.
- **Why it wasn't run:** running it now would be an extra evaluation on the test games after the results are known. Under the instruction not to rerun the test sample, it was not done.
- **How much it likely matters:** for price, OLS and ridge agreed to two decimals. With about 21,000 training rows, α = 1 barely shrinks the coefficients.
- **Status:** Alicia instructed (Dec 15, 2026) that it is **not to be run at this stage**. It stays a disclosed omission. If it is ever run, it must be reported as a late-completed sensitivity.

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
- **The repository is public** (github.com/msanni15/ece473-pm-social).
- **On the integrated branch:** post text, handles, account IDs and bios have been removed or redacted.
- **Still public:** that material remains in earlier public commits on every branch. See `docs/privacy/PRIVACY_REVIEW.md`. Making the repository private, or rewriting its history, needs explicit approval and has not been done.

## 8. Cross-platform and cross-market experiments (Misimi): status and nature

Both are integrated on `final-research-integration`. Her original commits and authorship are preserved; her docs are now `docs/16`–`19`, converted to the project convention.

**Experiment 6 (political markets) is descriptive:**
- **The setting:** three Senate contracts in one election, with overlapping targets.
- **No inference:** no confidence interval, significance test or market-type comparison is valid.
- **The primary 1-hour model got worse** (+0.44% with the initial search, +0.70% with the broader search).
- **The broader search improved on the fitted baseline at 6 and 24 hours** (−1.13%, −3.27%), but:
  - the 6-hour gain fails a wrong-race check;
  - the 24-hour model is 38.25% worse than no change.
- **The broader search was a post-score sensitivity.** Every finding is exploratory.

**Experiment 2 (cross-platform) is validation-only:**
- **Design:** development (62) → validation (87) games, which overlap in dates, plus a forward October → November check.
- **The test games were not used.**
- **Result:** no planned contrast passed Holm.
- **Coverage:** Reddit was unavailable (six-month delay on research data), and the Mastodon substitute was too sparse (55 of 12,529 rows with both platforms) to rank platforms.
- **Any confirmatory platform comparison** would need a newly frozen plan, ideally on new games, because the test games have now been used for overlapping Bluesky activity features.

**Her independent reproduction:**
- She rebuilt all 149 development and validation games.
- All 36,021 validation targets matched the Phase 1 files exactly, and market forecasts agreed to within 1.11 × 10⁻¹⁶.

**Resolved at integration:**
- **Logs:** combined chronologically.
- **Doc numbers:** 14–17 renumbered to 16–19, with references updated.
- **Sign convention:** standardized.
- **Out-of-date test-game statements:** updated with dated notes.

## 9. AI assistance

- The course permits AI use.
- **What the AI did:** the analysis code, documentation and the 120-post relevance labels were produced with an AI coding assistant.
- **How the relevance labels are marked:** they are labelled as AI-assisted and sealed (`review_sealed/`).
- **For the paper:** its AI-use statement should say this. Commits are authored by the human team members, without AI co-author trailers, at Alicia's request.
