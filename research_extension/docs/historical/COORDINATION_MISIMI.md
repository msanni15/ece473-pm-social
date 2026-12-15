# Coordination note for Misimi: historical NBA replication branch

**From:** Alicia (Dec 15, 2026).

**Purpose:** to keep our branches easy to integrate. The NBA historical replication doesn't touch your political, cultural or alternative-platform work.

## 1. What's on `historical-nba-replication`

**Base:** branched from `final-research-integration` (`d0a5e7b`).

**New files** (all under `research_extension/`; nothing existing was rewritten):
- **Frozen specification:** `config/historical_replication_spec.json` (SHA-256 `c613dbc4…`), frozen before any historical result.
- **Code:** `code/historical_{collect,build,validate,price_check,evaluate,report}.py`.
- **Aggregate results only:** `results/historical/`.
- **Figures:** `figures/historical/`.
- **Docs:** `docs/historical/`.
- **Decision log:** new rows appended at the end of `logs/experiment_log.md`. No earlier row was edited, apart from one time correction in a row of this branch's own.

**Untouched:** the 202-game holdout, its frozen spec (`032e8d82…`) and evaluation script (`7e1683ff…`), and every earlier result file.

## 2. No overlap with your work
- **This branch:** NBA game moneylines only, 2024-25 and 2025-26 seasons (2024 playoffs collected but none eligible), using Polymarket, ESPN and Bluesky with the frozen std1 queries.
- **Not on this branch:** no political or cultural market and no other social platform was collected or analysed.

## 3. How to integrate (suggested)
1. **Your new work goes on its own branch** from `final-research-integration` (for example `misimi/political-cultural-platforms`). Please don't base it on this branch, so the two stay independent.
2. **When both are reviewed,** merge each into `final-research-integration` with a merge commit (no rebases or force-pushes, so authorship is preserved).
3. **Expected conflict:** only `logs/experiment_log.md` (both append rows). Resolve it as last time: keep every row verbatim, ordered by time, with the `By` column.
4. **Doc numbering:** this branch puts its docs in `docs/historical/` (no numbers). Please number new top-level docs from **20** upward, or use your own subfolder.
5. **Results folders:** this branch writes only to `results/historical/` and `figures/historical/`. Please use your own folders, e.g. `results/misimi_*`.

## 4. Shared conventions
- **Percentages:** change in forecasting error (RMSE) with **negative = improvement**. Your earlier tables were standardized this way; please report new ones the same way, or add a standardized copy.
- **Freeze before evaluating:** specs and hypotheses are frozen and their SHA-256 logged before any result is computed. Thresholds are never chosen from results.
- **Privacy:** no post text, handles, account IDs or bios in git. Raw and post-level data stay in git-ignored `data/` folders and are shared privately. The historical post data (about 1.1 million posts) is on Alicia's machine only.
- **Previously evaluated data:** the 351 games of 2026-27 are never called "unseen". This branch reports them separately as previously evaluated.

## 5. Contact points in the files
- **Results summary:** `docs/historical/HISTORICAL_REPLICATION_RESULTS.md`.
- **Generated tables:** `docs/historical/historical_tables.md`.
- **Data counts and coverage:** `results/historical/eligibility_summary.csv`, `coverage_by_period.csv`, `exclusions.csv`.
