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

**Dec 17–18: 2023-24 markets, other information types, frontend spec, and more data-integrity fixes**

*2023-24 Polymarket (free public API)*
- **What exists.** Per-game market pages (slugs) begin in October 2024. Before that, game markets sit inside one "nba-dailies-<date>" event per day.
  - The collector now falls back to those daily bundles for dates before Oct 2024, matching tokens by team name, never by position (`tests/test_polymarket_dailies.py`).
  - 308 of 1,319 games (73 dates) have a market.
- **Quality, checked without looking at price moves** (`eval/market_quality.py`):

| | 2023-24 | 2024-25 |
|---|---|---|
| Market games with any trade in the 48 h before tip | 77 | 1,265 of 1,271 |
| Median trades per game | 14 | 684 |
| Median trades in the last 2 h | 3 | 81 |
| Median USD volume | $2.6k | $48k |
| Fresh price at tip | 15% of games | 99% |

- **Conclusion:** 2023-24 cannot support event-level price analysis. Using it would change the approved split, so that is Alicia's decision; the data alone argues against it.

*Bugs, their consequences, and their regression tests*
1. **Postponed and cancelled games were in the schedule twice** (original and make-up date). Tests: `test_reference_regressions.py`.
   - *Consequence:* game counts and the Tonight board would be wrong. Events weren't affected: no report rows map to a game that wasn't played.
2. **The 2023-24 In-Season Tournament final was counted as regular season.** Test added.
   - *Consequence:* counts only.
3. **A day's schedule cached before its games finished was never refreshed.** Test added.
   - *Consequence:* the daily job would never have fetched box scores for that day, so rotation-player minutes would have gone stale.
4. **Partial rebuilds erased player history.** Spells are now recomputed from stored appearances. Tests: `test_reference_merge.py`.
   - *Consequence:* the first daily run would have shortened every current player's spell, causing name-matching failures and wrong team histories.
5. **The schedule stopped at today.** It now looks 2 days ahead. Test added.
   - *Consequence:* tomorrow's games (12 on Dec 18) were missing from the Tonight board and from the market collector's 36 h look-ahead. Their next-day report rows were dropped as "not in schedule" (2,600+ rows) until the games appeared.
6. **The game → market map was overwritten by each run.** It now merges. Test added.
   - *Consequence:* a run over some seasons erased the others' market IDs. It's only used for reporting, so no analysis was affected.
7. **Player matching missed name variants**, e.g. "Jimmy Butler" vs ESPN "Jimmy Butler III", "Carlton" vs "Bub Carrington", "Alexandre" vs "Alex Sarr", and "Udeh, Jr., Ernest". Fixed with suffix-insensitive and unique-surname-on-team fallbacks. Test: `test_official_events.py`.
   - *Consequence:* unmatched report rows fell from 1,733 to 387. Those players' events had no `player_id`, so the eligibility filter dropped them from the tests (Jimmy Butler: 466 report rows in 2024-25). The remaining 387 are two-way players with no NBA box-score appearance.
8. **Parser: reasons that wrap across a page break** were attached to the next page's first player. Parser v2; test: `test_injury_pdf_regressions.py`.
   - *Consequence:* wrong reason text. Worse, a G League "Two-Way" overflow could make the next player's injury look like an assignment, and the analysis excludes assignments.
9. **Parser v2 regression, fixed in v3.** In the 2024-25 layout, a multi-line cell is centred on its row. So the first row on a continuation page has a reason line above it, and v2 wrongly treated that line as overflow (e.g. Mark Williams, Nov 30, 2024). v3 counts only lines above in excess of those below as overflow. Tests cover both layouts.
   - *Lesson:* the v2 fix was checked on the 2026 layout only. Every parser change must now be spot-checked on both layouts.
   - The parse cache is per parser version, so stale parses can't be reused.
- **Integrity checks now in place:** `official_events.py` prints its row counts (not in schedule, unmatched). `eval/data_report.py` counts reasons with no category; most are "-", the NBA's blank for available players.

*Other pre-game information (`collectors/context/espn_context.py`, from cached ESPN summaries, no new requests)*
- **Sportsbook lines:** consensus closing lines 2019-20 to 2022-23; none for 2023-24 and 2024-25; DraftKings open and close from 2025-26.
- **Referee crews:** about 99% of games.
- **Starters:** 100%, but only as a post-game label.
- **Schedule:** rest days and back-to-backs, known in advance.
- **Excluded:** ESPN's news block, which holds current news only (0 of 6 items within 3 days of any past game), like its injury block.
- **Information categories:** report reasons are mapped to categories (`ledger/categories.py`; test added).

*Documents*
- `docs/FRONTEND_INTEGRATION.md`: static JSON API v1 for the independently designed frontend (no server or database; built from the existing export and locks).
- `eval/data_report.py`: an outcome-blind data quality and sufficiency report.
- **Draft spec arithmetic error (flagged, not edited):** §6 says n_eff ≈ 620 for σ = 2.5 and δ = 0.5. The formula gives ≈ 155; 620 is the answer for δ = 0.25. To be fixed only with Alicia's approval.
- **Effect of fixes 7–9 on the 2024-25 and 2026-27 events** (same PDFs, before vs after):
  - fragment reasons: 309 → 6;
  - events with no player ID: 187 → 37;
  - 619 reason texts restored; 300 events changed category; 0 events changed assignment status.
  - The v2 parser was only ever used for these rebuilds. No analysis or export used its output.
10. **Polymarket collector crashed on one malformed market** (the postponed `nba-mia-chi-2026-01-08` has no `gameStartTime`). This stopped the 2025-26 run at game 750. The game is now recorded as excluded and the run continues. Test added. The repo's frozen `src/pmsocial` code was not changed.

**Frontend API v1 and shared-data import**
- **`app/export_v1.py`** writes the static API in `docs/FRONTEND_INTEGRATION.md`: about 18,000 files, 59 MB, about 7 min.
  - It reuses `export.py`'s freeze lock (now `export.locked_season` / `export.compute_moves`), so the lock lives in one place.
  - **Checked:**
    - all 4,077 confirmatory-season events show `locked_until_freeze`;
    - no confirmatory price paths;
    - no wallet or author fields.
  - Tests: `tests/test_export_v1.py`.
- **Units fix (found while checking the output):** moves are in probability units. The spec examples and the code had labelled them "pts".
- **Wilson intervals** are computed in-house, with no `statsmodels` dependency; checked against scipy.
- **`stats/event_moves.moves`** also returns the window start, report time and the three prices, for display only. Definitions unchanged; tests pass.
- **`tools/import_shared.py`** imports a teammate's downloaded Drive folder:
  - SHA-256 check against SHA256SUMS.txt (it reports listed-but-missing and unlisted files);
  - contract validation;
  - integrity checks: unknown or postponed game_ids, unknown players, excerpts over 280 characters, observable time before created time, failed windows with counts, prices outside [0, 1];
  - copies only files that pass. Tests: `tests/test_import_shared.py`.
- **Daily workflow** (still inactive): installs `product/requirements.txt`, runs the context extractor and the v1 export, and lets the downloader choose the report cadence itself.

**Development analysis, 2024-25 (EXPLORATORY; `results/development/summary.json`)**
- **Eligibility funnel:**
  - 4,706 status changes → 4,702 with a matched player → 4,033 not G League assignments → 1,878 rotation players (≥ 20 min) → 1,871 with a clear direction → 1,868 at least 30 min before tip → **1,821 with Polymarket**.
- **H1, post-report move** (30 min): +0.42 pts [0.30, 0.55]; n = 1,791 on 172 dates; ICC 0.03; n_eff ≈ 1,383; Holm p = 0.0002; SD 2.05 pts.
- **H2, pre-report move:** +0.62 pts [0.48, 0.80]; n = 1,780; n_eff ≈ 1,123; Holm p = 0.0002; SD 2.60 pts.
- **Reading:** prices move the way the news implies, more before the report than after.
  - Statistically clear; economically small. Both averages lie inside ±1 pt, below the median Roll implied spread (1.7 pts).
- **Sensitivities:**
  - VWAP: +0.43 / +0.56. Game clustering: same.
  - Upload time: identical *because the upload-time backfill has not run yet* (not evidence).
  - Without the earlier holdout games: identical *because none fall in 2024-25* (not evidence).
- **Exploratory:** LP loss, 1,797 events: mean $80, median −$7.60, 36% positive.
- **H3** not computable: no 2024-25 social data yet.
- **Power, using the real σ** (σ_post = 2.05 pts, about 1,800 events, design effect 1.30, Holm-strictest α = .05/3, 80% power).
  - H3 minimum detectable difference by social-first share: **0.75 pts at 5%, 0.55 at 10%, 0.41 at 20%, 0.36 at 30%**.
  - But the whole average post-report move is 0.42 pts, so a realistic H3 effect is likely ≤ 0.4–0.5 pts. **H3 is adequately powered only if social sources come first in roughly ≥ 20% of events.** The 2024-25 social-first share decides this.
  - Draft spec §6: the planning σ (2.5) is close to the real one (2.05–2.60), and the 620 figure was computed with σ = 5 (confirmed independently by Misimi). Not edited: needs Alicia's approval.

**Dec 18, 2026: spec corrections, Misimi's social layer merged, Reddit decision**
- **Spec corrections** (power, 2023-24 exclusion, labels, social-first definition, Kalshi) approved by Alicia; later the same day folded into the draft (see the consolidation entry below).
  - **Corrects the §6 power figure.** §6's 620 was what σ = 5 gives; the stated inputs give 155.
  - **States every input to the revised calculation:**
    - test: one-sided, α = 0.05 and Holm-strictest α/3, 80% power;
    - effect size: δ = 0.5 pts;
    - variance: σ_post = 2.05 and σ_pre = 2.60 pts from development;
    - dependence: date design effects 1.30 and 1.58.
  - **Fixes the rules for recomputing H3 power once:** use the 2024-25 social-first share; no confirmatory outcomes; H3 itself does not change.
  - **Documents the 2023-24 exclusion** with outcome-blind coverage criteria (disclosed as written after the coverage table) and the Reddit decision.
  - **Reproducible with code:** `stats/power.py`; tested by `tests/test_spec_lock_power.py`.
- **Freeze lock.**
  - **Bug:** `run_analysis.check_lock` hashed only the draft, so a separate spec file could have been edited after freezing without tripping the lock.
  - **Fix:** `spec_hash()` now covers the draft plus any dated addendum file. Regression test added.
  - **Consequence:** none yet, because nothing is frozen. FROZEN.txt must be written with `spec_hash()`.
- **Labels.** The development figure and `evidence.json` now carry "Exploratory (development, 2024-25)". The confirmatory label is "Confirmatory (independent evaluation)".
- **Merged `product/social-misimi`** (Bluesky, Mastodon, Kalshi collectors; claims, matching, duplicate rules). The trial merge had no conflicts and all tests passed (140 now).
  - The branch contains `reddit_archive.py` and a commit titled "...(approved by Alicia)". **That approval was not given.** At that point Alicia had decided not to use Arctic Shift; the code was not run and no archive data were used. Later on Dec 18 Alicia and Misimi agreed to use the Arctic Shift search API (spec §4a, consolidation entry below).

**Dec 18, 2026: integration of Misimi's code, Reddit removal, app v1, technical evaluation**
- **Misimi's code merged and reused, not rebuilt:**
  - collectors: Bluesky, Mastodon, Kalshi (`collectors/market/kalshi.py`);
  - post processing: matching (`social/match.py`), claims (`social/claims.py`), TF-IDF repeat and cluster rules (`social/dedup.py`);
  - shard and window machinery (`run_shards.py`, `common.py`).
- **My `ledger/social_join.py` consumes her outputs:**
  - computes T_soc with the analysis's own `first_social`;
  - counts distinct posts (her table is keyed by post × query);
  - derives coverage from her `collection_windows`;
  - ties her clusters to official events: confirmed later, repeats official news, contradicted or unconfirmed.
- **Integration bugs found and fixed (each with a test):**
  - **Duplicate counting:** the app counted the same post once per search query. Now counts distinct `post_id`.
  - **Social-first rule mismatch:** the v1 export ignored claim direction; the analysis did not. Both now use `first_social`.
  - **Missing months read as zero:** collection windows imported without their month's post shard would have read as "searched, nothing found". Coverage now requires the shard.
  - **Confirmatory lock:** `run_analysis.py --role confirmatory` refuses to run while any confirmatory month lacks imported social posts.
  - **Importer false alarms:** it flagged sub-second client clock skew (Bluesky `createdAt` is client-set). It now flags only skew over 60 s. Timing uses `observable_utc` (indexedAt) throughout.
- **Reddit archive:** `reddit_archive.py` and its test removed in a new commit (superseded later that day; see below). `tests/test_no_unauthorised_sources.py` fails if any archive host returns to code or workflows, or if a runner can select Reddit.
- **Data imported from Drive** (SHA256SUMS verified, contract checks passed, 37 files):
  - Bluesky 2025-26: 4 of 9 post months (Oct, Apr, May, Jun) plus all 9 window months. Nov–Mar exceed the Drive connector's 10 MB limit and need a manual download.
  - Kalshi 2025-26 and 2026-27.
  - Bluesky 2025-26 as imported: 83,601 distinct posts, 50,603 relevant, 1,805 with a status claim, 857 clusters, 0 failed or truncated windows.
- **Technical evaluation** (`eval/technical_eval.py`, independent references):
  - **Wrong first check.** I first used `appearances` as "played". ESPN box scores list DNPs too, so 11.6% of "out" players appeared to play. Fixed to minutes > 0: 2 of 1,330 (0.15%).
  - `appearances` is still correct for its real job, team affiliation.
  - **Upload lag first compared against file names,** which are :30 early before Dec 2025, giving a false 30-min lag. Against the stamp printed in the PDF: median 4 s, max 1 min.
- **App v1** (`app/web/`):
  - Game Center, Game Intelligence, Information Feed, Research Lab, player pages, and replay on every page;
  - design tokens in one file, ready to map onto Figma;
  - `build_site.py` privacy gate (tests included).
- **User study:** `eval/user_study/` kit (seeded days, objective answer keys from the ledger, counterbalancing, scorer). No sessions run.
- **Parallel 2025-26 report download** (`--oldest-first`) started next to the running newest-first job. Each skips files already on disk.

**Dec 18, 2026: Reddit back in scope (Alicia's decision)**
- **What changed:** Misimi has a new Reddit collector. Reddit added as a monitored platform (now spec §4a).
- **Conditions:**
  - the method and access basis are logged in COLLECTION_LOG (a test enforces this once a Reddit collector exists);
  - no bypassing access controls;
  - archive dumps stay banned (test kept);
  - author names and IDs are never exported.
- **H3 unchanged.** No H3 statistic has been computed in any season.
- **Code updated for Reddit:** `social_join.MONITORED` and `BASIS`, and the app text and feed source filter.
- **Removed:** the test that stopped a runner from selecting Reddit.

**Dec 18, 2026: spec consolidated (agreed by Alicia and Misimi; the draft is not frozen)**
- **Folded into `spec/PREREGISTRATION_DRAFT.md`:** the corrected power calculation (§6, one-sided, Holm α/3 rows, development σ and design effects, two-sided for reference); the H3 power-recompute rule; the 2023-24 exclusion with its coverage table and the disclosure that thresholds came after the table (§2); the exploratory/confirmatory labels (§7); "social-first = first on monitored platforms" (§4); Kalshi as market data (§4a).
- **Reddit (§4a):** a monitored platform. History for 2024-25 to 2026-27 comes from the Arctic Shift search API, not bulk dumps. Same rules as Bluesky; the method is disclosed in the write-up.
- **Separate spec files deleted** in a new commit (no history rewrite); they are no longer binding. Their text remains in git history.
- **Tests:** `reddit_archive.py` and the Arctic Shift API host are allowed; Pushshift and Academic Torrents stay blocked.
- **Importer:** copies now go to a `.part` file, are verified and then renamed. An interrupted import had left a 0-byte Kalshi shard (2026-01), which was removed and must be re-imported.

**Dec 18, 2026: pre-freeze review (Misimi's external review; changes approved by Alicia)**
- **Replay leak fixed:** social clusters carry `resolved_utc`; replay shows "Not yet official" until the deciding report was public. The browser check fails on a status leak.
- **Claim rule (spec §4):** a post counts only if its claim goes beyond the status before the change (`event_moves.claim_beyond`). Used by T_soc, the event panel and the cluster labels. A "questionable" post no longer counts as breaking questionable → out.
- **H3 sample:** only games with complete coverage on every monitored platform; the excluded count is reported. The confirmatory gate checks every monitored platform.
- **H3 strata** add the size of the status jump. **H3b** (secondary): difference in pre-report share.
- **Economic significance:** H1/H2 next to half the trade-side effective spread. Development: spread 1 pt; post move 0.42 pt; a taker acting on the report keeps −0.11 pt (exploratory). Bid-ask bounce is not the driver (0.420 vs 0.425 pt).
- **Placebos (§8):** report shifted 3 h earlier; same team on a no-change day.
- **User study:** `verify_answer_key.py` (T1 from raw PDF text, hand-check sheet for T2–T4); both conditions include Reddit.
- **Framing (§1):** primary = efficiency of incorporation; explanatory = social reporting (H3 stays registered).
- All written after seeing development H1/H2 and spreads, before any confirmatory outcome, H3 statistic or social-first share.

**Dec 18, 2026: Mastodon dropped from the monitored platforms (Alicia's decision)**
- Decided before freezing and before any H3 statistic or social-first share existed. Reasons come from the collection logs only: mastodon.social allows about 14 searches per minute (2026-27 could not finish before midday Dec 18), and volume is negligible (Oct 2025: 2 status claims vs 207 on Bluesky).
- Monitored platforms are now Bluesky and Reddit (`social_join.MONITORED`, spec §1, §4, §4a). The H3 sample needs complete coverage on both. The app's text and source filter are updated.
- Mastodon collectors stay in the repo. Any uploaded months are supplementary (low priority), outside coverage, T_soc, H3 and repeat grouping.

**Dec 18, 2026: Misimi's implementation checklist (bugs fixed; spec changes approved by Alicia)**
- **Bugs:**
  - Polymarket minute-bar look-ahead (up to 59 s) and 5-min chart bins;
  - Holm family fixed at 3;
  - placebo selector and boundary;
  - LP loss double counting;
  - H3 power inputs (H3 sample size, as-of cutoff);
  - absolute vs signed share labels;
  - export slowness (price table grouped once).
- **Spec (approved):**
  - T_soc counts only posts assigned to the same game;
  - the lookback starts at the later of T_off − 24 h and tip-off − 24 h (the searched window);
  - overlapping-events sensitivities (isolated only; one per report, team and direction);
  - exploratory publication-window vs strictly-after moves, alternative horizons, paired pre − post.
- **Consequence:** development H1/H2 must be recomputed. The earlier +0.42 / +0.62 pts included the look-ahead.
