# Courtside development log

Each entry records what was done, what was found and what changed as a result, including mistakes.

## 2026-12-17
**Setup**
- Branch `product/pregame-ledger`, created from `historical-nba-replication` at `2370b48`, as a separate worktree. The uncommitted integrity-review edits on the research branch are untouched.
- Data contract v1.0.0 with synthetic sample files and tests. Misimi's handoff for the social layer.
- Contract 1.1.0 adds `official_events.is_initial_listing`.

**Data-source findings (all checked directly against the live APIs today)**
1. **ESPN game summary, `injuries` block:** it holds the *current* injury list, not the list as of the game. A Nov 2025 game listed players who are only injured today. Not used, because it would leak future information.
2. **ESPN core API season rosters** (`seasons/{y}/teams/{id}/athletes`): they return the *current* roster for every year (2025 and 2026 were identical). The first reference build had used them for past seasons, attaching today's players to past rosters. Fixed: they're used only for the season in progress, and the build was rerun.
3. **Polymarket CLOB `/prices-history`:** retired (HTTP 410). The replacement, `data-api /v2/prices-history`, returns only 12-hour points for resolved markets. Minute prices are now built from wallet-level `/v2/trades`: last trade per minute, with away-token trades converted to 1 − p. Live markets can also be snapshotted from the order book from now on.
4. **Polymarket trade records include profile fields** (name, pseudonym, bio, image). The collector drops them before writing anything, even to the private cache.
5. **NBA injury-report PDFs:**
   - In the hourly era, files named `_05PM` are stamped 05:30 PM inside the PDF. The timestamp is taken from the header, not the filename.
   - Since 2023 the PDFs drop spaces and wrap long reasons, so the parser reads words by position. Player names are matched with spaces removed, because restoring them is ambiguous (McDaniels, DeRozan).
   - Continuation pages have no column header.
   - A body word "Reasons" was mistaken for the header row, losing rows. Fixed by anchoring on the exact header word.
6. **2020–21 reports come about 3 times a day** (1, 5 and 8 PM); 2023–25 reports come hourly, and some days from about Dec 2025 every 15 minutes.

**Mistake: rate-limited by the NBA CDN.**
- Probing which report times exist sent several hundred requests in about a minute. The CDN then returned 403 for every file, on both `ak-static.cms.nba.com` and `official.nba.com`.
- We did not try to get around it. Access returned within roughly an hour.
- **Changes:**
  - The downloader is now single-threaded, with one request every 3 s.
  - The server answers 403 for both "missing" and "blocked", so a known-good canary file is re-checked every 25 requests. Results are written only after a passing canary, and a failed canary stops the run.

**Pre-registration:** draft written (`spec/PREREGISTRATION_DRAFT.md`). Not frozen. No confirmatory-season outcomes have been computed.

**Decisions**
- **Data split, approved by Alicia:** 2024-25 is for development; 2025-26 and 2026-27 together form one confirmatory test. Misimi's handoff was updated to match: tune social rules on 2024-25 only.
- **Reference build rerun with the roster fix:** 3,051 games and 1,264 roster spells, 0 failures.
- **Collections started:** injury PDFs for 2024-25 to 2026-27 (hourly cadence, about 5 h at 1 request per 3 s) and Polymarket wallet-level trades, newest season first.

**App and live-update work (evening)**
- Static app in `product/app/site`: Tonight board, ledger, event detail, game, player history, evidence, sources, and a "what we learned" page.
  - Every screen was run in Node against the real export: no errors.
  - `app/export.py` has two locks. The freeze lock: no price moves or price paths for 2025-26 and 2026-27 until `spec/FROZEN.txt` exists. The privacy lock: no wallet addresses, author IDs or full post text.
  - Exported data stays git-ignored until Alicia approves publishing.
- Parser check at scale: 263 reports gave 22,526 rows. Every row mapped to a game and team, and every player row matched after adding a surname-first fallback ("Yang, Hansen" = ESPN "Yang Hansen").
- Live-update bugs fixed before any live run:
  - The PDF downloader would have logged not-yet-published reports as permanently missing. It now only tries past report times, and doesn't record misses from the last 3 h.
  - The Polymarket cache would have frozen trades for games not yet played. It now caches only after tipoff + 2 h.
  - Partial runs overwrote season files. They now merge on the contract key; tested.
  - Rebuilding the current season's schedule dropped older seasons. It now merges.
- `.github/workflows/courtside-daily.yml` is written but inactive: scheduled workflows run only from `main`. Turning it on, and publishing to Pages, need Alicia's approval.

**Analysis runner, base rates, 2020 onwards**
- `stats/run_analysis.py`: H1–H3 with date-cluster bootstrap, n_eff, MDE, ±1-point equivalence and Holm. The confirmatory role refuses unless `spec/FROZEN.txt` exists, the spec hash matches, and it hasn't been run before (checked: it refuses now).
- `stats/base_rates.py`: descriptive official-layer rates by season (Questionable → Out, change and reversal rates, lateness). No prices, so it's independent of the tests. Shown on the Evidence page.
- Reference build extended to 2019-20 through 2023-24, for the 2020-onwards official layer:
  - **Fixed before use:** season date ranges assumed October–June, which would have missed the 2020 bubble (to Oct 11, 2020) and the 2020-21 season (Dec 2020 – Jul 2021).
  - **Fixed before use:** merging the rebuilt older seasons would have dropped newer roster spells.
- Downloader bug: the attempts log was read with `.query`, which is a pandas method; it's now read as `["query"]`. The 2024-25 reports are fetched first, so the development analysis can run sooner.

**Harsh self-review and fixes (`docs/CRITIQUE.md`)**
- **The critique.** I wrote a professor-perspective critique: 30 issues, each with a severity and a status.
- **Fixed in code:**
  - **Report cadence.** Downloads automatically switch from hourly to 15-minute report names around Dec 2025, where the NBA's naming changes.
  - **Upload time.** The NBA server's upload time (Last-Modified) is captured, and a script backfills it after the downloads (`backfill_published.py`). Spot checks: uploads land 3–4 s after the stamped time in both 2021 and 2026. So the stamped time is a good timing anchor; it is checked as a sensitivity.
  - **Pre-report window.** Capped at 2 h, so moves from earlier, unrelated news aren't counted.
  - **H3 test.** Stratified by minutes tier × lateness.
  - **Exclusions.** Assignment / G League statuses are excluded.
  - **Sensitivities:** upload time, VWAP prices, clustering by game, and dropping the previously evaluated holdout games (read-only use of the old split manifest).
- **Course tie-ins added:** LP loss (Ch 5–7 adverse selection) and the Roll implied spread. Both are labelled exploratory.
- **Replay leak fixed.** Price moves are hidden until report time + 30 min, and the chart is clipped at the as-of time.
- **Export consistency.** `export.py` now computes moves with the same `event_moves.moves` code as the analysis.
- **New checks:**
  - **Data manifest:** sha256 per file, with a `--check` mode.
  - **Parser cross-check** against pdfplumber's table extractor: identical on the 2021 sample.
- **Evaluation kit** (`eval/`):
  - stratified gold-label sampler and scorer (kappa);
  - parser spot-check sheet (20 reports, 947 rows);
  - ablations A1–A6;
  - a stand-in-user study protocol (written only; no sessions run).
- **Live order book.** `polymarket_book.py` takes live bid/ask snapshots for upcoming games.
- **Report figures.** `eval/evidence_figures.py` builds figures and tables for the report from the results files only. Missing inputs are reported as missing, never filled in.
- **App smoke test in the repo.** `tests/app_smoke.mjs` renders every view headlessly. It also checks replay leakage: one minute before an event's report time, the event must not show; one minute after, it must.

**Reference data back to 2019-20: checked against official totals, three bugs fixed**
- **Postponed games were counted twice.** ESPN keeps a postponed game on its original date as well as the makeup date, which added 32 games to 2020-21 and the January 2025 wildfire games to 2024-25. Postponed and cancelled games are now skipped.
- **The 2023-24 In-Season Tournament final was counted as a regular-season game.** ESPN's note says "In-Season Tournament", not "Cup". It is now tagged `cup_final`.
- **Final counts match the official ones:** 1,230 regular-season games every full season, 1,080 in 2020-21 (72 per team), and 1,059 in 2019-20 (including the bubble seeding games). Playoff counts are 83, 85, 87, 84, 82, 84 and 85.
- **Scoreboard cache never refreshed.** A day cached before its games finished stayed stale for good, so the daily job would never have fetched box scores for that day. Cached days with unfinished games are now refetched.
- **Partial rebuilds erased player history.** This one mattered most: the daily job rebuilds only the current season, and that deleted every player's earlier spell on their current team. Spells are now always recomputed from every season's stored box-score appearances (`appearances.csv.gz`).
  - **Checked:** a full rebuild and two single-season rebuilds give identical files.
  - **Tests:** `tests/test_reference_merge.py`.
- **Drive:** corrected `games.csv` (9,318 games) and `players.csv` (2,959 spells) uploaded. The old copies were renamed "OLD_superseded", not deleted.
- **Downloads:** injury reports for 2019-20 to 2023-24 are queued after the current downloads, at the same polite rate.
