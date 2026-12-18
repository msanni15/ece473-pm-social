# Professor-perspective review (Dec 18, 2026, before the confirmatory run)

**For:** Alicia and Misimi, before the final write-up and demo.
**Reviewing as:** Prof. Viswanath and Niusha would read the project. Each item gives a verdict, why it might be challenged, and what to do or say.

| Question | Verdict | Why a grader could push back | What to do / say |
|---|---|---|---|
| Is the goal immediately clear? | Mostly | "News ledger" and "research lab" can read as two projects. | Open with one sentence: *"When an NBA player's status changes before a game, Courtside shows when each source knew, and whether the prediction-market price had already moved."* Everything else supports that sentence. |
| Connection to tokenized finance? | Good, if stated | A grader may see a sports-news app. | Tie it to the course: adverse selection of liquidity providers (Ch 5), stale quotes and LVR (Ch 6–7), and Polymarket's CLOB with on-chain settlement (Ch 9). The LP-loss and size-bucketed flow panels are the concrete link. Say plainly that the LP-loss numbers are exploratory. |
| Ambitious and creative? | Yes on engineering, moderate on insight | The headline findings may be small. | Engineering: 9 data sources, about 300k parsed report rows, a replay-safe UI, pre-registration with code locks. The insight is *measured smallness*: prices move with official news, but by less than the trading cost. That is a legitimate result if it is presented confidently. |
| Genuine customer problem? | **Weakest point** | No real market maker has used it. | Do not claim adoption. Argue from measured exposure (exploratory LP loss, the share of each move that happens before the report) and from the controlled comparison once it is run. Name who would pay: small Polymarket and Kalshi market makers who cannot afford RotoWire plus engineers. |
| Convincing differentiation? | Partly | PolySays links Polymarket moves to news; RotoWire is faster on news. | Use `docs/COMPETITORS.md`: Courtside differs on NBA pre-game structure, confirmation tracking and transparent statistics, not on speed. Remove any "first" or "only" wording. SmartStake, Lychee and Convicta are unverified: add URLs or drop them. |
| Is the data sufficient for the claims? | H1/H2 yes; H3 unknown | Monitored social covers Bluesky and Reddit (Mastodon dropped: rate-limited, negligible volume) (Arctic Shift search API; removed posts dropped). X is out of reach. | Power for H1/H2 is ample (spec §6). H3 is underpowered unless the social-first share is about 20% or more. Report H3 as inconclusive if so. Never call a non-significant H3 "no effect". |
| Appropriate statistics? | Yes | Graders may ask why one-sided tests, and why date clustering. | Directional hypotheses were registered in advance (one-sided). Events on the same night share market conditions (date-cluster bootstrap). Holm across H1–H3. TOST for nulls. Two-sided reference values are in spec §6. |
| Does the evaluation show product value? | Not yet | Unit tests and SUS scores are not value. | Run the controlled comparison (`eval/user_study/`). Report per-person results, losses included. The technical evaluation shows the data are *right*, not that the tool is *useful*. Keep those two claims apart. |
| Fair baseline? | Conservative for Courtside | Someone could argue the baseline is a strawman. | The manual condition gets the *same* pre-filtered sources with no search noise, which is a best case for manual monitoring. Say this. |
| Limitations stated honestly? | Yes in the docs; check the report | The report could overstate "real-time" and "cross-platform". | Use the README and DEVLOG wording. The daily workflow is inactive. "Cross-platform" means Bluesky + Mastodon + official + two markets. |
| Can Alicia and Misimi explain every decision? | Risk | Many decisions were made quickly. | Before the demo, each person explains the following without notes: why 2023-24 is excluded; what "social-first" means; why confirmatory prices are hidden; what n_eff is; why the 202-game holdout is untouched; how repeats are grouped (Misimi's TF-IDF ≥ 0.85 within 30 min; claim clusters within 6 h). |
| Substantial engineering? | Yes | Graders may not see it. | Show the architecture diagram, test count, privacy gate, replay-leak check and the box-score validation: 2 of 1,330 "out" players logged minutes in 2024-25. |

## Things that would lose points if left as they are
1. **The confirmatory run has not happened.** It needs your go-ahead to freeze the spec, plus complete 2025-26 data: the official reports are still downloading, and 5 Bluesky months must be downloaded by hand. Without it, every result is exploratory and must be labelled so.
2. **No user sessions yet.** The comparison kit is ready but needs 2024-25 social data to choose eligible days.
3. **Unverified competitor names** (SmartStake, Lychee, Convicta).
4. **Deployment:** the app runs locally. Publishing (Vercel) needs your approval, because it makes the exported data public.
