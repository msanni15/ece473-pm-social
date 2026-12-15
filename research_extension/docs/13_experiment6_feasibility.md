# Experiment 6: cross-market feasibility (political vs cultural markets)

> **Status update (Dec 15, 2026):**
> - The 202 NBA test games have since been evaluated **once**, for the pre-specified hypotheses, under `config/final_holdout_spec_APPROVED.json` (`docs/15_final_holdout_results.md`).
> - Statements below about the test games, and paths to review files, describe the state when this document was written. The current human-validation package is `review/human_validation/`.
> - The master summary is `MASTER_RESEARCH_SUMMARY.md`.

**Status: feasibility only.** No predictive performance of any political or cultural market was evaluated.
- **Selection criteria:** frozen *before* any market was listed (`register/exp6_candidate_criteria.json`, SHA-256 `0dad85ed…`).
- **Code:** `code/exp6_feasibility.py`.
- **Outputs:** `results/exp6_feasibility/`.

**Research question:** does the incremental predictive value of social media depend on the market's information structure?

**Hypothesis:** social media adds more where information is dispersed, unstandardised and not immediately observable, unlike live NBA games, where ESPN's play-by-play and the score are public within seconds.

## 1. What exists (Polymarket, resolved Oct 1 – Dec 13, 2026)
| | Political | Cultural |
|---|---:|---:|
| Closed events / markets found (Gamma tags) | 2,347 / 31,438 | 625 / 7,781 |
| Markets with ≥ $500k volume (C4) | 303 | 7 |
| **Eligible on all criteria C1–C6** | **232 markets in 75 events ($969M)** | **5 markets ($5.8M)**, one of which (WNBA Rookie of the Year) is really sports |
| Cultural markets with ≥ $100k volume (for reference) | — | 220, mostly tweet-count, box-office and chart markets |

**Eligible political events, by type** (approximate keyword grouping):
| Type | Events | Markets | Volume |
|---|---:|---:|---:|
| US midterms (Senate, governor, House/Senate control, state measures) | ~41 | 99 | $355M |
| International elections (Brazil, Israel, Serbia, Bulgaria, Spain, …) | ~21 | 108 | $509M |
| Appointments (Fed Chair, Defense Secretary) | 2 | 10 | $66M |
| Other (geopolitics, policy deadlines) | 11 | 15 | $39M |

## 2. Data availability (probes of the top 5 eligible markets per category)
| Requirement | Political | Cultural |
|---|---|---|
| **Polymarket trades** (data-api v2) | Available. 8–166 trades per hour near resolution. Full histories can be paged (large markets need hundreds of pages). | Available but thin: **0.1–8 trades per hour** |
| **Polymarket prices** (data-api v2) | 300-second and 3,600-second buckets go back at least 12–26 days. **Each request spans at most 15 days**, so longer periods need chunking. Trade reconstruction remains primary, as for NBA. | Same API; some markets return no 5-minute points |
| **Bluesky posts** (sampled 18:00 UTC hours, 14 / 3 / 0 days before resolution) | Substantial: "Flávio Bolsonaro" ~100–130 per hour (saturates a page; needs window splitting); "Democratic Party" 35–93; "Benjamin Netanyahu" 7–48 | Essentially **zero** for nominee or contestant names. Only the generic term "GTA" is active, and its precision is poor. |
| **Other social platforms** | Reddit (r/politics, state and country subreddits) needs free OAuth credentials; X historical search is paid; Mastodon is too sparse | Same; little discussion |
| **Resolution criteria** | Explicit (certified results, official announcements) | Explicit (show finale, official release), but these are one-off events |
| **Independently timestamped controls** | **GDELT raw 15-minute news files are available** (HTTP 200; the project already has a collector). The GDELT search API was rate-limited (HTTP 429) when tested. Scheduled events (debates, poll-closing times, the election-night calendar) are public. Polls are publicly dated but not timestamped, and there's no free polling API. AP race-call times need the paid AP API, so news-based proxies would be used. | Few scheduled announcements (finales, release dates). News volume is low. |

## 3. Recommendation: political markets; specifically the 2026 US midterm state races
**Cultural markets are not feasible** for a comparable experiment:
- only 4 genuinely cultural markets meet the liquidity rule;
- they trade less than 8 times per hour;
- Bluesky has almost no posts about their subjects;
- the main awards markets (Golden Globes, Oscars) resolve after Dec 13.

**Recommended candidate set** (fits the frozen criteria; to be confirmed in a pre-registered collection design):
- **US Senate races:** 14 eligible events, two-candidate markets. Examples:
  - Texas: Talarico vs Paxton, $21.8M
  - Michigan: El-Sayed vs Rogers, $13.7M
  - Alaska: Peltola vs Sullivan, $10.1M
  - also Mississippi, Maine, Nebraska, Ohio, South Carolina, Kansas, Iowa, Florida, Minnesota, New Hampshire and Montana
- **Governor races:** about 11 eligible, e.g. Texas, Florida, Ohio, Nevada, Wisconsin and California (California is multi-candidate).
- **National control markets** (House, Senate, balance of power): only 3 events, so context rather than sample.

**Why this set:**
- the same resolution night and market structure (binary, two named candidates);
- distinctive search terms (candidate names plus a race term such as "Texas Senate");
- heavy US-politics activity on Bluesky;
- scheduled information events (debates, poll closings, results);
- a GDELT news control;
- dispersed, unstandardised information before election night: polls, ads, local news.

**International elections** (Brazil, Israel and others) are a possible second set. They bring language and query-design complications (Portuguese, Hebrew) and different time zones.

## 4. Proposed design, for review (not started)
| Element | NBA (benchmark) | Political (Experiment 6) |
|---|---|---|
| Unit | Game-minute | Race-hour (14 days before election day) + race 5-minute bins on election night |
| Target | Next change in log-odds of the market price | Same, at 1-hour (and election-night 5- and 15-minute) horizons |
| Baseline | M2 = market + game state | Market history + scheduled-event and news controls (GDELT 15-minute counts; debate and poll-closing dummies; time to election) |
| Social features | The same groups as Experiments 1–5 (content, novelty, credibility, timing) | The same definitions, with candidate and race queries |
| Independent units | 351 games, 202 test | ~25 race events, highly correlated through the national swing and sharing one election date |

**Power is the binding constraint.**
- With about 25 correlated races sharing one resolution date, the effective sample is small, so intervals will be several times wider than for NBA.
- The comparison will be descriptive: does the point estimate of social media's incremental value differ by market type?
- It will not be a powered test of a difference.
- Any cross-market difference also mixes horizon, liquidity and data coverage, and must be reported that way.

## 5. Collection effort and pipeline changes
| Component | Change needed | Estimated effort |
|---|---|---|
| Market discovery and eligibility | Pre-register the race list (from `eligible_political_markets.csv`) and one market per race. Map tokens Yes/No → candidate instead of team names. | Small (code ready to adapt) |
| Trades → minute/hour prices | `collect_expanded.market_minutes_trades_only` works unchanged once token mapping is generic | ~25 markets × 40–200 pages ≈ 2–4k requests (about 30 minutes) |
| v2 reference prices | Chunk into ≤ 15-day requests | ~75 requests |
| Bluesky | Generic query lists per race (pre-registered: candidate names and race name) plus a race-specific relevance rule and human validation | ~25 races × 3 queries × 336 hours ≈ 25k windows plus splits, about 1.5–3 hours of collection |
| GDELT news control | Existing `src/pmsocial/gdelt.py`. Raw GKG files for 14 days are about 1,300 files and several GB; or the search API once not rate-limited (about 75 calls). | 2–6 hours (download-bound) |
| Game-state replacement | Event calendar: debates and poll closings (manual, from public schedules) | 1–2 hours of manual work |

**Total:** about 1–1.5 days of collection and engineering, plus a human relevance check.

**Verdict for Dec 15:** a **feasibility result and a pre-registered design can go in the paper.** An executed, validated pilot cannot be done responsibly by Dec 15. If attempted, it must be labelled exploratory.
