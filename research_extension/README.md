# Research extension: Phase 1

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
