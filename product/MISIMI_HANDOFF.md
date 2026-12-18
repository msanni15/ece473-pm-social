# Courtside: social layer handoff (for Misimi and her Claude session)

> **How to use this file:** open the repo in your editor on branch `product/social-misimi` and tell your Claude: *"Read `product/MISIMI_HANDOFF.md`, `product/CONTRACT.md` and `product/contract.py`, then do the tasks in order."* This file is self-contained: you don't need any earlier conversation.

## 1. What we are building and why
**Context:**
- Our in-game research (Bluesky post counts vs Polymarket NBA prices) was null on the frozen 202-game holdout.
- The rv5 result did not replicate on 1,972 historical games.
- Feedback (60/100): post counts were too slow and too aggregate, and the baseline wasn't tied to market behaviour.

**Courtside** carries that research forward at the level of individual news events, before games start.
- **Ledger:** for each player availability change (e.g. *Questionable → Out*), it records:
  - when social media first reported it (Bluesky / Reddit / Mastodon);
  - when the official NBA injury report showed it;
  - how the Polymarket and Kalshi prices and trade flow moved around those times.
- **Customer:** NBA prediction-market market makers and traders. Their problem is news-driven adverse selection (course chapters 5–7: Glosten–Milgrom, stale quotes) on Polymarket's order book (chapter 9).

**Split:**
- **You own the social layer and Kalshi.**
- **Alicia's session owns:** official injury reports, Polymarket prices, trades and wallets, the ledger join, all statistics, and the app.
- The only interface between us is the data contract.

## 2. Project rules (tell your Claude these explicitly)
1. Commit under your own Git identity. **No `Co-Authored-By` lines and no AI attribution in commits or PRs**, even if Claude Code's default asks for them.
2. Never rewrite history or force-push. Push only to `product/social-misimi`; merging into `product/pregame-ledger` happens after Alicia reviews it.
3. Do not edit anything under `research_extension/config/`, `research_extension/results/final/`, `research_extension/code/phase3_holdout.py` or other frozen specs and results.
4. **No paid APIs, no X/Twitter, no scraping around access controls.** Respect rate limits and each platform's terms.
5. **No collected data in git:**
   - write to `$COURTSIDE_DATA` (default `product/data_private/`, already git-ignored);
   - share through our Google Drive folder;
   - credentials go in `.env` (git-ignored), never in code.
6. **Missing is not zero:** a failed request is a `failed` window with empty `n_items`.
7. **Do not compute social-vs-price statistics** (lead times against the market, price moves). Those are the frozen confirmatory tests and run from a pre-registered spec in Alicia's session.
   - You may inspect **2024-25** posts freely to build and tune rules.
   - **2025-26 and 2026-27 are the confirmatory seasons** (one combined test, approved by Alicia on Dec 17): collect them, but don't tune rules on them.
   - Record the commit hash of the rules you freeze.
8. Report nulls and failures honestly in `product/social/COLLECTION_LOG.md`, with dates, counts and failed windows.

## 3. Setup
- Python 3.11+ (the repo's `src/pmsocial` uses 3.10+ syntax): `pip install -r requirements.txt praw`.
- Contract tests must pass before you start and before every push: `python -m pytest product/tests`.
- Build against `product/fixtures/*.csv` until the real `games.csv` and `players.csv` arrive.
  - Alicia's session produces them first.
  - They go in Drive under `courtside/reference/`.

## 4. Your folders
```
product/collectors/social/   bluesky.py  reddit.py  mastodon.py  kalshi.py  run_shards.py
product/social/              match.py (player/team/game matching)  claims.py (availability claims)
                             dedup.py (near-duplicates, clusters)  COLLECTION_LOG.md
product/tests/               test_social_*.py (your tests)
```
Don't touch `product/contract.py`. Propose contract changes to Alicia instead.

## 5. Tasks, in priority order
### T1. Bluesky pre-game collector (most important)
- **Reuse** the window-splitting logic in `src/pmsocial/bluesky.py` (`_collect_window`, `_slim`).
  - Verified Dec 17, 2026: `api.bsky.app/xrpc/app.bsky.feed.searchPosts` works without login and honours `since`/`until` for past dates.
  - It refuses cursor or page-2 requests, so windows that come back full (100 posts) are split: 15 → 5 → 1 min. A window still full at 1 minute is `truncated`.
  - Keep the ~0.12 s spacing between requests.
- **Queries per game**, in the window [tipoff − 24 h, tipoff]:
  - **player queries:** `"First Last"` for every player on either roster that day (from `players.csv`, using `valid_from`/`valid_to`), plus aliases;
  - **team queries:** the existing approved team queries (`research_extension/code/collect_expanded.py: team_queries`).
- **Season order:** 2025-26 → 2024-25 → 2026-27 to date. Shard by season-month. The collector must be resumable: skip any query window that already has a row in `collection_windows`.
- **Output:** `social_posts` and `collection_windows` rows that pass the contract.
  - `observable_utc` = `indexedAt`; `query_type` = `player` or `team`.
- **Done when:** a full month passes `contract.read`; a rerun adds no duplicates; there's a test where a failed request produces a `failed` window with empty `n_items`; volume is logged in COLLECTION_LOG.

### T2. Reddit collector (`product/collectors/social/reddit_archive.py`)
- **Source (spec §4a, Dec 18, 2026):** historical posts for 2024-25 through 2026-27 come from the **Arctic Shift search API**, queried per subreddit and per game window. Bulk dumps (Pushshift, Academic Torrents) are not used; `tests/test_no_unauthorised_sources.py` fails if one appears in code.
- **Subreddits** (check that each name resolves before collecting):
  - r/nba, r/fantasybball, r/sportsbook;
  - team subs: AtlantaHawks, bostonceltics, GoNets, CharlotteHornets, chicagobulls, clevelandcavs, Mavericks, denvernuggets, DetroitPistons, warriors, rockets, pacers, LAClippers, lakers, memphisgrizzlies, heat, MkeBucks, timberwolves, NOLAPelicans, NYKnicks, Thunder, OrlandoMagic, sixers, suns, ripcity, kings, NBASpurs, torontoraptors, UtahJazz, washingtonwizards.
- **Same rules as Bluesky:**
  - run posts through your existing matching, claims and dedup (`social/match.py`, `claims.py`, `dedup.py`);
  - drop removed or deleted posts;
  - if the archive captured a post more than 1 hour after it was created, keep only the title;
  - log every query window in `collection_windows` (`ok`, `truncated` or `failed`); a month with no posts is "not collected", never "no report";
  - be polite to the API (spacing between requests, back off on errors);
  - author names and IDs never leave `data_private`.
- **Shards:** `social_posts/reddit/<season>/<YYYY-MM>.csv.gz` and `collection_windows/reddit/...`, contract-valid, listed in `SHA256SUMS.txt` (keep each file under 10 MB if you can, so the Drive connector can fetch it).
- **Write-up:** the method is disclosed in the report.
- **Output fields:**
  - `observable_utc` = `created_utc`; `post_id` = `reddit:t3_<id>` or `reddit:t1_<id>`;
  - `query` = `<subreddit>/new` or `<subreddit>/comments/<id>`;
  - `query_type` = `subreddit_listing` or `game_thread`.
- **Done when:** two consecutive runs overlap with no duplicates or gaps (checked against `collection_windows`), and contract tests pass.

### T3. Matching, claims, de-duplication (`product/social/`)
- **`match.py`** assigns `game_id`, `team` and `player_ids`.
  - A full-name match counts by itself.
  - A last-name-only or alias match needs basketball or team context (reuse `research_extension/code/rx_relevance.py: passes_context`, `rx_common.team_aliases`).
  - `relevance_pass` follows the same rule. Set `relevance_rule` to the rule version.
- **`claims.py`** sets `availability_claim` and `claim_player_id` with transparent regex rules, written and tuned on **2024-25 only**:
  - "ruled out", "won't play", "will miss", "OUT" → `out`;
  - "doubtful" → `doubtful`;
  - "questionable", "game-time decision" → `questionable`;
  - "probable" → `probable`;
  - "will play", "available", "cleared", "upgraded to available" → `available`;
  - otherwise `none`.
  - Handle negation ("not ruled out") and posts about past games.
- **`dedup.py`** sets `near_duplicate` and `duplicate_of` using the `build_social_posts.novelty` rule (char_wb 3–5-gram TF-IDF, cosine ≥ 0.85, within 30 min). `cluster_id` groups posts with the same `claim_player_id` and claim within 6 h.
- **Freeze:** once these rules are final, commit them and write the commit hash in COLLECTION_LOG as `social_rules_frozen_at`.
- **Done when:** unit tests cover each claim pattern, negation, last-name ambiguity and duplicate detection.

### T4. Kalshi prices
- **Verified Dec 17, 2026 (public, no login):**
  - `https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker=KXNBAGAME`;
  - older settled markets under `/historical/markets`;
  - 1-minute candles at `/series/KXNBAGAME/markets/{ticker}/candlesticks?start_ts=&end_ts=&period_interval=1`;
  - trades at `/markets/trades?ticker=`.
- **Output:** `market_prices` rows with `venue=kalshi`, `source=candle_close`, `price` in [0, 1] (dollars), `bid`/`ask` from the candle where present, for [tipoff − 48 h, tipoff].
  - Map each event ticker (e.g. `KXNBAGAME-26DEC16LALMIN`) to our `game_id`, using the team codes and the date in `games.csv`.
  - Log every unmapped ticker.
- **Done when:** at least 95% of 2025-26 and 2026-27 games with a Kalshi market are mapped, and contract tests pass.

### T5. Mastodon (supplementary only; not a monitored platform since Dec 18, spec §4a)
- Extend `research_extension/code/pilot_mastodon.py` (hashtag timelines on mastodon.social) to pre-game windows and write `social_posts` with `platform=mastodon`.
- Expect very low volume; log it honestly.
- If uploaded: header-only files for empty months, every window logged. It is kept out of coverage, T_soc, H3 and repeat grouping, so it never changes the Bluesky or Reddit files.

### T6. Gold labels (with Alicia)
- Alicia's session will publish a frozen, seeded sample of 2024-25 posts with a labelling sheet.
- **You and Alicia both label all 300 posts, independently** (the sampler writes identical sheets, `label_sheet_alicia.csv` and `label_sheet_misimi.csv`): relevant (y/n), player, availability claim. Don't compare answers until both sheets are done.
- **The sample is drawn once, after Reddit 2024-25 is imported,** so Reddit claim posts get their own stratum (floor 20). No labels exist before it is drawn.
- Agreement (Cohen's κ, reuse `research_extension/code/score_relevance_review.py: kappa`) and rule accuracy are reported from those labels.

## 6. Hand-back checklist (each time you push)
- [ ] `python -m pytest product/tests` passes.
- [ ] No data, `.env` or credentials in `git status`.
- [ ] COLLECTION_LOG updated: date, seasons covered, rows, failed or truncated windows, any API changes.
- [ ] Shards uploaded to Drive under `courtside/social/...` and `courtside/market/kalshi/...`.
- [ ] Commits under your name, with no AI co-author lines.
