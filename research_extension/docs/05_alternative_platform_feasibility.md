# Alternative social-media platform: feasibility

**Bottom line:** no second platform can be added for free without new credentials.
- **Reddit** is the only realistic option. It needs a free Reddit API app registered by a team member; this is a decision for the team.
- **X** historical search is paid, so it is not pursued without approval.
- **The Bluesky expansion goes ahead regardless.**

## Requirements for a comparable platform
1. **History:** posts from Oct 20 to Dec 13, 2026, retrievable now, after the fact.
2. **Timestamps:** precise to within a minute, ideally to the second.
3. **Search:** by team or game.
4. **Cost and access:** free, or with an approval route, and permitted for academic use.
5. **Overlap:** coverage of most of the 368 games.

## Assessment
Tests run from this machine on Dec 14, 2026 are marked **tested**; everything else is from published terms and should be re-verified before relying on it.

| Platform | Historical search | Timestamps | Access and cost | Expected overlap | Verdict |
|---|---|---|---|---|---|
| **Reddit** (r/nba game threads, team subreddits) | A game thread exists for essentially every NBA game, and comment trees can be retrieved after the game. The Pushshift archive is restricted to moderators. | `created_utc`, 1 second | **Tested:** unauthenticated JSON endpoints return **HTTP 403**. The official Data API requires OAuth credentials (a registered app). It is free for non-commercial and academic use, with rate limits of roughly 100 requests per minute. | Very high (all games) | **Feasible with credentials.** Each large game thread has thousands of comments and needs many "more comments" requests: roughly 10–50 per thread, or several hours for 368 games. |
| **X / Twitter** | Full-archive search exists only on paid tiers. Recent search covers about 7 days, so it can't reach these games. | 1 second | Paid. Historical search needs an expensive tier. | High | **Not feasible without paid approval.** We did not incur any cost. |
| **Mastodon** | Hashtag timelines are public and pageable. | 1 second | Free. **Tested:** `mastodon.social` #nba returns HTTP 200. | Very low: 40 #nba posts in about 15 hours, across all games | **Not useful.** Too sparse for minute-level analysis. |
| **Threads (Meta)** | No public historical keyword archive for third parties. Researcher access is through the Meta Content Library, which needs an application. | 1 second | Application review, measured in weeks | Unknown | **Not feasible** before Dec 15. |
| **YouTube live chat** | Chat replays are not available through the Data API after a stream ends. | n/a | n/a | n/a | Not feasible |
| **GDELT news** (used in Milestone I) | Yes, free | 15-minute files | Free | All games | News, not social media. Too coarse for in-game timing; dropped after the professor's feedback. |

## If the team wants Reddit (recommended second platform)
1. **One-time setup (team):** create a Reddit "script" app at reddit.com/prefs/apps and store the client ID and secret locally, never in git.
2. **Collection:**
   - find each game's r/nba "GAME THREAD" by date and team names;
   - download the full comment tree;
   - keep comment id, parent id, author id, `created_utc`, text, and edited flags;
   - drop live score and vote counts, because they are retrospective.
3. **Alignment:**
   - Reddit comments come from inside a dedicated game thread, so no relevance query is needed;
   - but the thread's link to a team is shared, so home/away attribution must come from text, flair or the team subreddit;
   - comment timestamps are at the second, better than Bluesky's minute bins.
4. **Expected overlap:** close to 100% of the 368 games. Reddit volume per game is likely 10–100 times Bluesky's.

## Implication for Phase 2
The cross-platform experiment (Experiment 2) is blocked until either Reddit credentials are provided or paid X access is approved. Every other Phase 2 experiment can proceed on Bluesky alone.
