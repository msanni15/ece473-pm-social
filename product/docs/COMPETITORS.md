# Competitive landscape and differentiation (checked Dec 18, 2026)

**How this was checked:** public web pages and press releases only. We did not sign up for paid tiers, so paid features are described as the vendors describe them. Nothing here says Courtside is the only tool with a feature. We claim only what the implemented product demonstrably does.

## Products reviewed
| Product | What it is (per its own pages) | Where it is stronger than Courtside | Overlap with Courtside |
|---|---|---|---|
| **RotoWire** | Paid fantasy and betting news service. Real-time NBA injury report, lineups and player news, written by staff. Says it tracks lineup, rotation and health updates in real time. [1][2] | Breadth and speed of news (staff watch X, beat reporters and team pressers); expected lineups; editorial context; mature mobile alerts and community | Injury-status timeline |
| **Unabated** | Paid sports-betting tools: player-prop projections, "conditional projections" for each scenario of which questionable players sit, and bet simulation with expected value. [3][4] | Translates injury news into *prices*: projections, EV and sportsbook comparison. That is a direct trading decision, which Courtside does not make | Injury scenarios before games |
| **PolySays** | Independent site, launched Jul 31, 2026: monitors public Polymarket data, flags notable moves and groups them into timelines linked to reporting, using automated analysis, AI and editorial review. [5] | Covers all Polymarket categories; editorial explanations; live product | **Closest concept:** links a price move to the news behind it |
| **SmartStake** | **Not verified.** No public page found by search. | – | – |
| **Lychee** | **Not verified.** No public page found by search. | – | – |
| **Convicta** | **Not verified.** No public page found by search. | – | – |

**Action for Alicia and Misimi:** add the URLs you had in mind for SmartStake, Lychee and Convicta. Until then the report should not describe them.

Other tools found while searching:
- **Cross-venue odds and whale aggregators:** e.g. Oddpool, Polymarket Analytics, Dune dashboards. [6][7]
- **Sports Insights' "Labs NBA Insiders"** injury tool. [8]

## Claimed differentiation vs what the product shows
| Claim | Evidence in the implemented product | Honest qualifier |
|---|---|---|
| Pre-game NBA specialisation | Every screen is per game before tip-off. The ledger is built from all NBA injury-report PDFs (15-min cadence from Dec 2025). | RotoWire is also NBA-specific and faster on news. |
| Structured information-event reconstruction | Each official change becomes a row with report stamp, upload time, previous report, category and reason (`official_events`, parser v3). The timeline shows the first monitored social report, the official report and the price. | Covers official status changes only. Lineups, minutes limits and coach quotes are not structured. |
| Cross-source novelty and confirmation tracking | Misimi's TF-IDF repeat grouping and claim clusters. Each cluster is labelled confirmed later, repeats official news, contradicted or unconfirmed against the official record. | Only Bluesky and Mastodon are monitored. X and Reddit, where most news breaks first, are not. |
| Historical market-reaction analysis | Per-event pre/post moves with trade counts, staleness and size-bucketed flow. Distributions by category. Pre-registered tests with date-clustered CIs. | Polymarket NBA game markets exist only from 2023-24 (usable from 2024-25). Reactions are economically small (below about a 1.7-pt spread in development). |
| Transparent statistical evidence | Research Lab shows n, n_eff, CI, Holm p, MDE and tier on every number, and separates exploratory from confirmatory. Replay mode hides later information. | Confirmatory results are pending the freeze and run. Nothing confirmatory can be claimed yet. |

## Trade-offs to state in the report
- **Courtside is a research and monitoring tool, not a faster news wire.** On speed of first reports, RotoWire-style services with human editors watching X will usually win.
- **Courtside does not price the news.** Unabated-style projections answer "what should the line be?". Courtside answers "what was known when, and did the market already move?".
- **PolySays links moves to news across all markets.** Courtside differs by being NBA pre-game specific, by its structured official-report diff and by its statistical evidence. Its coverage is narrower.

## Sources
[1] https://www.rotowire.com/basketball/article/countdown-tip-off-nba-lineup-alert-timeline-97501
[2] https://apps.rotowire.com/basketball/injury-report.php
[3] https://sbcamericas.com/2024/10/21/nba-season-unabated-sports-platform/
[4] https://dknetwork.draftkings.com/2024/10/31/bradley-beal-injury-update-unabated-nba-conditional-projections/
[5] https://pr.newberggraphic.com/article/PolySays-Launches-Independent-News-Platform-to-Explain-Prediction-Market-Moves/6a6d1a8d0b3f8c6777521ab9
[6] https://www.quicknode.com/builders-guide/best/top-10-prediction-market-analytics-tools
[7] https://defiprime.com/definitive-guide-to-the-polymarket-ecosystem
[8] https://www.actionnetwork.com/nba/labs-nba-insiders-betting-tool-tutorial
