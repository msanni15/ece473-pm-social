# Handover for Misimi: Phase 1 research extension → Experiments 2 and 6

> **Status update (Dec 15, 2026):**
> - The 202 NBA test games have since been evaluated **once**, for the pre-specified hypotheses, under `config/final_holdout_spec_APPROVED.json` (`docs/15_final_holdout_results.md`).
> - Statements below about the test games, and paths to review files, describe the state when this document was written. The current human-validation package is `review/human_validation/`.
> - The master summary is `MASTER_RESEARCH_SUMMARY.md`.

Hi Misimi. This branch has everything from Phase 1:
- the audit;
- the corrections;
- the expanded 351-game NBA dataset definition;
- the frozen split;
- the verification;
- the Experiment 6 feasibility study.

Alicia's session is running Experiments 1, 3, 4 and 5 and the trading-behaviour extension. You own **Experiment 2 (cross-platform)** and **Experiment 6 (cross-market, political markets)**.

## 1. Get the code
- **Repository:** https://github.com/msanni15/ece473-pm-social
- **Branch:** `phase1-research-extension` (https://github.com/msanni15/ece473-pm-social/tree/phase1-research-extension)

**Where the branch starts:** it is built on top of your `analysis/scoring-reaction-66` branch (PR #10), because the extension uses its 66-game scoring and joint-review files. `main` is not modified.

```bash
cd <your clone of ece473-pm-social>
git fetch origin
git switch -c phase1-research-extension origin/phase1-research-extension
# or, in a fresh clone:
# git clone --branch phase1-research-extension https://github.com/msanni15/ece473-pm-social.git
```

## 2. Get the expanded dataset (no re-collection needed)
**Not in GitHub:** the dataset (about 1.3 GB uncompressed) is deliberately kept out of the repo.
- The repo is public.
- The data contains about 163,000 Bluesky posts with author identifiers.

**How you get it:** Alicia shares the archives with you **privately**, through a Princeton Google Drive, OneDrive or Box link. Please don't re-host them publicly.

| File | Size | Needed? | Contents |
|---|---:|---|---|
| `ece473_expanded_dataset_A_required.tar.gz` | about 136 MB | **Yes** | All combined 351-game tables, the eligibility table, split manifest, core-110 list and Experiment 6 discovery data |
| `ece473_expanded_dataset_B_optional_raw.tar.gz` | several hundred MB | No | Raw API payloads (Bluesky, Polymarket, ESPN) and per-game files, only to re-derive tables or resume collection |
| `SHA256SUMS.txt` | — | Yes | Checksums |

Unpack **inside `research_extension/`**. The archives contain paths starting with `data/` and `results/`.

```bash
cd research_extension
shasum -a 256 -c /path/to/SHA256SUMS.txt          # run from the folder holding the archives, or compare by eye
tar -xzf /path/to/ece473_expanded_dataset_A_required.tar.gz
# optional: tar -xzf /path/to/ece473_expanded_dataset_B_optional_raw.tar.gz
shasum -a 256 data/processed/expanded/split_manifest.csv
# must print d7bb41991c8a2b4ea112931792b500a7d37ee7b74ee4d2d2001aebfe96972fe1 (the frozen split)
```

Column definitions are in `docs/06_data_dictionary.md`.

## 3. Set up the environment (Python 3.11, pinned versions)
```bash
# from the repository root
uv venv research_extension/.venv --python 3.11          # or: python3.11 -m venv research_extension/.venv
uv pip install --python research_extension/.venv/bin/python -r research_extension/requirements.txt
#   (pip alternative: research_extension/.venv/bin/pip install -r research_extension/requirements.txt)
cd research_extension/code
../.venv/bin/python -m pytest -q test_rx_framework.py    # 8 tests, no data needed
../.venv/bin/python verify_splits.py                     # needs archive A; prints split counts (62 / 87 / 202)
```

## 4. The frozen rules (please keep them)
- **Split:** `data/processed/expanded/split_manifest.csv` (from archive A). Its hash and rule are in `split_manifest.json`.
  - **62 development** games (the original 66 minus 4 thinly traded);
  - **87 validation** games;
  - **202 test** games (Nov 11 – Dec 13; includes the pre-registered core 110).
- **Don't fit or score any model on the 202 test games** until Alicia and you approve the final frozen specifications. *(Update, Dec 15, 2026: the test games were evaluated once for the Bluesky hypotheses under the specification approved by Alicia; Experiments 2 and 6 were not evaluated on them.)*
- **Configuration:**
  - `config/phase1_config.json` (frozen);
  - `config/phase2_metrics_addendum.json`: RMSE primary; MAE and probability-scale RMSE/MAE always reported; game bootstrap plus date/team sensitivity; Holm for primary families.
- **Feature definitions** for Phase 2 social features: `config/phase2_feature_spec.json`. This was frozen before any Phase 2 model, and its SHA-256 is in `logs/experiment_log.md`. Please use the same group definitions, windows and timing rule for Reddit (Experiment 2), so platforms are comparable. Alicia's classifier code (`build_social_posts.py`) will be pushed when her experiments finish.
- **Reusable framework:** `code/rx_framework.py` provides:
  - `build_panel` / `model_rows` (features and targets on identical rows);
  - `predict_models` (ridge α = 1, scaling fitted on training data only);
  - `compare` (paired RMSE/MAE % change, game and date bootstrap, sign-flip p-values);
  - `holm`, `benjamini_hochberg`, `mde`, `placebo_test`, `matched_controls`, `ablation`.
  - `verify_inference.robust_se` gives the date/team dependence check.
- **Logging:** append your decisions to `logs/experiment_log.md`, including failures.

## 5. Human relevance review (both of us, independently)
- **Your file:** `review/labels_misimi.csv` (Alicia has `review/labels_alicia.csv`; the two are identical).
- **Guide:** `review/ANNOTATION_GUIDE.md`. Labels are `relevant`, `irrelevant` or `ambiguous`.
- **What's not included:** the AI labels and sample design are not in the repo, so your labels stay blind.
- **When you're done:** send the file to Alicia. She runs `code/score_relevance_review.py` (agreement, kappa, rule precision and recall).

## 6. Experiment 2: cross-platform comparison (yours)
**Feasibility:** `docs/05_alternative_platform_feasibility.md`.
- Reddit is the only free option. Unauthenticated JSON returns HTTP 403, so you need a free Reddit "script" app.
- X historical search is paid; don't use it without approval.

**Suggested plan:**
1. **Credentials:** register a Reddit app and keep `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` in environment variables or a local `.env`, which is git-ignored. **Never commit credentials.**
2. **Pre-register before collecting:**
   - which games (start with development and validation; test only after approval);
   - which threads (r/nba "GAME THREAD" plus team-subreddit game threads);
   - which fields: comment id, parent id, author id, `created_utc`, text, edited flag (not scores, which are retrospective);
   - the team-attribution rule.
3. **Align with the NBA grid:**
   - put comments on the same game-minute grid (`market_minute.parquet` in archive A);
   - availability time = `created_utc` (to the second); edited comments need a sensitivity check;
   - only comments observable by the end of minute t count for minute t.
4. **Build features:** the same groups as `phase2_feature_spec.json` (ACT-style activity, SENT, PRED, AVAIL, …), computed per platform.
5. **Compare:**
   - M2 + Reddit vs M2;
   - M2 + Bluesky vs M2;
   - M2 + both vs M2 + Bluesky;
   - all on **identical rows** (games and minutes with both platforms covered), development → validation first.
6. **Report** everything with `compare()`, including MAE and probability-scale metrics.

## 7. Experiment 6: cross-market (political markets; yours)
**Read first:**
- `docs/13_experiment6_feasibility.md`;
- the frozen candidate criteria, `register/exp6_candidate_criteria.json` (SHA-256 `0dad85ed…`);
- the probes in `results/exp6_feasibility/` (`eligible_political_markets.csv`, `probe_top5_per_category.csv`, `category_summary.csv`);
- the full 39k-market candidate list: `results/exp6_feasibility/candidate_markets_all.csv`, in archive A.

**Recommended scope:**
- 2026 US midterm state races: 14 eligible Senate races (Texas, Michigan, Alaska, Maine, Ohio, Iowa, …) and about 11 governor races;
- one market per race, hourly bars over 14 days before Nov 3, plus 5-minute bins on election night.
- **Cultural markets are not feasible:** only 4 are liquid, they trade less than 8 times per hour, and there are almost no Bluesky posts about them.

**Data notes:**
- **Polymarket trades:** data-api `/v2/trades?condition_id=…` with cursor paging works.
- **Polymarket prices:** `/v2/prices-history` accepts `token_id`, `start`, `end` and `bucket_seconds` (60–86400), but **each request can span at most 15 days**. 300-second buckets are the finest available for closed markets. Use trades for exact prices.
- **Bluesky:** same collector, with pre-registered candidate-name and race queries plus a race-specific relevance rule. Political volume is high, so expect window splitting.
- **News control:** GDELT raw 15-minute GKG files download fine (`src/pmsocial/gdelt.py`). The GDELT search API was rate-limited (HTTP 429) when tested.
- **Token mapping:** `collect_expanded.market_minutes_trades_only` works once tokens are mapped as Yes/No → candidate instead of team names.

**Statistics:**
- About 25 correlated races resolve on one night, so Experiment 6 is a **descriptive** comparison of incremental value by market type, not a powered test.
- Cluster by race, and report the election-night dependence.
- Freeze the race list, queries and features before looking at any forecasting result.

## 8. Where to find the rest
| What | Where |
|---|---|
| Overview and reproduction commands | `README.md` |
| Phase 1 verdict and decisions | `PHASE1_VERIFICATION_SUMMARY.md`, `PHASE1_COMPLETION_REPORT.md` |
| Audit and corrections | `docs/01_…`, `docs/02_…` |
| Polymarket API change (CLOB price history retired) | `docs/03_polymarket_diagnosis.md` |
| Dataset coverage, ESPN data-quality flags | `docs/04_dataset_coverage.md`, `results/phase1/dataset/` |
| Benchmarks (development → validation) | `docs/09_benchmarks.md` |
| Power | `docs/10_power_assessment.md`, `docs/11_phase1_verification_report.md` |
| Search method and coverage | `docs/12_search_methodology.md` |
| Figures | `figures/phase1/` |
