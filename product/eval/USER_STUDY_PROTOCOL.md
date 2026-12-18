# Stand-in-user workflow study: protocol

**Status:** protocol only. **No sessions have been run, and none may be reported until they actually happen.** Participants are stand-ins (classmates or friends who follow the NBA or prediction markets), not NBA market makers. Every write-up must say so.

## Question
For a past game day replayed in time order, does Courtside help someone find player-availability news sooner and more completely than the usual free workflow?

## Design
- **Within-subject, two conditions, two different replay days per person** (counterbalanced, so no one sees the same day twice).
  - **Baseline:** a time-ordered packet of the same NBA injury-report PDFs, Bluesky, Mastodon and Reddit posts and Polymarket price screenshots that Courtside shows (see `user_study/STUDY_GUIDE.md`, which supersedes this file's details where they differ).
  - **Courtside:** the app in replay mode, set to the same clock.
- **Days:** drawn from the **development season (2024-25)**, seed 473. Each day has at least 3 rotation-player change events. The days are listed in `eval/user_study_days.csv` before any session.
- **Task (20 minutes per condition):** the facilitator advances a replay clock across a 3-hour window before the first tipoff. Every 10 minutes the participant writes down which players' availability has changed and how sure they are. In the baseline, they can only use sources as they stood at the replay time.
  - This is enforced by giving them only reports and posts timestamped before the clock. The facilitator prepares these from our data; the live web is not used.
- **Ground truth:** the official-report change events for that day (the ledger), fixed before the session.

## Measures (defined before any session)
1. **Detection time:** replay minutes from when a change first became knowable (first official report or relevant post) to when the participant wrote it down.
2. **Recall:** share of the true events written down by the end. **False alarms:** written-down changes that weren't real.
3. **Effort:** NASA-TLX raw score (6 items), filled in after each condition.
4. **One open question:** "What would you need before using this for real money?"

## Analysis
- **Paired differences** (Courtside − baseline) for each measure: median and the full per-person list.
- **No significance test** with fewer than 8 participants; the results are described as a pilot.
- **Nothing averaged is presented without every individual value.**

## Ethics and data
- Verbal consent, no names stored (P1, P2, …), and no recordings.
- Results go in `$COURTSIDE_DATA/eval/user_study_results.csv`, which stays private. Only aggregates go in the report.
- This is a course project, not human-subjects research for publication. If the course requires IRB-style review, check with the TAs first.

## Running a session (facilitator checklist)
- [ ] Day pair assigned from the counterbalancing table; order recorded.
- [ ] Baseline packet prepared: report PDFs and post screenshots up to each 10-minute mark.
- [ ] Courtside opened in replay mode at the start time.
- [ ] Timer, sheet and TLX form ready.
- [ ] After the session: enter the sheets the same day, double-checked by the second researcher.
