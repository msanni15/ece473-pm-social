"""SUPERSEDED (Dec 15, 2026) by code/build_validation_samples.py (streamlined protocol). Kept for the record; its CSV
outputs contain post text and are git-ignored (docs/privacy/PRIVACY_REVIEW.md).

Human-verification file for the credible-source availability (injury) events behind the preliminary
event-study observation (+0.049 log-odds 1 minute after; 1 of 18 windows tested; exploratory).

Development + validation events only (the same 76 event-minutes as phase2_events.py study c).
Writes review/phase2/credible_injury_events_verification.csv (blind) and
review_sealed/phase2/credible_injury_events_automated.csv (automated direction/labels).
"""
import numpy as np
import pandas as pd

import rx_common as rx

OUT = rx.EXT / "review/phase2"
SEALED = rx.EXT / "review_sealed/phase2"
posts = pd.read_parquet(rx.EXT / "data/processed/social/posts_features.parquet")
posts = posts[posts.split.isin(["development", "validation"])]
posts = posts[(posts.observable_at >= posts.tip_utc) & (posts.observable_at <= posts.final_play_utc)].drop_duplicates(["slug", "uri"])
sign = np.select([posts.sentiment_target.eq("home"), posts.sentiment_target.eq("away")], [1, -1], 0)
posts = posts.assign(direction=posts.avail_direction * sign, minute=posts.observable_at.dt.floor("min"))
cred = posts[posts.availability & posts.credible_source.fillna(False).astype(bool) & (posts.direction != 0)].copy()
games = pd.read_csv(rx.EXT / "data/processed/expanded/candidate_games.csv").set_index("slug")
ev = pd.read_parquet(rx.EXT / "data/processed/expanded/events.parquet")
ev["ts"] = rx.utc(ev.ts)


def url(uri):
    did, _, rkey = uri.replace("at://", "").split("/", 2)
    return f"https://bsky.app/profile/{did}/post/{rkey.split('/')[-1]}"


ctx = []
for r in cred.itertuples():
    e = ev[(ev.slug == r.slug) & ev.ts.between(r.observable_at - pd.Timedelta(minutes=5), r.observable_at + pd.Timedelta(minutes=2))]
    sub = e[e.text.str.contains(r"enters the game|injur|timeout|ejected|technical|official", case=False, na=False)]
    ctx.append(" | ".join(f"{t:%H:%M:%S} {x}" for t, x in zip(sub.ts.head(5), sub.text.head(5))))
cred = cred.sort_values(["slug", "observable_at"]).reset_index(drop=True)
blind = pd.DataFrame({
    "event_post_id": range(1, len(cred) + 1), "post_uri": cred.uri, "post_url": cred.uri.map(url), "game_slug": cred.slug,
    "home_team": cred.slug.map(lambda s: rx.TEAMS[games.loc[s, "home"]][0]),
    "away_team": cred.slug.map(lambda s: rx.TEAMS[games.loc[s, "away"]][0]),
    "created_at_utc": cred.created_at.astype(str), "indexed_at_utc": cred.indexed_at.astype(str),
    "author_handle": cred.handle, "text": cred.text.str.replace("\n", " ", regex=False),
    "espn_plays_5min_before_to_2min_after": ctx,
    "is_injury_or_availability_news (yes/no)": "", "player_named": "", "team_affected (home/away)": "",
    "implied_effect_on_team (negative/positive/none)": "", "is_new_information (yes/no/unclear)": "",
    "first_public_source_url": "", "first_public_time_utc": "", "author_is_credible_nba_source (yes/no/unclear)": "",
    "verified_by": "", "notes": ""})
ctx_cols = ["direction", "avail_direction", "sentiment_target", "source_role", "content_category", "novelty_class"]
cred[ctx_cols].assign(event_post_id=blind.event_post_id).to_csv(SEALED / "credible_injury_events_automated.csv", index=False)
blind.to_csv(OUT / "credible_injury_events_verification.csv", index=False)
print("posts:", len(blind), "event-minutes:", cred.groupby(["slug", "minute"]).ngroups, "games:", cred.slug.nunique())
