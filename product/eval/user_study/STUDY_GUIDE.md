# Courtside vs manual monitoring: controlled comparison

**Who runs it:** Alicia and Misimi. **Status:** materials only. No session has been run, and nothing in this folder is a result.
This supersedes the detection-only design in `../USER_STUDY_PROTOCOL.md`; its consent and data rules still apply.

## 1. What we compare
- **Manual condition (the existing workflow):** the official NBA injury-report PDFs, the same Bluesky and Mastodon posts, and Polymarket price charts.
  - These come as a time-ordered packet (`baseline_packet_<day>.csv`).
  - Each item has a link, and the price charts are screenshots cut at each clock step.
- **Courtside condition:** the app in replay mode, set to the same clock.
- **Fair comparison:** both conditions contain exactly the same information. Only the tool differs.
  - Both conditions include the same monitored social platforms: Bluesky, Mastodon and Reddit (spec §4a). The packet is built from every monitored post in the export, so Reddit posts appear in it once Reddit is imported. **Build the kit only after Reddit 2024-25 is imported**, or the two conditions would differ from the spec's platform list.
  - Neither condition includes X/Twitter or TV, because Courtside does not monitor them.
  - The manual condition is therefore a *best case* for manual monitoring: no searching, and no noise from unrelated posts.
  - Say this in the report. It makes the comparison conservative for Courtside.

## 2. Recruitment message
> Hi! We're two Princeton ECE 473 students testing a research tool for following NBA injury news and prediction-market prices before games. The session takes about 45 minutes, on Zoom or in person.
>
> You'll answer short questions about two past game days, once with our tool and once with ordinary sources. Then we'll ask for your opinion. There's no right background, but it helps if you follow the NBA or prediction markets.
>
> We don't record you or store your name. You can stop at any time. Interested? Reply with a time that works.

Recruit at least 8 people so a paired test is possible; fewer is reported as a pilot. Record each person's background on the sheet: follows the NBA (y/n), has traded on a prediction market (y/n).

## 3. Materials (generated, fixed before the first session)
```
python product/app/export_v1.py
python product/eval/user_study/make_study_kit.py --season 2024-25 --days 4
```
- **Output:** `$COURTSIDE_DATA/eval/user_study/` contains `days.csv`, `tasks_<day>.md`, `answer_key_<day>.json`, `baseline_packet_<day>.csv` and `counterbalance.csv`.
- **How games are chosen:** each day pairs two games that each have:
  - at least 2 status changes in the 3 h before tip-off;
  - at least one report cluster on monitored social platforms;
  - an unlocked price reaction.
- **Days come only from the development season.** Confirmatory-season prices stay hidden until the pre-registered test has run. If 2024-25 social data are not imported yet, the script refuses. Wait for Misimi's 2024-25 upload rather than switching seasons.
- **Answer keys come from the ledger,** never from a person's judgement. Do not open them until all sessions are entered.

## 4. Session protocol (about 45 min)
1. **Consent (2 min).** Read the recruitment text. Get verbal consent. Assign the next ID (P1, P2, …).
2. **Training (5 min).** Run one practice game, not used in scoring, in each condition.
3. **Condition 1 (15 min).** Follow `counterbalance.csv`: half of the participants start with Courtside, half with manual monitoring.
   - Each participant sees a different day in each condition.
   - The facilitator sets the clock to tip-off. In the manual condition, reveal only packet rows with `public_utc` ≤ the clock.
   - The participant answers T1–T4 for both games. Record the start and finish clock time for each task.
4. **Condition 2 (15 min).** The other tool, with the other day.
5. **Questionnaire (5 min)** and **interview (5 min).** See section 6.
6. **Data entry.** Enter the answers in `results.csv` the same day. Format: `results_template.csv` (its EXAMPLE rows are format only). The second researcher checks them.

## 5. Tasks and how they are scored
| Task | Question (same wording in both conditions) | Score | What it tests |
|---|---|---|---|
| T1 Retrieval | Every player whose status changed in the 3 h before tip, with the old → new status | F1 against the ledger | finding relevant information |
| T2 Timeline | When did player X's news first become public, and where? | absolute error (min); source right (y/n) | reconstructing the timeline |
| T3 Repeats | How many *distinct* news items about player Y were posted? | absolute error | recognising repeated announcements |
| T4 Market timing | Did the price move mostly before or after the official report? | correct (y/n) | interpreting market timing |

Time per task = finished − started, in minutes on the facilitator's stopwatch.

Run `python product/eval/user_study/score_study.py` to score. It reports per-person values and paired differences (Courtside − manual).

## 6. Questionnaire (after both conditions)
**System Usability Scale for Courtside** (1 = strongly disagree … 5 = strongly agree):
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

**Perceived usefulness** (1–7): "Compared with the sources alone, Courtside made it easier to know what had changed and when."

**Interview (open-ended, write down key phrases only):**
- What did you look at first in each condition, and why?
- Was there anything you didn't trust in Courtside? What would you need to see?
- Would you use this before a game you were trading or betting on? What is missing?
- Which was harder in the manual condition: finding the news, or telling repeats from new news?

## 7. Analysis and honest reporting
- **Report every participant's paired difference for each task,** not only averages.
- **n < 8:** call it a pilot, give medians and individual values, and run no test.
- **n ≥ 8:** run a Wilcoxon signed-rank test for each measure and Holm-adjust across the four tasks plus time.
- **Report losses as well as wins.** If manual monitoring is as fast or as accurate on a task, say so.
- **State the limits:**
  - participants are stand-ins, not professional market makers;
  - the days are historical replays;
  - the manual packet is pre-filtered (section 1).
- **Satisfaction is not usefulness.** A high SUS score is not evidence that traders would make or save money.
