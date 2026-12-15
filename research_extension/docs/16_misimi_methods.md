# Experiments 6 and 2 · Methods and reproduction

> **Integration note (Dec 15, 2026, Alicia Cheng, branch `final-research-integration`):**
> - Percentages in this document were converted to the project convention: **percentage change in forecasting error, negative = improvement**. That is minus the "gain" Misimi originally reported, with gain intervals [low, high] becoming [−high, −low].
> - Statements about the 202 NBA test games were updated.
> - Document links were renumbered: 14→16, 15→17, 16→18, 17→19.
> - Everything else is Misimi's original wording. The original is in commit `dce9bf4`; her result CSVs are unchanged in `results/misimi*/`, with standardized copies in `results/misimi_standardized/`.

Exploratory analyses on branch `misimi/experiments-6-2`, starting from Phase 1 commit `05f9ff3`. See [estimates](17_misimi_results.md), [decision log](../logs/experiment_log.md), [initial specification](../register/misimi_pilot.json), [source decisions](../register/misimi_sources.md) and [post-score checks](../register/misimi_rebuild.md). The initial specification fixes the races, queries, feature groups, clocks and models. The code implements the exact dictionaries and transformations. The registration is internal, without third-party timestamping. Neither experiment is a final test.

## Shared estimator and reporting

Each row is a left-labelled UTC interval. At the right edge, use events strictly before that edge. The target is a future market move. Let L(p) = log(p / (1 − p)) after clipping to [0.01, 0.99]. The target is L(p at t+h) − L(p at t). Carry only the last observed trade forward. Never fill backward. Compare every specification on the same complete rows within a horizon. Each model fits an intercept and ridge coefficients with α = 1 after fitting StandardScaler on training rows only. No tuning. No engagement counts, future volume or final outcomes as inputs.

Report pooled log-odds RMSE (primary) and MAE, plus probability RMSE and MAE using expit(L(current) + forecast) versus expit(L(current) + target). The result CSVs report **gain = 100 × (1 − model error / baseline error)**, so positive is better. **The documents now report the project convention, change in error = 100 × (model error / baseline error − 1) = −gain, so negative is better.** In result CSVs, columns ending in _base refer to the reference model, bare errors to the augmented model, and _gain to percentage improvement. Standardized copies with `_change_pct` columns are in `results/misimi_standardized/`. Improved counts refer to units with smaller RMSE. Use full-precision CSVs for calculations.

## Experiment 6 · Political markets

**Selection.** Apply the [Phase 1 criteria](../register/exp6_candidate_criteria.json) to [eligible markets](../results/exp6_feasibility/eligible_political_markets.csv). These require closed binary markets in the date range, clear resolution, at least $500,000 lifetime volume, 14 days of history and a searchable subject. Rank state Senate events by the sum of eligible contracts' volume and take the top three. Lifetime volume is retrospective sample selection. Choose only the Democratic Yes side per state to avoid doubling the observations. In Texas and Michigan the contract names the party. In Alaska it names Peltola. Require a complete trade cursor chain to the start, ≥12 traded dates and ≥180 traded hours, successful social retrieval and usable posts. All three qualified. Winner and runoff rules follow the market descriptions.

**Timing.** Collect October 20 00:00 through November 4 00:00 UTC, end exclusive. This gives 14 days before November 3 plus November 3 UTC, ending before most US election returns. Forecast hourly at 1, 6 and 24 hours and using minute bars at 1, 5 and 15 minutes throughout the same period. The 1-hour model with all social features is primary. Training target endpoints must be at or before October 30 00:00. Evaluation origins start then, with target endpoints no later than November 4 00:00. Keep causal history across the boundary. Later origins may use prices and posts already observed during evaluation. No refitting.

**Trade reconstruction.** Page Polymarket data-api /v2/trades by condition ID backwards, check cursor order and both outcome/token mappings, deduplicate by transaction hash, token, size, price, timestamp and side. Reverse API order for tied seconds. Reconstruct Yes as Yes price or 1 − No price. USD = shares × traded token price. Signed USD is positive for Yes buys or No sells and negative otherwise. Same-second ordering is approximate.

**Political baseline.** Current and four preceding one-bar logit changes, log1p trades, log1p USD, signed USD sum / (1 + total USD) and its lag, current price, log1p minutes since last trade, days since the listed start date, hours to the common endpoint, sine and cosine of UTC time of day, November 3 UTC flag, Michigan and Alaska indicators. Start dates coincide, so age and remaining time are redundant linear trends. The election indicator has no variation in training and cannot learn an election-day effect. The endpoint proxies scheduled resolution. Actual future settlement time would leak information.

**News control.** Add log1p unique new URLs per bar from 15-minute GDELT Events exports, contingent on a complete grid. Count a URL once per state at its first file time plus one hour. Normalize the decoded URL to lowercase alphabetic words. Match Talarico or Paxton, El Sayed or Mike Rogers, Peltola or Dan Sullivan, or the state followed by Senate. This is a proxy for coverage. It can capture unrelated people, syndication and commentary. File times do not prove first public availability. The five publisher checks in [event_checks.csv](../results/misimi/event_checks.csv) use datePublished metadata, never a model input. Two refer to the same legal action. The one-hour delay failed one publisher check. Use the no-news sensitivity for conclusions requiring stricter timing. No reliable, comprehensive calendar of exact poll release, endorsement, official announcement or breaking-news times was available. The lead labels in news_leads.csv are loose URL substring matches only.

**Bluesky retrieval.** Quoted searches for James Talarico / Ken Paxton / Texas Senate, Abdul El-Sayed / Mike Rogers / Michigan Senate and Mary Peltola / Dan Sullivan / Alaska Senate. Initial windows span 12 hours, halved recursively on 100 hits. The coverage check starts from 3-hour windows and halves at 85 hits down to one minute, then at 100 hits. Score the union as a sensitivity. Deduplicate by URI within race, drop missing timestamps and use max(created, indexed) to assign each post. Require at least one literal case-insensitive phrase in post text. This misses aliases and can retain namesakes. Neither search guarantees complete recall or captures deleted posts.

**Political features.** Within each race and bar, n is the number of retained posts. Sign is +1 for only the Democratic candidate, −1 for only the Republican, 0 for both or neither. Activity contains log1p n, log1p distinct authors, sum(sign)/(1+n), and lagged imbalance. The full model adds five features.

1. Log1p posts containing poll, polls, polling, survey, endors* words, result(s), ballot(s) or returns.
2. Sum of sign × sign(positive token count − negative token count), divided by 1+n. Positive words are win, wins, winning, lead, leads, ahead, gain, gains, support, surge. Negative words are lose, loses, losing, trail, trails, behind, loss, drop, scandal, defeat.
3. Log1p first appearances of nonempty lowercased texts after removing HTTP(S) URLs, converting non-word runs to spaces and trimming. Order by observable time then URI. This detects exact repetition. Factual novelty remains unverified.
4. Log1p posts linking through facets to a .gov host or AP News, Reuters, NY Times, Washington Post, NPR, CNN or Fox News domains, including subdomains. A link is a source proxy and does not validate the author or claim.
5. Log1p total posts in the preceding four completed bars.

**Dependence.** Rows overlap, prices can be stale, and the three races share a single election. Report pooled estimates, individual races and pooled errors after omitting one race from evaluation with predictions held fixed. Do not interpret these ranges as confidence intervals. There is one national event, so no credible election-cluster interval or test of a market-type difference. The traded-origin check keeps only rows with at least one current-bar trade, never requiring a future trade.

## Experiment 2 · Social platforms

**Reddit feasibility.** The [official access policy](https://support.reddithelp.com/hc/en-us/articles/14945211791892-Developer-Platform-Accessing-Reddit-Data) directs academic users to [Reddit for Researchers](https://support.reddithelp.com/hc/en-us/articles/49381918834964-Reddit-for-Researchers-Program). That dataset includes posts, comment relationships and hashed identifiers over five years, delayed by six months. Therefore r/nba game threads and team-subreddit discussions from October–December 2026 were too recent on December 14. A developer app would not resolve this. No Reddit application was submitted, and no Reddit data or paid X access was used. Comment completeness and timestamp precision for those games remain unverified.

**Fallback.** Collect public hashtag timelines from mastodon.social using descending max_id with since_id as the lower bound. [Tags](../results/misimi/mastodon_desc_tags.csv) include #NBA, all full team names without spaces, and selected nickname tags to limit unrelated traffic. Exclude edits and reblogs, deduplicate by status ID, use the later of created_at and the timestamp component of the instance's status ID as a visibility proxy. This may miss federation delay. The time span is October 20 00:00 to November 11 08:00 UTC and includes late November 10 games. A single instance and selected tags cannot measure all of Mastodon.

**NBA rows.** The first pilot uses existing local original-query data and corrected trade-only prices within the 62 eligible development games. The expanded run reconstructs only the approved 149 games with the Phase 1 collector, standardized queries and relevance filter. Train on 62 development games, evaluate on 87 validation games. Their dates overlap. For an additional forward check, keep October development and November validation games. Use exact ESPN boundaries, no label past the final play, and the [frozen M2](08_experimental_framework.md) as implemented by rx_framework.build_panel. M2 has five changes, log1p trades and volume, signed log1p flow and lag, score differential and its time-scaled version, current and lagged net points, time left and ESPN logit gap. All results are exploratory. No test game is selected.

**Alignment.** Both platforms must explicitly mention at least one team by full name, compact name or nickname. Nicknames require the existing basketball context rule. Deduplicate per game and platform. Use max(created, indexed) for Bluesky. Exclude uncovered minutes and missing lags. Sign +1 for home only, −1 for away only, 0 for both. Use the four activity features above per platform. Models add Bluesky, Mastodon or both to M2. This reduced common group differs from the original eight-feature Phase 1 M3. It does not replicate Alicia's separate content classifiers.

**Matching.** Within each game-minute draw the smaller of the two available counts per platform, without replacement, after sorting by game, minute, site and ID, seed 473. Rebuild all features including lags. Retain the full row grid, setting both counts to zero where either side is silent. This conditions both feature streams on simultaneous availability, so it cannot isolate content quality or represent a standalone forecast at deployment.

**Inference.** Resample complete paired games 10,000 times with seed 473. Report percentile 95% intervals for RMSE gains, date resampling, the Phase 1 date-or-shared-team sandwich standard error and game sign-flip p-values. Holm-adjust the nine unmatched tests within each run (Bluesky vs M2, Mastodon vs M2, both vs Bluesky at three horizons). Other contrasts, matched estimates and reruns are descriptive. Intervals are pointwise and do not account for selection across runs. The sandwich uses the project implementation with a floor at zero.

## Reproduction

Run from the repository root on the Phase 1 branch with the supplied scripts in place. Use a virtual environment containing the project requirements. The run used the existing local environment, with versions recorded in [run_manifest.json](../results/misimi/run_manifest.json). These differ slightly from the partner's pinned environment. The code needs the original project inputs under data/ and the Phase 1 metadata. Live searches can change, so exact replay uses the ignored local cache. Public HTTP access is needed for first collection and publisher rechecks.

```sh
cd research_extension
PY=../.venv/bin/python
"$PY" -m pytest -q code/test_rx_framework.py code/test_misimi.py
"$PY" code/pilot_collect.py trades
"$PY" code/pilot_collect.py posts
"$PY" code/pilot_collect.py audit
"$PY" code/pilot_news.py
"$PY" code/pilot_events.py
"$PY" code/pilot_politics.py --audit
"$PY" code/pilot_mastodon.py
"$PY" code/pilot_platforms.py
"$PY" code/pilot_rebuild.py
"$PY" code/pilot_platforms.py --rebuilt
"$PY" code/pilot_checks.py
"$PY" code/pilot_figures.py
```

If archive A is available and verified, the two rebuild commands can instead be replaced by `"$PY" code/pilot_platforms.py --expanded` to run a separate replication from those inputs. It overwrites the expanded and forward tables. Use a separate checkout for that comparison. The script filters the Parquet input by the eligible development and validation slug allowlist. The split file's SHA-256 must match the frozen version. None of these commands reads reviewer labels.

**Files.** Results, input coverage, estimator comparisons, news leads, reconstruction checks and hashes are in results/misimi. Figures are in figures/misimi. Data and prediction caches in data/misimi are excluded from git. Keep these private. No social post text, handles or author IDs are needed in the shareable outputs. For privacy, share only aggregate results, methods, code and logs.

**Replay details.** The trade collector stores a cursor chain, retains only necessary trade fields and verifies the condition and tokens. Search caches are keyed by race, phrase and start/end seconds. A failed search aborts the affected collection instead of treating it as silence. The URL collector allows a missing grid file only by disabling the news control for the entire fit. The NBA rebuild uses separate caches and writes no Phase 1 tables. Raw API records can change because of indexing, edits or deletions. A sensitivity run cannot recover permanently missing posts.

After generating the tables and figures, run the [additional review checks](19_misimi_review_checks.md#reproduction), then run `"$PY" code/pilot_report.py` for the offline HTML viewer. The validation audit reconstructs the eight-feature original M3 separately from the four-feature models. It uses the local reconstruction when present. The common-horizon table keeps Alicia's archived M3 percentage as the published reference.
