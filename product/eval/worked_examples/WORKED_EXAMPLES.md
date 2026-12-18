# Worked examples: hand verification of two event timelines

**Purpose.** For two events, the app's numbers are checked line by line against the original sources: the NBA PDF, the post and Polymarket. This was the TA's point that end-to-end numbers should be verifiable by hand. Development season 2024-25 only.

**How the events were chosen.** Candidates had to meet all of these conditions:
- 2024-25;
- an injury/illness change from questionable to out;
- first seen on monitored social;
- price not stale;
- at least 2 posts;
- the only official change for that game between 60 min before and 30 min after the report.

Of the 50 events that qualified, the two with the largest absolute price move (pre + post) were picked, so that the timing is easy to see on the chart. A first draft used two other events. Both shared their report with another change in the same game, so they were replaced before any checking was done.

**How to check.** Open each source, write what *you* see in the "Checked value" column, and mark ✓ or ✗. Do not copy the app's value. Times are UTC. ET = UTC − 4 h for Example A (daylight time) and UTC − 5 h for Example B (standard time).

- The NBA PDF shows the report time in ET at the top of the page.
- A Bluesky post shows its time when you hover over the timestamp.
- Polymarket: open the game's market, check the price history around the listed times, or use `product/collectors/market` with the trades API.

---

## Example A: Giannis Antetokounmpo (MIL) at DEN, 2025-03-26 (checker: Alicia)

| Item | App value | Checked value | ✓/✗ |
|---|---|---|---|
| Official report PDF | https://ak-static.cms.nba.com/referee/injury/Injury-Report_2025-03-26_12PM.pdf | | |
| Report time (stamp) | 2025-03-26 16:30 UTC (12:30 PM ET) | | |
| Status in this report | Out (Injury/Illness: left foot sprain) | | |
| Status in the previous report | Questionable | | |
| Tip-off | 2025-03-27 01:00 UTC (9:00 PM ET), 510 min after the report | | |
| Earliest monitored post | https://bsky.app/profile/did:plc:6jpqgc6d4tplxcioxuh7khmr/post/3llc6grmuws2t | | |
| Post time | 2025-03-26 16:12:10 UTC (12:12 PM ET) | | |
| What the post claims | "Giannis Antetokounmpo has been ruled OUT for tonight's game in Denver with a left foot sprain." → out | | |
| Lead of the post over the report | 17.8 min | | |
| Posts in the cluster | 2 | | |
| MIL win price 60 min before the report (15:30 UTC) | 0.33 | | |
| MIL win price at the report (16:30 UTC) | 0.25 | | |
| MIL win price 30 min after (17:00 UTC) | 0.24 | | |
| Share of the move before the report | 89% | | |

## Example B: Zion Williamson (NOP) at ORL, 2024-11-08 (checker: Misimi)

| Item | App value | Checked value | ✓/✗ |
|---|---|---|---|
| Official report PDF | https://ak-static.cms.nba.com/referee/injury/Injury-Report_2024-11-08_06PM.pdf | | |
| Report time (stamp) | 2024-11-08 23:30 UTC (6:30 PM ET) | | |
| Status in this report | Out (Injury/Illness: left hamstring tightness) | | |
| Status in the previous report | Questionable | | |
| Tip-off | 2024-11-09 00:00 UTC (7:00 PM ET), 30 min after the report | | |
| Earliest monitored post | https://bsky.app/profile/did:plc:sa73fbx3vxzh2fw5pu5wmief/post/3lahttmhtwf2v | | |
| Post time | 2024-11-08 22:41:20 UTC (5:41 PM ET) | | |
| What the post claims | "New Orleans Pelicans Zion Williamson (left hamstring tightness) is out tonight against the Orlando Magic." (relaying Chris Haynes) → out | | |
| Lead of the post over the report | 48.7 min | | |
| Posts in the cluster | 2 | | |
| NOP win price 60 min before the report (22:30 UTC) | 0.32 | | |
| NOP win price at the report (23:30 UTC) | 0.29 | | |
| NOP win price 30 min after (00:00 UTC) | 0.25 | | |
| Share of the move before the report | 43% | | |

---

**Notes on definitions.** These are the definitions to check against.

- Report time is the time stamped on the PDF. The app also records when the PDF was first downloadable. Here that was within 7 s of the stamp.
- Price at a time is the last Polymarket trade before that minute ended. Legacy minute bars are stamped at the start of the minute and shifted by +1 min.
- "Share before the report" is |pre| / (|pre| + |post|), using absolute price moves.

**Result.** For each example, record the number of ✗ and explain each one. Any ✗ goes in the report as found, even if it is fixed afterwards.
