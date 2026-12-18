# Handoff: continuing the Dec 18 pipeline from another laptop

Use this if Alicia's session stops (usage limit) and Misimi continues in her own Claude Code session.

To give it to a new Claude session, say: *"Read product/docs/HANDOFF_CONTINUE.md and product/docs/PRE_FREEZE_REVIEW.md, then continue from step 1."*

## Rules (unchanged, they apply to whoever continues)

- **Commits and pushes**
  - No AI co-author lines.
  - No history rewrites or force-pushes.
  - Push only with Alicia's OK.
- **Specs and holdout**
  - Don't change the spec (`spec/PREREGISTRATION_DRAFT.md`).
  - Don't freeze, and don't run `--role confirmatory`, until Alicia says so.
  - Never touch the frozen 202-game holdout.
- **Data**
  - No private data, credentials or post text on GitHub. `product/data_private/` is git-ignored; keep it that way.
- **Reporting**
  - Development (2024-25) results are **exploratory**. Report nulls honestly.
  - Call the 351 games "previously evaluated", never "unseen".
- **Gold labels and the report**
  - Gold labels are human-only.
  - The report is written by the students.

## State at 2:50 AM ET, Dec 18 (branch `product/pregame-ledger`, last pushed commit e0be55b)

**Imported:**
- Bluesky: all seasons, relabelled (`player_v2`), split files.
- Bluesky windows.
- Reddit 2024-25, Oct–Mar (posts and windows).
- 49 recovered OKC Polymarket games.

**H3 sample:** 1,125 games in 2024-25 are complete on both Bluesky and Reddit.

**Interim development run:** may be finished or still running on Alicia's laptop. Its numbers are **not final**, because Reddit Apr–Jun is missing.

**Fixed tonight** (see `docs/PRE_FREEZE_REVIEW.md`, items 7–10):
- wrong-game claims;
- the gold-sample scope;
- Polymarket markets mis-tagged as `totals`;
- Reddit month-window coverage.

## Setup on a new laptop

1. Check out the code:
   ```
   git fetch origin
   git checkout product/pregame-ledger
   git pull
   ```
2. Create the Python environment:
   ```
   python3.11 -m venv ~/.venvs/courtside
   ~/.venvs/courtside/bin/pip install pandas numpy requests pdfplumber pytest playwright openpyxl
   ~/.venvs/courtside/bin/playwright install chromium
   ```
3. Put the private data in place:
   - Download `courtside_private_for_misimi.zip` from the private Drive folder.
   - Unzip it into `product/data_private/`.
   - It holds: official events, reference tables, context, Polymarket and Kalshi prices and trades, collection windows, results, `raw/nba_injury_published.csv`, and the injury PDFs from Oct 2024 onward.
4. Import the social data through the importer, not by copying folders by hand. The importer verifies checksums and removes superseded whole-month files:
   ```
   python product/tools/import_shared.py <drive folder with SHA256SUMS.txt> --copy --force
   ```
5. Run the tests:
   ```
   ~/.venvs/courtside/bin/python -m pytest product/tests -q
   ```
   All should pass.

Run every command below from the repo root with `~/.venvs/courtside/bin/python`.

## Remaining steps, in order

1. **Reddit 2024-25 Apr–Jun.** Import it, then re-import Bluesky Oct 2024–Mar 2025 with `--force`, because its repost groups changed with each Reddit month:
   ```
   python product/tools/import_shared.py <folder> --copy --force
   ```
2. **Final development run** (exploratory):
   ```
   python product/stats/run_analysis.py --role development
   python product/stats/spread.py
   ```
3. **H3 power recompute.** Runs once only; the script refuses to run again or with incomplete data:
   ```
   python product/stats/recompute_h3_power.py
   ```
4. **Ablations:**
   ```
   python product/eval/ablations.py
   ```
5. **Gold scoring.** Do this after both labellers finish; neither opens `gold_sample_*.csv` before then.
   - Sheets go in `product/data_private/eval/` as `label_sheet_<name>_<platform>.csv`, in UTF-8. Excel's CSV export may be Windows-1252; convert it.
   - Then run:
     ```
     python product/eval/score_gold.py
     ```
   - The output measures precision among claim posts only, not recall.
6. **User-study kit**, after Reddit 2024-25 is complete:
   ```
   python product/eval/user_study/make_study_kit.py --season 2024-25 --days 4
   python product/eval/user_study/verify_answer_key.py
   ```
   Both people hand-check the T2–T4 sheet it writes.
7. **App:**
   ```
   python product/app/export_v1.py
   python product/app/build_site.py
   python product/tests/browser_check.py
   ```
   All 25 checks must pass.
8. **2025-26 injury PDFs.** Alicia's laptop is downloading them; it's resumable. On a new laptop:
   ```
   python product/collectors/official/injury_download.py --seasons 2025-26 --interval 3 --oldest-first
   python product/ledger/official_events.py
   python product/eval/technical_eval.py
   python product/eval/market_quality.py
   python product/eval/data_report.py
   ```
9. **Report numbers.** Update `product/docs/REPORT_STATUS.md` from `results/development/*.json`, and remove its STALE warning only after step 2.
10. **Stop and ask Alicia** before freezing, running confirmatory, deploying publicly or pushing.
