# Research extension: Phase 1

> **Final status (Dec 15, 2026), branch `final-research-integration`:** all six experiments are integrated. That covers Alicia's Experiments 1, 3, 4 and 5, trading and the final NBA holdout, and Misimi's Experiments 2 and 6.
> - **Start with:**
>   - [`MASTER_RESEARCH_SUMMARY.md`](MASTER_RESEARCH_SUMMARY.md): all six experiments;
>   - [`FINAL_HANDOVER.md`](FINAL_HANDOVER.md): every path and the outstanding human tasks.
> - **Tables:**
>   - [`docs/master_results_table.md`](docs/master_results_table.md): master table;
>   - [`docs/final_consolidated_table.md`](docs/final_consolidated_table.md): NBA detail.
> - **Volatility finding:** [`docs/final_volatility_finding.md`](docs/final_volatility_finding.md).
> - **Integrity and privacy:**
>   - [`docs/final_research_integrity.md`](docs/final_research_integrity.md);
>   - [`docs/privacy/PRIVACY_REVIEW.md`](docs/privacy/PRIVACY_REVIEW.md).
> - **Human validation:** [`review/human_validation/`](review/human_validation/README.md). Its files are shared privately.
> - **Convention:** all percentages are changes in forecasting error; negative = improvement.
> - **Consistency check:** `code/verify_final_consistency.py`.
>
> **Historical replication (branch `historical-nba-replication`, Dec 15, 2026):** the frozen NBA experiments were rerun with forward chaining on 2,071 eligible 2024-25 and 2025-26 games (1,972 test games).
> - **Results:** [`docs/historical/HISTORICAL_REPLICATION_RESULTS.md`](docs/historical/HISTORICAL_REPLICATION_RESULTS.md). The rv5 volatility result does not replicate (+0.03% [−0.02, +0.09]). No social feature improves price forecasts.
> - **Specification:** `config/historical_replication_spec.json`.
> - **Aggregates and figures:** `results/historical/`, `figures/historical/`.
> - **Notes for integrating Misimi's branch:** [`docs/historical/COORDINATION_MISIMI.md`](docs/historical/COORDINATION_MISIMI.md).
>
> The Phase 1 text below is kept as written. Its statement that the test split was not evaluated was true at the time; it no longer is.

**Purpose:** Phase 1 corrects methodological weaknesses in the original 66-game study, expands the dataset to the 2026-27 NBA season to date, and freezes a common experimental framework for the five Phase 2 experiments:
1. content;
2. cross-platform;
3. novelty;
4. source credibility;
5. timing.

**What this folder does not touch:**
- **The original project:** repository files, data and results are left unchanged. Everything new is in this folder.
- **The test split:** no forecasting result on a test game has been computed.

## Start here
- [`PHASE1_VERIFICATION_SUMMARY.md`](PHASE1_VERIFICATION_SUMMARY.md): verification verdict, which experiments are feasible, and the decisions needed.
- [`PHASE1_COMPLETION_REPORT.md`](PHASE1_COMPLETION_REPORT.md): the summary, remaining limitations and blockers.

**Verification and planning documents (added after Phase 1):**
- `docs/11_phase1_verification_report.md`
- `docs/12_search_methodology.md`
- `docs/13_experiment6_feasibility.md`
- `review/` (the human relevance review package)
- `config/phase2_metrics_addendum.json`

## Deliverables
| # | Deliverable | Location |
|---|---|---|
| 1 | Methodological audit and correction log | `docs/01_audit_and_correction_log.md`, `audit/` |
| 2 | Original vs corrected results | `docs/02_original_vs_corrected_results.md`, `results/phase1/corrections/` |
| 3 | Polymarket collection diagnosis and resolution | `docs/03_polymarket_diagnosis.md` |
| 4 | Expanded dataset and coverage summary | `docs/04_dataset_coverage.md`, `data/processed/expanded/games_eligibility.csv` |
| 5 | Alternative platform feasibility | `docs/05_alternative_platform_feasibility.md` |
| 6 | Data dictionary and collection scripts | `docs/06_data_dictionary.md`, `code/collect_expanded.py`, `code/build_dataset.py` |
| 7 | Fixed chronological split manifest | `data/processed/expanded/split_manifest.csv` / `.json` |
| 8 | Common experimental configuration | `config/phase1_config.json`, `docs/08_experimental_framework.md` |
| 9 | Benchmark development and validation results | `docs/09_benchmarks.md`, `results/phase1/benchmarks/` |
| 10 | Statistical power assessment | `docs/10_power_assessment.md`, `results/phase1/power/` |
| 11 | Phase 1 completion report | `PHASE1_COMPLETION_REPORT.md` |

**Other folders:**
- `logs/`: the experiment and decision log (`experiment_log.md`), collection logs and all reproduction logs.
- `figures/phase1/`: all figures.
- `reproduction/original_outputs/`: copies of the original outputs used for the reproduction check.

## Reproduce
Run from `~/Desktop/ece473-extension` (the repository root):
```bash
uv venv research_extension/.venv --python 3.11
uv pip install --python research_extension/.venv/bin/python -r research_extension/requirements.txt
cd research_extension/code
../.venv/bin/python audit_checks.py               # audit metrics
../.venv/bin/python collect_expanded.py --workers 4   # incremental; uses public APIs, cached
../.venv/bin/python build_dataset.py               # eligibility, split manifest, combined tables
../.venv/bin/python phase1_query_validation.py     # query/relevance validation
../.venv/bin/python phase1_corrections.py --std    # original vs corrected (66 games)
../.venv/bin/python phase1_power.py --std          # MDE / power
../.venv/bin/python phase1_benchmarks.py           # M0-M3, development -> validation only
../.venv/bin/python phase1_figures.py
```
- **Random seed:** fixed at 473 throughout.
- **Collection is free:** it uses public endpoints, and nothing paid was used.
- **The original analysis** can be rerun with the repository's own scripts. Note that the original collector can no longer download uncached prices, because the CLOB price history was retired.

## Code map
| File | Role |
|---|---|
| `rx_common.py` | Loads the original cohorts with exact game boundaries and post-level metadata |
| `rx_data.py` | Original and corrected market/social variants; standardised post parsing and coverage |
| `rx_framework.py` | The modular forecasting framework (see `docs/08_experimental_framework.md`) |
| `rx_relevance.py` | The uniform Bluesky relevance rule |
| `collect_fresh_holdout.py` | The first holdout collector. It failed on the retired endpoint and is kept for the record. |
