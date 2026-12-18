social_rules_frozen_at = 8666cceaa7f765abb95caa8329c0632292de3a1a

2026-12-17 · contract 1.1.0 · private verification only · 2024-25

| Local game date | Source | Windows | Failed | Truncated | Query rows | Unique posts | Claim posts | Claim clusters |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Mar 10 LAL–BKN | Bluesky | 7 | 0 | 0 | 524 | 320 | 5 | 4 |
| Mar 10 LAL–BKN | Mastodon | 4 | 0 | 0 | 98 | 95 | 0 | 0 |
| Apr 21 LAC–DEN | Bluesky | 5 | 0 | 0 | 225 | 173 | 0 | 0 |
| Apr 21 LAC–DEN | Mastodon | 3 | 0 | 0 | 104 | 102 | 0 | 0 |

- Partial rosters only. March used two players and April used one. Both used team searches and public hashtags. Counts measure search returns. No full-archive coverage or manual claim validation is implied.
- A preliminary Bluesky cursor request returned HTTP 403. The final searches used time subdivision. Social reruns made zero new requests. The synthetic 30-day test covered 210 queries.
- Apr 21 Kalshi returned 388 one-minute closes across two team markets over the 48-hour window. Both windows succeeded. A preliminary inventory probe combining event and series filters returned HTTP 400. The pilot used the event filter alone. The full collector uses the series filter alone.
- Reddit access pending. No application submitted, credentials created, requests scheduled or posts collected.
- Full reference shards, confirmatory coverage, Kalshi mapping rate and independent labels pending. Verification files stay under the ignored data root.

2026-12-17 · restart verification · same 2024-25 pilots

- Offline checks reconciled all 19 social searches and both Kalshi windows. No failed or truncated windows. Export checksums stayed unchanged. Both pilot rosters were partial.
- Public Kalshi inventory check covered 3,890 market tickers across 1,945 events. Of those events, 1,943 had matching team pairs using contract codes. Two included teams outside the contract. The game mapping rate still needs the shared schedule.

2026-12-17 · first reference-backed run · in progress

- The local reference files passed contract validation with 3,051 games and 1,264 roster spells. Both teams had active roster entries for every game.
- Matched both Kalshi team tickers for 1,320 of 1,326 scheduled games in 2025-26 and 399 of 399 in 2026-27. The 2024-25 match count was 86 of 1,326. These counts describe inventory coverage only.
- Initial checkpoints covered 352 Bluesky searches in 2025-26 (4,555 query matches) and 274 Kalshi windows (160,362 closes), with no failures or truncation in this snapshot. The full run is incomplete. Mastodon follows Bluesky. Reddit remains disabled.
- Tested the inactive workflow's recent refresh command offline, including pregame updates, outage recovery and final collection at tipoff. No workflow or publishing changes.

2026-12-17 · first real month verified · collection continues

- October 2025 Bluesky covered 80 games. All 2,934 searches succeeded with no truncation. Both contract files passed validation with 33,778 post-query rows. An isolated replay made zero network calls and preserved both file hashes.
- Kalshi exports for October through December 2025 passed contract and window checks with 761,842 minute closes over 992 successful team windows. No failed or truncated requests in these files. Both sides of the Dec 16 SAS–NYK game lacked a matching market.
- Mastodon began caching queries in parallel. The first 122 October searches succeeded with no truncation. Monthly annotation and reconciliation with Bluesky still run serially.

2026-12-17 (evening) · collection status · rules unchanged

- Bluesky 2025-26 completed October through March. That's 1,139 games, 43,100 searches (all ok, 0 failed, 0 truncated) and 455,692 post-query rows. April through June 2025-26, then 2024-25 and 2026-27, are still running.
- Kalshi offline check: 2025-26 has both team markets for 1,320 of 1,326 games (99.5%). 2026-27 to date has 398 of 399 (99.7%). 2024-25 has data only from April 2025 (Kalshi did not list KXNBAGAME earlier), so October to March 2024-25 have no market data. All saved Kalshi windows are ok. None failed or were truncated.
- Mastodon prefetch stopped after 133 ok searches and 1 failed request (RetryError on repeated HTTP 429). Requests are now spaced to stay under mastodon.social's 300-per-5-minute quota and wait for the server's reset time. A 429 now stops the run with no retries.
- Failed windows (social and Kalshi) are now retried on the next run and replaced in place, so a transient outage no longer leaves a permanent gap. Windows that fail again are still recorded as failed with an empty n_items.

2026-12-17 (night) · reference files replaced · first Drive upload

- Uploaded finished shards to Drive `courtside/social/` and `courtside/market/kalshi/` with a SHA256SUMS.txt: Bluesky for October 2025 to March 2026, and every Kalshi month. All 54 files verified after copying.
- Alicia replaced `courtside/reference/` with files covering 2019-20 to 2026-27 (games sha256 23e3f14c…, players fca4902c…). Both pass the contract. Within 2024-27 no tipoff changed and no roster spell was dropped. 608 games gained roster players (543 in 2024-25, 65 in 2025-26), which means 1,012 extra Bluesky player searches. A resumable pass after the current run adds only those.
- Nine games are in the old reference but not the new one. Five are 2024-25 games from January 2025. The other four are nba-mia-chi-2026-01-08, nba-gsw-min-2026-01-24, nba-den-mem-2026-01-25 and nba-dal-mil-2026-01-25, which already have Bluesky searches and 8 Kalshi windows. Those rows are kept and now report as outside the plan. Reason for removal is pending confirmation from Alicia.

2026-12-18 · correction: Reddit archive

- Commit ebf69b9's message says the Arctic Shift collector was "approved by Alicia". That was wrong. Alicia did not approve archive use (Amendment 01 §C), and Amendment 02 §B.3 keeps Arctic Shift, Pushshift and Academic Torrents excluded. The old commit is left as is. This entry corrects it.
- What happened: on Dec 17, about 34 MB of Arctic Shift search-API results (r/nba and some team subreddits, Oct 2024 to Dec 2026, 91 subreddit-months) were downloaded to Misimi's private raw folder before the decision. Collection stopped when Amendment 01 was pushed. None of it was labelled, exported to `social_posts`, analysed or uploaded to Drive. The collector has been removed from the code. The raw files are still on Misimi's laptop, unused, and their deletion is pending a team decision.
- Reddit status: no Reddit data are in any shard. Amendment 02 allows Reddit only through an authorised route (the Reddit Data API or Reddit for Researchers). Neither credential exists yet.

2026-12-18 · Bluesky 2024-25 (development) upload

- Uploaded Bluesky 2024-25 October to March to Drive `courtside/social/`. All 72 files on Drive match SHA256SUMS.txt. `tools/import_shared.py` (check mode) passes all 72 data files. Its notes cover the 9 postponed games in the old reference, plus posts whose client clock ran ahead (timing uses observable_utc).
- All six months have every planned search done, with 0 failed. November has 4 truncated windows. April to June are collecting and will be uploaded when complete.
- Update: April to June 2024-25 also completed (5,742 + 1,493 + 272 searches, all ok) and were uploaded. The whole Bluesky 2024-25 development season is now on Drive. All 78 files match SHA256SUMS.txt.

2026-12-18 · Reddit: method and access basis (spec §4a, consolidated Dec 18)

- **Method:** Arctic Shift search API (`https://arctic-shift.photon-reddit.com/api/posts/search`), submissions only. Each request is per subreddit, in ascending time order, 100 per page. Each checkpoint covers one subreddit for one UTC month (one day per chunk for r/nba, otherwise a month, halving on server timeouts). Posts are assigned to pregame windows [tip-off − 24 h, tip-off) offline. Subreddits: r/nba, r/fantasybball, r/sportsbook and the 30 team subreddits (all checked to resolve on Dec 17). Bulk dumps are not used.
- **Access basis:** the team decision recorded in spec §4a (Alicia and Misimi, Dec 18, 2026) allows Arctic Shift's public search API for historical 2024-25 to 2026-27 posts, with the method disclosed in the write-up. The service is free and needs no login. We follow its published guidance: a couple of requests per second at most, and wait on HTTP 429.
- **Politeness:** at most 1 request per second across 2 workers. Server "slow down" (422) or 429 responses pause every worker before retrying. No logins, proxies or block evasion.
- **Content rules:** posts removed or deleted (no author or text) are dropped. If the archive captured a post more than 1 hour after creation, only its title is kept. Every subreddit-month is logged in `collection_windows`, and a failed window has an empty `n_items`.
- **Timeline:** the fetch ran Dec 17 from about 21:40, paused at about 23:15 when Amendment 01 excluded it, and resumed at about 00:00 on Dec 18. The paused downloads were kept private and unused, and are now in scope under §4a. No Reddit data have been exported or uploaded as of this entry.

2026-12-18 · Bluesky 2026-27 complete and uploaded

- October to December 2026 (to Dec 18): 3,302 + 8,074 + 3,607 searches, all ok, 0 failed, 0 outside the plan. 55,835 + 111,552 + 67,025 rows.
- Uploaded to Drive `courtside/social/`. All 84 listed files match SHA256SUMS.txt. `tools/import_shared.py` (check mode) passes every listed file, with 0 missing. Its notes cover 4 postponed January 2026 games and posts whose client clock ran ahead. The 4 unlisted files are the shared reference CSVs.
- November (18 MB) and December (11 MB) exceed the 10 MB guideline, like the Bluesky 2024-25 months already imported, and were kept whole so each file is one month.
- Bluesky collection is now complete for all three seasons.

2026-12-18 · Mastodon dropped from the monitored platforms (spec §4a, decided before the freeze)

- Mastodon collection stopped at about 01:00. Cached: 2024-25 October and part of November; 2025-26 October to December and part of January. Exported shards (2024-25 October, 2025-26 October) were moved out of the shared tables into `data_private/excluded/mastodon_2026-12-18/` and were never uploaded. Nothing from Mastodon is on Drive.
- Repost grouping (`annotate_month`) now covers Bluesky and Reddit only; a Mastodon export, if ever run, annotates Mastodon alone and never rewrites Bluesky or Reddit shards.
- Reddit months are now exported as soon as their fetch completes, no longer waiting on Mastodon. Each Reddit export regroups that month's Bluesky shard, so Bluesky 2024-25 will be re-uploaded with Reddit 2024-25 and must be re-imported with `--force`.

2026-12-18 · Same-game audit, matcher v2, and timestamps

- **Audit (Bluesky 2024-25 claim posts, 8,187 post-game pairs, before the fix):**
  - Observable after tip-off: 0.
  - Observable more than 24 h before tip-off: 0.
  - Posts that mention a third team: 485, mostly false alarms ("PJ Washington", past games).
  - Posts that name a different opponent or game day in forward-looking phrasing: 326 (4.0%), of which about 90% were genuinely about another game on spot checks.
  - The typical case is a fantasy-news repost on a back-to-back, e.g. "Moses Moody ruled out Thursday vs Pistons" observed after Thursday's tip-off and so inside Friday's (gsw-ind) window.
  - Only 13 posts were assigned to more than one game.
- **Fix (`match.py`, rule `player_v2`, tuned on 2024-25 only):** a claim is set to none for a game when the post names another game day, or another opponent ("vs/against/at X"), in forward-looking phrasing, without also naming this game's opponent, "tonight" or this game's day. Past-game mentions ("suffered against the Pacers on Saturday") keep the claim. Tests are in `test_social_rules.py::test_claim_about_another_game`.
- **Claim posts after relabelling:** 2024-25 7,877 (was 8,178), 2025-26 9,061 (was 9,188), 2026-27 3,114 (was 3,177). The rebuild also picks up the expanded reference rosters for months exported before the switch.
- **Relabelling:** every Bluesky month (all three seasons) was rebuilt from the saved checkpoints, with no new requests, and Reddit is re-exported with the same rule. The previous shards are kept privately in `excluded/pre_v2_labels_2026-12-18/`.
- **The 9 claim posts without cluster_id:** each was a post found by several queries whose rows had been labelled at different times (before and after the reference switch), so the copies disagreed. Clusters are assigned from the first copy, and that copy had no claim. After the full rebuild there are 0 such rows, and 0 posts whose copies disagree.
- **Drive:** posts files over 9.5 MB are split by rows into `<month>a/b/c.csv.gz` (Drive only; local stays one file per month). Collection windows stay whole.
- **Timestamps:**
  - Bluesky `observable_utc` is the server's `indexedAt`. `createdAt` is author-controlled and kept only as `created_utc`. Posts whose client clock ran ahead (observable before created by more than 60 s) are noted by the importer, and timing always uses observable.
  - Reddit `observable_utc` = `created_utc`, Reddit's server timestamp (not author-controlled). Arctic Shift's `retrieved_on` is when the archive captured the post. Posts captured more than 1 h after creation keep only their title, since the body may have been edited after the fact. Removed or deleted posts are dropped. So "observable" for Reddit means posted publicly on Reddit, not when the archive saw it.
- **Gold sample (Bluesky half):** 75 claim posts (`availability_claim != none` at draw time), drawn with `pandas.sample`: 25 with seed 473, then 50 with seed 474 from the rest. It was not drawn with `sample_gold.py`. The Reddit half will be drawn the same way (75 posts, seed 473, then 474). Pipeline labels were refreshed to v2 (2 of the 75 are no longer claims; the v1 label is kept in `availability_claim_v1`).

2026-12-18 · Reddit 2024-25 complete; Reddit gold sample; continuing Alicia's pipeline

- Reddit 2024-25 complete: all 9 months were fetched, exported with `player_v2` and uploaded to Drive (last at 03:06) with SHA256SUMS. Every window is ok. Each month's Bluesky shard was re-uploaded with it (repost groups regrouped). Reddit 2024-25 has 1,337 claim posts.
- Gold sample, Reddit half: 75 claim posts, drawn with `pandas.sample`, 25 with seed 473 then 50 with seed 474 from the rest (the same method as the Bluesky half). Sheets are `label_sheet_{alicia,misimi}_reddit.csv`, and Alicia's copy is on Drive `eval/`. Misimi's Bluesky and Reddit sheets are complete (rule-based cleanups are noted per row) and kept private until Alicia's are done.
- Reddit 2025-26 and 2026-27 are being exported month by month and uploaded automatically.
- The analysis runs in a separate data folder (`COURTSIDE_DATA=~/courtside_analysis`, outside the repo). The collectors still need whole-month Bluesky shards in `data_private/` for the remaining Reddit exports, while the importer replaces them with a/b/c splits.
- ESPN box scores (`raw/espn/summary`) were not in the handoff zip. They were re-fetched for 2024-25 (1,321 games) and 2025-26 with the cached `espn_reference.get` (0.2 s spacing), without rebuilding the reference tables. 0 failures.
- `recompute_h3_power.py` is deferred. Its one-time output includes the confirmatory count of eligible complete-coverage events, which needs the 2025-26 official events (injury PDFs still downloading), the confirmatory Reddit import and the 2025-26 minutes. Its gates only check 2024-25, so running it now would permanently record a wrong count.
