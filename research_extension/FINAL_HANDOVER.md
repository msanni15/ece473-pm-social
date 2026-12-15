# Final research handover (integrated, Dec 15, 2026)

**Branch:** `final-research-integration`, at <https://github.com/msanni15/ece473-pm-social/tree/final-research-integration>.

**What it contains:**
- Alicia's `phase1-research-extension` (Experiments 1, 3, 4 and 5, trading, and the final NBA holdout).
- Misimi's `misimi/experiments-6-2` (Experiments 2 and 6), merged with her original commits and authorship preserved.

Both source branches are unchanged.

**What did not change:**
- No model was refitted, no experiment was added, and the final holdout was not rerun.
- The frozen specification (`032e8d82…`) and evaluation script (`7e1683ff…`) are unchanged.
- All 86 earlier result files are byte-identical to their source commits.
- These facts are checked by `code/verify_final_consistency.py`: 240 checks pass, 0 fail (`results/final/consistency_check.json`).

**What the check corrected:** six display-rounding errors in prose, listed in the last entry of `logs/experiment_log.md`. The result files themselves were already correct.

The paper has not been started.

## Review these first

| What | Path |
|---|---|
| **Master research summary (all six experiments)** | `MASTER_RESEARCH_SUMMARY.md` |
| **Master results table**: evidence level and status for every hypothesis | `docs/master_results_table.md`; full columns in `results/final/master_research_table.csv` |
| NBA consolidated evidence: validation and test, MAE and probability scale, raw and adjusted p, dependence, placebo, robustness | `docs/final_consolidated_table.md`, `results/final/consolidated_results.csv` |
| Volatility result (suggestive, fragile) | `docs/final_volatility_finding.md`, `results/final/rv5_placebo_draws.csv` |
| **Integrity disclosures** | `docs/final_research_integrity.md` |
| **Privacy review** | `docs/privacy/PRIVACY_REVIEW.md`, plus the manifests in `docs/privacy/` |
| NBA holdout detail and limitations | `docs/15_final_holdout_results.md` |
| Misimi's Experiments 2 and 6, standardized | `docs/16_misimi_methods.md` – `docs/19_misimi_review_checks.md`; `results/misimi_standardized/` |
| Decision log (both researchers, chronological) | `logs/experiment_log.md` |

**Consolidated figures** (`figures/final/`):

| Figure | Shows |
|---|---|
| `fig_final_primary_dev_val_test.png` | Every primary hypothesis: development-internal, validation and test intervals |
| `fig_final_robustness_test.png` | Every primary hypothesis under each sensitivity |
| `fig_final_trading_test.png` | Trading comparisons, with market and game-state references |
| `fig_final_ablation_test.png` | Add-one and drop-one feature groups |
| `fig_final_event_paths.png` | Event-study paths, development + validation vs test |
| `fig_final_exp2_exp6.png` | Experiment 2 (validation only) and Experiment 6 (descriptive), standardized |

## Human validation (streamlined; about 110 minutes each)

**Package:** `review/human_validation/README.md` (start here) and `ANNOTATION_GUIDE.md`.
- The sampling protocol was frozen before any sample was drawn: `config/human_validation_sampling_protocol.json`.
- The scripts are `code/build_validation_samples.py` and `code/score_human_validation.py`, plus `code/score_relevance_review.py` for relevance.

**Core tasks** (identical blinded samples for both researchers):

| Task | Items |
|---|---|
| T1 content and sentiment | 80 |
| T2 relevance | 120 |
| T3 credible-injury posts | 30 |
| T4 novelty | 20 |
| T5 author roles | 20 |

Optional ambiguous or consequential samples are provided separately.

**Annotation files are private,** because they contain post text, handles and bios. They are in `~/Desktop/ece473_share/ece473_human_validation_private.tar.gz` (checksum in `SHA256SUMS_private.txt`). Automated labels are sealed on Alicia's machine.

## Outstanding tasks that need people

| # | Task | Who |
|---|---|---|
| 1 | **Label the validation samples:** T1 and T2 first, then T3 to T5. Return files privately. Alicia then runs the scorers. | Alicia and Misimi |
| 2 | **Share private files on restricted Drive links:** `ece473_expanded_dataset_A_required.tar.gz`, `ece473_human_validation_private.tar.gz`, `ece473_private_identifiable_originals.tar.gz`, `SHA256SUMS.txt` and `SHA256SUMS_private.txt`. This can't be done from here. | Alicia |
| 3 | **Decide on public history.** Post-level data stays in earlier public commits on every branch. The recommendation is to **make the repository private**; only Misimi, as owner, can. A history rewrite and force-push would need explicit approval from both of you. | Alicia and Misimi |
| 4 | **Review and merge.** Review this branch; then decide whether to merge it into `main` (a pull request is not opened yet). | Alicia and Misimi |
| 5 | **The missing OLS trading sensitivity:** leave it as a disclosed omission. Not to be run at this stage. | — |
| 6 | **Revoke the GitHub token** pasted into the chat on Dec 14, if not done already. | Alicia |
| 7 | **Write the paper's AI-use statement** (`docs/final_research_integrity.md`, section 9). | Alicia and Misimi |
