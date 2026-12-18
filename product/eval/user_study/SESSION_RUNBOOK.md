# Session runbook: running the app locally

What to say, the task order and timing are in `FACILITATOR_SCRIPT.md`; the design and scoring are in `STUDY_GUIDE.md`. This file covers only how to run the tools on the laptop. Courtside is served locally. Nothing is deployed, and no data leaves the laptop.

Opening `product/app/dist/index.html` directly from disk does not work: the browser blocks the app's data loading from `file://`. Use the local server below.

## Each session
1. **Start the app:** `python product/app/serve_local.py --day <the participant's Courtside day>`
   - It builds `dist` (running the privacy gate), opens http://127.0.0.1:8473 and prints each game's link with the replay clock set to tip-off.
   - Use `--no-build` on later sessions the same day.
   - Check the first line: `Data built …` must be the final export's time, and `reddit through` must not be `None`.
2. **Courtside condition:** open the printed link for each game. The `asof` in the address hides everything after tip-off. The participant must not press **Live**, which clears it.
3. **Manual condition:** print the rows to hand over with
   ```
   python product/eval/user_study/reveal_packet.py <the participant's manual day> <that game's tip-off, UTC> --game <game_id>
   ```
   Run it once per game. It lists only that game's packet rows public at or before its tip-off. Use the price screenshot cut at tip-off.
4. **Stop the server** with Ctrl+C at the end.

## Times
All times in the kit are UTC. Eastern time is UTC − 5 in winter and UTC − 4 from the second Sunday of March (DST).
