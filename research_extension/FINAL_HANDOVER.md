# Final research handover (Dec 15, 2026)

**Status:**
- Phase 1, Phase 2 and the single final holdout evaluation are complete.
- **The training and test runs:** models were trained once on 149 development and validation games and evaluated once on 202 later, untouched test games.
- **The specification** was frozen before the test: `config/final_holdout_spec_APPROVED.json`, SHA-256 `032e8d82d3d5a731bfc0676d5e4d7bf0298f38a661b9a05ec46f3d87fefd7011`.
- **Nothing was changed after the results were seen:** no model, feature, sample, metric or decision rule.
- The paper has not been started.

## Results in three lines
1. **Prices:** no Bluesky feature set improves forecasts at 1, 5 or 15 minutes. Several make them slightly worse. This conclusion is robust across every sensitivity.
2. **Trading:** 5-minute volatility forecasts improve by 0.43% [0.16, 0.70], Holm p = 0.014. This is **suggestive and fragile**: it was absent in validation, it is below the 0.5% practical threshold, and its Holm p rises to 0.12–0.18 under team dependence.
3. **The credible-source injury signal** was not confirmed on the test games.

## Where everything is
All paths are relative to `research_extension/` on the branch `phase1-research-extension`.

| What | Path |
|---|---|
| **Start here: summary** | `FINAL_SUMMARY.md` |
| Full final results, limitations, reproduction | `docs/15_final_holdout_results.md` |
| **Consolidated evidence table**: every hypothesis, exact models, validation and test, RMSE / MAE / probability scale, intervals, raw and adjusted p, threshold, dependence, placebo, verdict, robustness | `results/final/consolidated_results.csv` (all columns), `docs/final_consolidated_table.md` (readable view) |
| **Volatility finding** (standalone) | `docs/final_volatility_finding.md`, `results/final/rv5_placebo_draws.csv` |
| **Research-integrity disclosures** | `docs/final_research_integrity.md` |
| All 247 test comparisons | `results/final/master_final_results.csv` |
| Validation vs test (with development-internal) | `results/final/validation_vs_test.csv` |
| Sensitivities, placebos, event studies, dependence | `results/final/{sensitivity_results, placebo_tests, event_studies, event_paths, dependence_adjusted_primary}.csv`, `results/final_allposts/` |
| Figures | `figures/final/` (primary CI plot, robustness, trading, ablation, event paths) |
| Frozen configurations | `config/` (phase1, phase2 feature spec, metrics addendum, **final_holdout_spec_APPROVED**) |
| Decision and run log (all hashes) | `logs/experiment_log.md` |
| **Human validation package** | `review/human_validation/README.md` (start here), `ANNOTATION_GUIDE.md`, `alicia/`, `misimi/` |
| Classification status | `review/VALIDATION_STATUS.md` |
| Reproduction commands | `docs/15_final_holdout_results.md`, section 9 |

**Not in git:**
- the dataset (shared as archive A, with SHA256SUMS);
- row-level test predictions (`results/final*/price_predictions_*.parquet`, about 90 MB);
- the sealed automated and AI labels (`review_sealed/`, on Alicia's machine only).

## Outstanding tasks that need people

| # | Task | Who | Notes |
|---|---|---|---|
| 1 | **Human labelling**, in priority order: P1a content (200), P1b relevance (120), P2 credible-injury candidates (76 + 103), P3 novelty (150) and author roles (200) | Alicia and Misimi | About 3–5 hours each; split in `review/human_validation/README.md`. Score with `code/score_human_validation.py` and `code/score_relevance_review.py`. Reliability evidence only; no model changes. |
| 2 | **Share the dataset**: upload `~/Desktop/ece473_share/ece473_expanded_dataset_A_required.tar.gz` and `SHA256SUMS.txt` to Google Drive; share with Misimi as Viewer, Restricted | Alicia | Can't be done from the command line here. |
| 3 | **Revoke the GitHub token** pasted into the chat on Dec 14 | Alicia | GitHub → Settings → Developer settings → Tokens. |
| 4 | **Tell Misimi the test evaluation has been run.** Her docs still call the test games "reserved". Agree whether her platform comparison gets a frozen confirmatory plan, ideally on new games. | Alicia and Misimi | `docs/final_research_integrity.md`, section 8. |
| 5 | **Combine the branches**: her `misimi/experiments-6-2` and this one conflict only in `logs/experiment_log.md`. Doc numbers 14–17 collide. Pick one sign convention for "% change". | Alicia and Misimi | Not merged; she hasn't opened a pull request. |
| 6 | **Decide on public post text.** The repo is public, and the review files contain Bluesky post text, handles and bios. Options: keep them; make the repo private; or move the review files to Drive. | Alicia and Misimi | Misimi's notes recommend sharing aggregates only. |
| 7 | **Decide on the missing OLS trading sensitivity.** The spec listed OLS for all primaries; trading was not run. Options: leave it as a disclosed omission (recommended), or run it as a clearly labelled late sensitivity. | Alicia | `docs/final_research_integrity.md`, section 6. |
| 8 | **Write the AI-use statement for the paper** | Alicia and Misimi | `docs/final_research_integrity.md`, section 9. |
