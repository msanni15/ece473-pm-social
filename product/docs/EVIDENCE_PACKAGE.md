# Evidence package for the final paper

**For:** Alicia and Misimi, who write the paper. This is an index of verified evidence and research notes, not paper text.
**Locations:** files under `results/` are in `$COURTSIDE_DATA/results/` (private). Regenerate them with the commands in the README.
**Labels:** every number is labelled *descriptive*, *exploratory* (2024-25 development) or *confirmatory* (not run yet).

## 1. Introduction and motivation
| Evidence | Where | Note |
|---|---|---|
| What the earlier study found (in-game question, previously evaluated games) | `research_extension/docs/15_final_holdout_results.md`; `research_extension/docs/historical/HISTORICAL_REPLICATION_RESULTS.md` | Social features did not improve in-game forecasts. The one rv5 result did not replicate (+0.03% [−0.02, +0.09], p = 0.53, 1,972 games). |
| Course link (adverse selection, stale quotes, the CLOB) | `docs/PROFESSOR_REVIEW.md` row 2; exploratory LP-loss panel in the app | The LP loss is exploratory. |
| Competitors and the gap | `docs/COMPETITORS.md` | Three named competitors are unverified. Do not describe them without sources. |

## 2. Product design and methodology
**Data collection and processing flowchart**
```mermaid
flowchart LR
  subgraph Sources
    PDF[NBA injury-report PDFs<br/>hourly → 15-min]:::off
    ESPN[ESPN schedule, rosters,<br/>box scores]:::ref
    BSKY[Bluesky search]:::soc
    MAST[Mastodon search, supplementary only]:::soc
    PM[Polymarket trades<br/>v2 API]:::mkt
    KX[Kalshi 1-min candles]:::mkt
  end
  PDF --> P[parser v3<br/>positional]
  P --> OE[official_events<br/>status diff + category]
  ESPN --> REF[games, players,<br/>spells, minutes]
  REF --> OE
  BSKY & MAST --> M[Misimi: match → claims<br/>→ TF-IDF repeats → clusters]
  REF --> M
  M --> SP[social_posts +<br/>collection_windows]
  PM --> MP[market_prices + trades]
  KX --> MP
  OE & SP & MP --> J[social_join + event_moves<br/>pre-registered windows]
  J --> A[run_analysis<br/>freeze lock]
  J --> X[export_v1<br/>freeze + privacy locks]
  X --> W[web app<br/>4 modules + replay]
  classDef off fill:#eee,stroke:#1b1a17; classDef soc fill:#e6ebff,stroke:#3b5bdb;
  classDef mkt fill:#fbe4d8,stroke:#c4511f; classDef ref fill:#f4f1e8,stroke:#999;
```

**System architecture**
```mermaid
flowchart TB
  C[Collectors: Python, resumable,<br/>polite rate limits] --> D[(data_private: CSV.gz shards<br/>+ SHA256 manifest)]
  Mi[Misimi's laptop: social + Kalshi] -->|Drive + SHA256SUMS| I[import_shared: checksum,<br/>contract, integrity] --> D
  D --> L[ledger + stats<br/>contract-validated]
  L --> E[export_v1 → static JSON API<br/>data/v1]
  E --> B[build_site: privacy gate] --> S[static host<br/>no server, no database]
  S --> U[Browser: Game Center · Game Intelligence ·<br/>Information Feed · Research Lab]
```

| Design choice | Where it is justified |
|---|---|
| Pre-registered windows, one-sided tests, Holm, date clustering, TOST | `spec/PREREGISTRATION_DRAFT.md` §4–5 |
| Power: corrected numbers, one- vs two-sided; H3 recompute rule | `spec/PREREGISTRATION_DRAFT.md` §6 |
| Development and confirmatory split; 2023-24 excluded | spec §2; `results/DATA_QUALITY_REPORT.md` §3 |
| "Social-first" = first on *monitored* platforms | spec §4 |
| Kalshi is market data, not social | spec §4a |
| Reddit sources: Arctic Shift search API, no bulk dumps (disclose the method) | spec §4a, §9 |
| No-server static architecture | `docs/FRONTEND_INTEGRATION.md` §1 |

## 3. Evaluation and results
| Evidence | Where | Status |
|---|---|---|
| Coverage by season, source and category; reference games vs usable games | `results/DATA_QUALITY_REPORT.md`, `data_report.json` | Done. Rerun after the downloads finish. |
| Technical evaluation against independent references | `results/TECHNICAL_EVAL.md` | Done (see the headline numbers below). |
| Exploratory H1/H2 (2024-25) | `results/development/summary.json`; app Research Lab | Done. Label *exploratory*. |
| H3 power from 2024-25 social-first share | `stats/power.py` | **Waiting** for Misimi's 2024-25 Bluesky. |
| Confirmatory H1–H3 | `run_analysis.py --role confirmatory` | **Not run.** Needs the freeze (Alicia) and complete 2025-26 data. |
| Product screenshots (3 screen sizes) | `results/screenshots/` (from `tests/browser_check.py`) | After the export. |
| Real-browser checks: errors, overflow, replay leak, load time | `results/screenshots/browser_check.json` | After the export. |
| Controlled comparison vs manual monitoring | `eval/user_study/` | **Kit ready. No sessions run.** |
| Ablations (repeat grouping, provenance, sources, timeline) | `eval/ablations.py` | Partial. Rerun with social data. |

**Technical evaluation headlines** (`results/TECHNICAL_EVAL.md`, Dec 18 run, before 2025-26 reports finished):
- **Final pre-tip status "out" vs box-score minutes:** 2 of 1,330 played in 2024-25 (0.15%, 95% CI 0.04–0.55%); 1 of 111 in 2026-27.
  - "Available" players played 87% / 84% of the time. The rest are coach's decisions or DNPs.
- **Player matching:** 99.80% of 2024-25 report rows; 100% of 2026-27.
- **Report stamp vs server upload:** median 4 s, maximum 1 min (n = 1,744 reports). The stamp is effectively the public time.
- **Polymarket mapping:** 1,952 games mapped, all with both team tokens. The other 1,103 had no market listed ("no event").
- **Reason classification:** 1.5% of non-empty reasons unclassified. 332 of those 338 are a literal "-" (no reason given).

## 4. Discussion and conclusion: notes, not text
- **Statistical vs economic significance (development).** Post-report move +0.42 pts [0.30, 0.55]; pre-report move +0.62 pts [0.48, 0.80]. Both are clearly above zero and both are below the ~1.7-pt typical spread.
- **Limitations to state:**
  - monitored-social scope (no X, no Reddit);
  - Polymarket coverage only from 2024-25;
  - stand-in users;
  - historical replays;
  - the inactive daily workflow;
  - confirmatory results pending.
- **Future work:**
  - Reddit for Researchers application;
  - live daily refresh;
  - lineup and minutes-restriction events;
  - order-book (not trade) prices;
  - cross-venue lead and lag.
