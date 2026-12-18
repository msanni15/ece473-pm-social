# Facilitator script: what to say and what to ask

Read this aloud during each session. `STUDY_GUIDE.md` has the reasons behind each step. A session takes about 45 minutes.
The kit is in `$COURTSIDE_DATA/eval/user_study/` (private). It has the task sheets, the manual-condition packets, the answer keys and `counterbalance.csv`.

## Before the first session (once)
- [ ] **Hand-check the key.** Each of you checks the 24 rows of `key_hand_check.csv` alone (columns checker_1, checker_2). T1 has already been checked automatically: 33 of 33 rows agree with the PDFs.
- [x] **The two T4 rows flagged AMBIGUOUS** (Spencer Jones and Josh Richardson, Oct 26) are **dropped from scoring**. Both authors decided this on Dec 18, before any session, and `score_study.py` applies it. Still ask T4 on Oct 26 so sessions stay the same. Oct 26 has no T4 score, so participants who get Oct 26 have no paired T4 difference. Report T4 with its smaller n.
- [ ] Don't open `answer_key_*.json` until every session is entered.
- [ ] Open the built app (`product/app/dist`) in a browser. For each packet, have the PDFs and the posts open in tabs, plus a stopwatch and a copy of `results_template.csv`.

## Before each session (2 min)
- Give the participant the next ID (P1, P2, …). Their row in `counterbalance.csv` sets which tool comes first and which day goes with each tool.
- Write down their background: follows the NBA (y/n), has traded on a prediction market (y/n). Don't record names.

## 1. Consent (2 min). Say:
> "Thanks for helping. We're testing a research tool that tracks NBA injury news and prediction-market prices before games. You'll answer the same four short questions about two past game days: once with our tool and once with ordinary sources. Then we'll ask your opinion. We don't record you or store your name, and you can stop at any time. Is that OK?"

Continue only after a clear yes.

## 2. Practice (5 min, not scored)
Use the Raptors game of Dec 5, 2024 (`#/game/nba-okc-tor-2024-12-05`).
- **Courtside:** show the game page, the timeline, an event's detail page and the price chart. Show where the official report time and the first social post appear.
- **Manual:** show a few rows of a packet, one PDF, one post and one chart screenshot.

Say:
> "In both parts I control the clock: you can only see what was public by that time. There are no trick questions. If you can't find something, say so and move on."

## 3. Condition 1 (15 min) and 4. Condition 2 (15 min)
- **Courtside:** set **Replay as of** to tip-off for the game.
- **Manual:** give only the packet rows with `public_utc` at or before tip-off.

Hand over the task sheet for that day. For **each game**, read each question, start the stopwatch, and record the start and finish clock times.

| # | Ask exactly this | Write down |
|---|---|---|
| T1 | "List every player on either team whose injury-report status changed in the 3 hours before tip-off. For each, give the old and new status." | `Name:old>new; …` |
| T2 | "For **[player on sheet]**: when did the news first become public, and on which source? When did the official report show it?" | `HH:MM UTC\|source\|HH:MM UTC` (first public \| source \| official report) |
| T3 | "How many *distinct* pieces of news about **[player]** were posted on social media? Count repeats of the same news once." | a number |
| T4 | "For **[player]**: did the Polymarket price move mostly *before* or mostly *after* the official report?" | `before` / `after` |

After each answer ask: **"How confident are you, 1 to 5?"** and record it in the `confidence` column.

Don't help with answers. If they ask what a word means, you may explain it. Don't hint at where to look.

Tip-off times on the sheets are in UTC; tell them the ET time if they ask (ET = UTC − 5 h in Nov to Feb).

## 5. Questionnaire (5 min). Hand over or read aloud
**About Courtside only.** "Rate each from 1, strongly disagree, to 5, strongly agree":
1. I think that I would like to use this system frequently.
2. I found the system unnecessarily complex.
3. I thought the system was easy to use.
4. I think that I would need the support of a technical person to be able to use this system.
5. I found the various functions in this system were well integrated.
6. I thought there was too much inconsistency in this system.
7. I would imagine that most people would learn to use this system very quickly.
8. I found the system very cumbersome to use.
9. I felt very confident using the system.
10. I needed to learn a lot of things before I could get going with this system.

**Usefulness (1 to 7):** "Compared with the sources alone, Courtside made it easier to know what had changed and when."

## 6. Interview (5 min). Ask all four; write down key phrases only
1. "What did you look at first in each part, and why?"
2. "Was there anything you didn't trust in Courtside? What would you need to see to trust it?"
3. "Would you use this before a game you were trading or betting on? What's missing?"
4. "In the manual part, which was harder: finding the news, or telling repeats from new news?"

End with: "Thank you, that's everything."

## After each session
- Enter the answers in `results.csv` the same day, one row per participant, condition, game and task.
- The other researcher checks the entries.
- Once every session is entered: `python product/eval/user_study/score_study.py`.
- With fewer than 8 participants, report a **pilot**: medians and each person's paired difference, no tests.
