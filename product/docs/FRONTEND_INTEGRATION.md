# Courtside frontend–backend integration spec (API v1)

**Status:** draft for the frontend team, Dec 17, 2026. The backend owner is Alicia (pipeline, `product/app/export.py`).
**Scope:** every file the frontend reads, what each field means, how time and missing data work, and what the frontend must not do.

Each endpoint is tagged:
- **[now]** exists today under the old v0 path; the field mapping is given below.
- **[planned]** the pipeline already has the data, and `export.py` needs the new writer.
- **[blocked]** waits on data that is still being collected.

---

## 1. Architecture: why there is no server or database

Inspected in the repo (`product/`):

| Piece | What exists | Consequence for the frontend |
|---|---|---|
| Data store | Contract tables as CSV in private storage (`$COURTSIDE_DATA`, git-ignored), validated by `contract.py` | The **only** database. The frontend must not create another one. |
| Analysis | `stats/event_moves.py`, `stats/run_analysis.py`, `stats/base_rates.py` | The frontend never recomputes price moves, CIs or eligibility. It displays exported values. |
| API | `app/export.py` writes static JSON into `app/site/data/`, applying the **freeze lock** and **privacy lock** | The "endpoints" are static files at stable paths. |
| Hosting | `.github/workflows/courtside-daily.yml` (inactive until approved): collect, export, deploy to GitHub Pages | The frontend build output must be static files. Routing must work without server rewrites, i.e. hash routes. |
| Current UI | `app/site/{index.html, app.js, style.css}`: about 260 lines of plain JS, no build step | Can be replaced. Keep `tests/app_smoke.mjs` (render and replay-leak checks) passing, or port it. |

**Recommended stack:** Vite + TypeScript + Preact, with uPlot for time series.
- **Why:** it builds to static files for GitHub Pages; React-compatible components in about 4 KB; uPlot handles minute-level series with tens of thousands of points.
- **Constraints:**
  - The build output replaces `app/site/`, and `export.py` keeps writing `app/site/data/`.
  - No SSR, no server, no client-side database, no third-party analytics.
  - TypeScript types should be generated from the JSON Schemas in `data/v1/schema/` [planned], so the Python side stays the single source of truth.
- **Alternative:** if the team prefers no build step, plain TS modules will also work; the data contract below doesn't change.

**Data flow:**
```
collectors ─► contract tables (private CSV) ─► ledger/ + stats/ ─► export.py ─► site/data/v1/*.json ─► frontend
                                                     ▲ freeze lock, privacy lock applied here, never in the browser
```

---

## 2. Conventions

### 2.1 Time
- **Format:** every timestamp is an ISO-8601 UTC string ending in `Z`, at second precision: `"2026-12-02T21:00:00Z"`. Field names end in `_utc`.
- **Date-only fields:**
  - `date` is the game's US Eastern calendar date, `"YYYY-MM-DD"`.
  - Roster spells use `valid_from` / `valid_to` as dates, both inclusive.
- **Display:** in `America/New_York` by default, with a UTC toggle. Never parse dates without a time zone.
- **What each event time means.** The frontend must not treat these as interchangeable.

| Field | Meaning | Precision |
|---|---|---|
| `report_stamp_utc` | The time printed on the official report (when it was due) | NBA cadence: about 3 a day in 2020-21, hourly to about Dec 2025, then every 15 min |
| `published_utc` | Server upload time of the PDF (`Last-Modified`), when captured. Spot checks: 3–4 s after the stamp | seconds; `null` if not captured |
| `observable_utc` | Earliest provable public time of a social post (Bluesky `indexedAt`, Reddit `created_utc`) | seconds |
| `created_utc` | The post's own claimed time. Shown, never used for timing | seconds |
| `ts_utc` (prices) | Start of a 1-minute bucket. The value is the last trade in `[ts, ts+60 s)` | 1 minute |
| `knowable_utc` | **When the item could first have been known.** The replay slider filters on this and nothing else | seconds |

- **Replay rule.**
  - At replay time `T`, show an item only if `knowable_utc <= T`.
  - Market-reaction fields get their own `knowable_utc` (the end of the post-report window, report + 30 min). Before that they must show as pending.
  - The backend sets every `knowable_utc`; the frontend must not hard-code offsets.

### 2.2 IDs
| ID | Form | Note |
|---|---|---|
| `game_id` | `nba-{away}-{home}-{YYYY-MM-DD}` | Same as Polymarket slugs |
| `team` | lower-case key, e.g. `bos`, `gsw`, `nop` | `data/v1/teams.json` maps it to a name and colors |
| `player_id` | `espn:4702670` | In file paths, the `:` becomes `-`: `players/espn-4702670.json` |
| `event_id` | 16 hex characters | Stable across rebuilds unless the source data changes |
| `cluster_id` | string | One piece of news repeated across posts |

### 2.3 Numbers
- **Probabilities:** in [0, 1], always P(the named team wins). Don't format them as cents.
- **Price moves (`pre`, `post`):** signed, in probability units. Positive means the price moved the way the news implies (a player ruled out lowers his team's price). Display as points: `0.031` → `+3.1 pts`.
- **Money:** USD, rounded to cents.

### 2.4 Missing data: null is never zero
A missing value is `null`, plus a reason in a sibling `*_status` field or a `missing` object. **Never show `null` as 0, "—" without a tooltip, or an empty chart without the reason.**

`missing` reason codes:
| Code | Meaning | Suggested UI |
|---|---|---|
| `locked_until_freeze` | Confirmatory season (2025-26, 2026-27) before the spec is frozen. The value exists but is deliberately withheld | lock icon: "Hidden until the pre-registered test is run" |
| `no_market` | No market existed (e.g. Polymarket before Oct 2024, except some 2023-24 daily bundles) | "No market" |
| `no_trades_in_window` | Market existed, but nothing traded in the window | "No trades" |
| `stale_price` | Last trade more than 30 min before the reference time | "Stale price" |
| `not_collected` | The source was not searched for this window | "Not collected" |
| `collection_failed` | Searched, but the request failed (logged in `collection_windows`) | "Collection failed" |
| `not_applicable` | e.g. an initial listing has no "before" state | hide |
| `insufficient_data` | n below the reporting threshold (stats) | "Too few events (n = 7)" |
| `private` | Exists, but never published (wallet addresses, full post text) | hide |
| `source_unavailable` | The source cannot answer this for this period, e.g. ESPN news history | "Source has no history" |

---

## 3. Shared types (TypeScript notation)

```ts
type UTC = string;            // "2026-12-02T21:00:00Z"
type Team = string;           // "bos"
type Prob = number;           // 0..1
type Missing = { code: MissingCode; detail?: string };

type Estimate = {             // every statistic in the app uses this shape
  value: number | null;
  ci95: [number, number] | null;
  n: number;                  // units counted (events, listings, games)
  n_eff?: number | null;      // effective n after clustering (date/game), when computed
  unit: "probability" | "share" | "minutes" | "usd" | "pts";
  method: string;             // e.g. "wilson", "date-cluster bootstrap, 10,000 draws"
  tier: "descriptive" | "exploratory" | "confirmatory";
  missing?: Missing;          // present iff value is null
  caveat?: string;            // e.g. "listings treated as independent: CI too narrow"
};

type Status = "out" | "doubtful" | "questionable" | "probable" | "available" | "not_listed";
```
- **Display rule for `Estimate`:** always show the CI next to `value`, plus `n`, and `n_eff` when present.
- **`tier` labels must be visible.** Exploratory results must never look like confirmatory ones.

---

## 4. Endpoints

**Example values are illustrative (shapes, not findings) unless marked real.** All paths are relative to the site root, e.g. `GET data/v1/meta.json`. Files are regenerated by each pipeline run, and a file's contents change only when the data does. Cache with `ETag`; GitHub Pages provides it.

### 4.1 `data/v1/meta.json`: always load first [now → `data/meta.json`]
```json
{
  "api_version": "1.0.0",
  "contract_version": "1.1.0",
  "generated_utc": "2026-12-17T23:48:05Z",
  "frozen": false,
  "confirmatory_seasons": ["2025-26", "2026-27"],
  "development_seasons": ["2024-25"],
  "seasons": ["2019-20", "2020-21", "2021-22", "2022-23", "2023-24", "2024-25", "2025-26", "2026-27"],
  "data_through_utc": { "nba_injury_report": "2026-12-17T23:00:00Z", "polymarket": "2026-12-17T23:40:00Z",
                        "espn_schedule": "2026-12-17T23:30:00Z", "bluesky": null, "reddit": null },
  "counts": { "games": 9318, "events": 1825, "changes": 402, "posts": 0 }
}
```
- If `frozen` is false, every confirmatory-season reaction or price path is withheld (`locked_until_freeze`).
- A `null` in `data_through_utc` means the source isn't in the pipeline yet. Show it as "not yet available", not as "no data".

### 4.2 `data/v1/sources.json`: completeness per source × season [planned]
Drives the Sources page and every "coverage" badge.
```json
{
  "sources": [
    { "source": "nba_injury_report", "kind": "official", "timing": "report_stamp (published_utc where captured)",
      "seasons": { "2024-25": { "coverage": 0.97, "expected": 2260, "found": 2192, "status": "complete",
                                "notes": "hourly cadence; 3 reports/day in 2020-21" } } },
    { "source": "polymarket", "kind": "market", "timing": "trade timestamps, 1 s",
      "seasons": { "2023-24": { "coverage": 0.23, "expected": 1319, "found": 308, "status": "partial",
                                "notes": "daily bundle markets only; most dates have none" },
                   "2022-23": { "coverage": 0.0, "status": "source_unavailable" } } },
    { "source": "espn_news", "kind": "news", "seasons": {}, "status": "source_unavailable",
      "notes": "ESPN returns current news only; no history (checked Dec 17, 2026)" }
  ]
}
```
`status` is one of `complete | partial | in_progress | source_unavailable | not_collected`. `coverage` = found / expected.

### 4.3 Games and schedules
**`data/v1/seasons.json`** [planned]: lists seasons with game counts by phase.

**`data/v1/seasons/{season}/games.json`** [now → `data/games.json`, all seasons in one file; v1 splits it by season]
```json
[{
  "game_id": "nba-phx-sac-2026-12-02", "season": "2026-27", "date": "2026-12-02",
  "tipoff_utc": "2026-12-03T03:00:00Z", "phase": "regular", "away": "phx", "home": "sac",
  "status": "final",
  "counts": { "changes": 4, "initial_listings": 11, "social_first": 0 },
  "market": { "venue": "polymarket", "p_home_last": 0.57, "p_home_last_utc": "2026-12-03T02:58:00Z",
              "listing": "game", "missing": null },
  "context": { "home_rest_days": 1, "away_rest_days": 0, "away_back_to_back": true }
}]
```
- `status`: `scheduled | final`. Postponed games are not in the data.
- `market.listing`: `game` (one market per game) or `dailies` (2023-24 daily bundle).
- `p_home_last` is shown even when price paths are locked. Moves are not.

**`data/v1/tonight.json`** [planned]: games tipping off in the next 36 h, same shape, plus:
- `open_changes`: changes since each team's first report;
- `unconfirmed_social`: claims not yet in an official report;
- `next_report_utc`: the next expected official report time.

**`data/v1/games/{game_id}.json`** [now: price series only; v1 extends it]
```json
{
  "game": { "...": "same object as in games.json" },
  "officials": { "names": ["James Williams", "..."], "knowable_utc": "2026-12-02T14:00:00Z",
                 "timing_basis": "NBA posts crews at 9 a.m. ET on game day (league practice, not observed)" },
  "sportsbook": { "provider": "DraftKings", "p_home_open_novig": 0.55, "p_home_close_novig": 0.57,
                  "spread_home": -1.5, "total": 226.5, "timing_basis": "open and close only, no timestamps" },
  "starters": { "home": ["espn:..."], "away": ["espn:..."], "knowable_utc": null,
                "timing_basis": "from the box score after the game; announcement time unknown" },
  "events": ["<event_id>", "..."],
  "posts": { "clusters": ["<cluster_id>"], "n_posts": 0 }
}
```
- `starters.knowable_utc` is `null` because the announcement time is unknown. **The replay must hide starters until tip-off.**
- Sportsbook lines by season: consensus closing lines 2019-20 to 2022-23; none for 2023-24 and 2024-25 (`source_unavailable`); DraftKings open and close from 2025-26.

**`data/v1/games/{game_id}/prices.json`** [now → `data/games/{game_id}.json`]
```json
{
  "game_id": "nba-min-sac-2024-10-24", "outcome_team": "sac",
  "series": {
    "polymarket": { "resolution": "1min", "source": "trade",
                    "points": [["2024-10-23T04:30:00Z", 0.4425], ["2024-10-23T06:45:00Z", 0.37]] },
    "kalshi": { "missing": { "code": "not_collected" } }
  },
  "window": { "start_utc": "2024-10-22T23:30:00Z", "end_utc": "2024-10-24T23:30:00Z" },
  "missing": null
}
```
- A gap between points means no trades, not a flat price. Draw it as a step, with gaps longer than 30 min drawn dashed or broken.
- v0 downsamples to 5 min; v1 sends 1-minute points for the last 6 h before tip-off and 5-minute points before that.
- Confirmatory-season files hold `"missing": {"code": "locked_until_freeze"}` instead of `series`.

### 4.4 Players and team history
**`data/v1/players/index.json`** [planned]: `[{ "player_id", "name", "current_team", "active": true }]`, for search.

**`data/v1/players/{player_key}.json`** [planned; v0 builds this in the browser from events.json]
```json
{
  "player_id": "espn:1966", "name": "LeBron James",
  "spells": [ { "team": "lal", "valid_from": "2019-10-22", "valid_to": "2026-05-11" },
              { "team": "phi", "valid_from": "2026-10-20", "valid_to": null } ],
  "events": ["<event_id>", "..."],
  "summary": {
    "changes": { "value": 14, "unit": "count" },
    "social_first_share": { "value": null, "ci95": null, "n": 3, "unit": "share", "method": "wilson",
                            "tier": "descriptive", "missing": { "code": "insufficient_data" } }
  }
}
```
- **Spells:** `valid_to: null` means still on the team.
- **How spells are built:** from box-score appearances. A player is placed on a team from his first to his last game there, so time between games (injury, offseason) counts inside the spell.
- **Player history panel:** descriptive only, always with n. Below n = 10, show "too few events", never a rate.

### 4.5 Information events and categories
**`data/v1/categories.json`** [planned]: the taxonomy. Each category has `timing`, which says what kind of time it carries.

| `category` | From | `timing` |
|---|---|---|
| `availability.injury_illness` | report reason "Injury/Illness …" | `report_stamp` |
| `availability.rest` | "Rest" | `report_stamp` |
| `availability.personal` | "Personal Reasons", "Not With Team" | `report_stamp` |
| `availability.protocol` | "Health and Safety Protocols" (2020–22), "Concussion Protocol" | `report_stamp` |
| `availability.reconditioning` | "Return to Competition Reconditioning" | `report_stamp` |
| `roster.assignment` | "G League – On Assignment / Two-Way" (**excluded from tests**) | `report_stamp` |
| `roster.trade_pending` | "Trade Pending" | `report_stamp` |
| `discipline.suspension` | "League Suspension", "Suspension" | `report_stamp` |
| `team.coach_decision` | "Coach's Decision" | `report_stamp` |
| `report.not_submitted` | team report "NOT YET SUBMITTED" | `report_stamp` |
| `context.officials` | ESPN game summary | `rule` (9 a.m. ET) |
| `context.lineup` | ESPN box score | `none` (post-game label only) |
| `context.schedule` | rest days and back-to-backs from the schedule | `known_in_advance` |
| `context.sportsbook_line` | ESPN odds | `open_close_only` |
| `social.claim` | Bluesky, Reddit, Mastodon posts | `observable` |

**`data/v1/seasons/{season}/events/{YYYY-MM}.json`** [now → `data/events.json`, one file; v1 splits it by season and month]
- Why split: a full season is about 15,000 rows, too large for one file.
- An `index.json` per season lists the months and their counts.

```json
[{
  "event_id": "3c380ed86d03e6f8", "game_id": "nba-phx-sac-2026-12-02", "season": "2026-27",
  "team": "phx", "player_id": "espn:4432158", "player": "Jalen Green", "player_matched": true,
  "category": "availability.injury_illness",
  "before": "questionable", "after": "out", "initial_listing": false,
  "reason": "Injury/Illness - Illness",
  "direction": -1,
  "report_stamp_utc": "2026-12-03T01:00:00Z", "published_utc": null,
  "knowable_utc": "2026-12-03T01:00:00Z",
  "minutes_before_tip": 120,
  "eligible_for_tests": { "value": false, "reasons": ["confirmatory season: shown after freeze"] },
  "social": { "first_observable_utc": null, "lead_minutes": null, "n_posts": 0, "n_clusters": 0,
              "missing": { "code": "not_collected" } },
  "reaction": { "missing": { "code": "locked_until_freeze" } }
}]
```
- **`direction`:** −1 if the news should lower the team's price, +1 if it should raise it, 0 if unclear. In v0 this field was `s`.
- **`knowable_utc`:** `published_utc` when captured, else `report_stamp_utc`.
- **v0 → v1 field mapping:**

| v0 | v1 |
|---|---|
| `t_off` | `report_stamp_utc` |
| `initial` | `initial_listing` |
| `locked` | `reaction.missing.code == "locked_until_freeze"` |
| `pre`, `post`, `lp_loss_usd`, `flow_before_report` | `reaction.*` |
| `t_soc`, `soc_*`, `lead_min`, `n_posts`, `n_clusters` | `social.*` |

### 4.6 Source provenance and duplicate reports
**`data/v1/events/{event_id}.json`** [planned]: event detail.
```json
{
  "event": { "...": "ledger row as above" },
  "provenance": [
    { "kind": "official_report", "url": "https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-12-02_08_00PM.pdf",
      "report_stamp_utc": "2026-12-03T01:00:00Z", "published_utc": null, "parser_version": 2,
      "previous_report_utc": "2026-12-03T00:45:00Z", "previous_status": "questionable" },
    { "kind": "social_post", "platform": "bluesky", "url": "https://bsky.app/profile/…/post/…",
      "observable_utc": "2026-12-03T00:41:12Z", "created_utc": "2026-12-03T00:41:09Z",
      "claim": "out", "cluster_id": "c_81f2", "duplicate_of": null, "excerpt": "≤ 280 characters" }
  ],
  "clusters": [
    { "cluster_id": "c_81f2", "claim": "out", "first_observable_utc": "2026-12-03T00:41:12Z",
      "n_posts": 14, "n_near_duplicates": 9, "platforms": ["bluesky", "reddit"],
      "first_post_url": "https://bsky.app/…" }
  ],
  "reaction": { "...": "see 4.7" }
}
```
- **Duplicates:** a near-duplicate (`duplicate_of` set) repeats an earlier post almost word for word (TF-IDF cosine ≥ 0.85 within 30 min).
  - Collapse duplicates under their cluster by default.
  - Count them as "repeats", never as extra sources.
- **Privacy:** no author IDs, handles or full text. Social posts are a link, time, claim and an excerpt of at most 280 characters.
- **Example status:** the social layer is [blocked] (Misimi's collectors). The URLs and times above are illustrative.

### 4.7 Event-level market reactions
Part of the event detail.
```json
"reaction": {
  "venue": "polymarket",
  "window": { "start_utc": "2026-12-02T23:00:00Z", "report_utc": "2026-12-03T01:00:00Z",
              "end_utc": "2026-12-03T01:30:00Z" },
  "knowable_utc": "2026-12-03T01:30:00Z",
  "p_team": { "start": 0.48, "report": 0.44, "end": 0.43 },
  "pre":  { "value": 0.04, "unit": "pts" },
  "post": { "value": 0.01, "unit": "pts" },
  "share_before_report": 0.80,
  "quality": { "trades_pre": 37, "trades_post": 6, "last_trade_age_s_at_report": 240, "stale": false },
  "flow_before_report_usd": { "<$100": -120.5, "$100-1k": -840.0, "$1k-10k": -3100.0, ">$10k": 0.0 },
  "lp_loss_usd": { "value": 410.2, "tier": "exploratory" },
  "missing": null
}
```
**Illustrative values only, not results.**

- **Windows:** `start_utc` = the later of the previous report and report − 2 h; `end_utc` = report + 30 min. These definitions are fixed in `spec/PREREGISTRATION_DRAFT.md`. The frontend must not offer other windows as if they were the tested ones.
- **Missing reasons:**
  - `missing.code` can be `locked_until_freeze`, `no_market`, `no_trades_in_window` or `stale_price`.
  - When `stale` is true, show the values with a stale-price warning.
- **Wallet flow:** aggregated into size buckets only. Never show wallet addresses.

### 4.8 Historical statistics and confidence intervals
**`data/v1/stats/base_rates.json`** [now → `data/base_rates.json`; v1 uses `Estimate` objects]
```json
{
  "tier": "descriptive",
  "by_season": {
    "2026-27": {
      "games": 151, "player_game_listings": 1512,
      "questionable_to_out": { "value": 0.389, "ci95": [0.332, 0.450], "n": 257, "unit": "share",
                               "method": "wilson", "tier": "descriptive",
                               "caveat": "listings treated as independent: CI too narrow" },
      "median_minutes_before_tip_of_last_change": { "value": 60, "ci95": null, "n": 347, "unit": "minutes",
                                                    "method": "median", "tier": "descriptive" }
    }
  }
}
```
These 2026-27 numbers are real: an early-season partial run, official-report layer only, not price-based.

**`data/v1/stats/evidence.json`** [now → `data/evidence.json`; v1 shape below]
```json
{
  "spec": { "sha256": null, "frozen": false, "cutoff": null },
  "tests": [
    { "id": "H1_post", "question": "Does the price move in the implied direction in the 30 min after the report?",
      "tier": "exploratory", "seasons": ["2024-25"],
      "estimate": { "value": null, "ci95": null, "n": 0, "n_eff": null, "unit": "pts",
                    "method": "date-cluster bootstrap, 10,000 draws", "tier": "exploratory",
                    "missing": { "code": "insufficient_data", "detail": "development data still collecting" } },
      "p_one_sided": null, "p_holm": null, "mde": null,
      "equivalence": { "bounds_pts": [-1, 1], "conclusion": null },
      "economic_note": null }
  ],
  "eligibility_funnel": [ { "step": "events_in_seasons", "n": 0 }, { "step": "has_polymarket", "n": 0 } ],
  "sensitivities": { "published_time": "…", "vwap_10min": "…", "game_cluster": "…", "without_earlier_holdout_games": "…" }
}
```
**Display rules:**
- Show `tier` on every card; confirmatory cards show the spec hash.
- Show statistical significance (`p_holm`) and economic size (pts, USD) **separately**. Never let one stand in for the other.
- A null result shows its CI and the equivalence conclusion. It is not hidden.

---

## 5. What the frontend must not do
1. Compute price moves, eligibility, CIs or p-values in the browser. These come from `stats/` only.
2. Show any confirmatory-season reaction before `meta.frozen` is true, including through charts, tooltips or downloads. The data isn't in the files; don't fetch it from Polymarket either.
3. Store or display wallet addresses, author IDs or full post text.
4. Fill gaps: no interpolating prices across missing minutes, no zeros for missing counts.
5. Use the browser's local time zone for game dates.
6. Introduce a database, a server, or a second copy of the pipeline's logic. A new field the UI needs is added to `export.py`, with a schema update and a test.

## 6. Versioning and validation
- **Additive changes** (new optional fields) keep `api_version` 1.x. Renamed or removed fields go to `data/v2/`; v1 keeps being written for one release.
- **[planned]** `data/v1/schema/*.json`: JSON Schemas written by `export.py` from the same definitions, plus a pytest that validates every exported file against them. The TS types are generated from these.
- **v0 paths** (`data/*.json`) are kept until the new frontend ships, then removed.

## 7. Open items owned by the backend
| Item | Blocks | ETA |
|---|---|---|
| `export.py` v1 writer: season/month partitions, `knowable_utc`, `missing` objects, `Estimate` shape | all [planned] endpoints | next |
| `category` field from report reasons (`ledger/`) | 4.5 | next |
| `sources.json` coverage builder (from `collection_windows` and download logs) | 4.2 | after collection finishes |
| Social layer: posts, clusters, duplicates | 4.6 social fields | Misimi's branch |
| Kalshi prices | 4.3 `kalshi` series | Misimi's branch |
| Polymarket 2024-25 and 2025-26 trades | development reactions | collecting now |
