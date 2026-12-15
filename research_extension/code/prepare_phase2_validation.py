"""SUPERSEDED (Dec 15, 2026) by code/build_validation_samples.py (streamlined protocol). Kept for the record; its CSV
outputs contain post text and are git-ignored (docs/privacy/PRIVACY_REVIEW.md).

Phase 2, Task 1: human-validation files (blind) + separately stored automated labels.

Samples come from DEVELOPMENT and VALIDATION games only (test games are not reviewed now).
Outputs:
  review/phase2/content_sentiment_review.csv     (+ labels_<name> copies)
  review/phase2/novel_events_verification.csv
  review/phase2/author_roles_review.csv
  review/phase2/PHASE2_ANNOTATION_GUIDE.md        (written separately)
  review_sealed/phase2/*.csv                      automated labels / sampling strata (git-ignored)
"""
import numpy as np
import pandas as pd

import rx_common as rx

OUT = rx.EXT / "review/phase2"
SEALED = rx.EXT / "review_sealed/phase2"
OUT.mkdir(parents=True, exist_ok=True)
SEALED.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(rx.SEED)
c = pd.read_parquet(rx.EXT / "data/processed/social/posts_features.parquet")
a = pd.read_parquet(rx.EXT / "data/processed/social/authors.parquet")
c = c[c.split.isin(["development", "validation"])].copy()
c["in_game"] = (c.observable_at >= c.tip_utc) & (c.observable_at <= c.final_play_utc)
games = pd.read_csv(rx.EXT / "data/processed/expanded/candidate_games.csv").set_index("slug")
name = lambda t: rx.TEAMS[t][0]


def url(uri):
    did, _, rkey = uri.replace("at://", "").split("/", 2)
    return f"https://bsky.app/profile/{did}/post/{rkey.split('/')[-1]}"


def base_cols(d):
    return pd.DataFrame({"post_uri": d.uri.to_numpy(), "post_url": d.uri.map(url).to_numpy(),
                         "game_slug": d.slug.to_numpy(), "game_date": d.slug.map(games.game_date_local).to_numpy(),
                         "home_team": d.slug.map(lambda s: name(games.loc[s, "home"])).to_numpy(),
                         "away_team": d.slug.map(lambda s: name(games.loc[s, "away"])).to_numpy(),
                         "created_at_utc": d.created_at.astype(str).to_numpy(), "indexed_at_utc": d.indexed_at.astype(str).to_numpy(),
                         "minutes_after_tip": ((d.observable_at - d.tip_utc).dt.total_seconds() / 60).round(1).to_numpy(),
                         "author_handle": d.handle.to_numpy(), "text": d.text.str.replace("\n", " ", regex=False).to_numpy()})


# ---------------------------------------------------------------- 1. content + sentiment (200 posts)
u = c[c.in_game].drop_duplicates(["slug", "uri"])
strata = {
    "availability": u.content_category.eq("availability"),
    "breaking_report": u.content_category.eq("breaking_report"),
    "prediction": u.content_category.eq("prediction"),
    "tactical": u.content_category.eq("tactical"),
    "reaction": u.content_category.eq("reaction"),
    "low_confidence_opinion": u.content_category.eq("opinion") & u.category_confidence.le(.35),
    "both_teams_sentiment": u.sentiment_target.eq("both") & u.abs_compound.ge(.4),
    "strong_sentiment_one_team": u.sentiment_target.isin(["home", "away"]) & u.abs_compound.ge(.6),
}
sizes = {"availability": 30, "breaking_report": 20, "prediction": 30, "tactical": 25, "reaction": 20,
         "low_confidence_opinion": 25, "both_teams_sentiment": 30, "strong_sentiment_one_team": 20}
picked, used = [], set()
for k, m in strata.items():
    pool = u[m & ~u.uri.isin(used)]
    take = pool.iloc[rng.choice(len(pool), size=min(sizes[k], len(pool)), replace=False)]
    used |= set(take.uri)
    picked.append(take.assign(stratum=k))
cs = pd.concat(picked).sample(frac=1, random_state=rx.SEED).reset_index(drop=True)
blind = base_cols(cs)
blind.insert(0, "review_id", range(1, len(blind) + 1))
for col in ["content_category", "sentiment_toward_home", "sentiment_toward_away", "explicit_prediction",
            "availability_info", "availability_team", "availability_direction", "reaction_to_game_event", "notes"]:
    blind[col] = ""
blind.to_csv(OUT / "content_sentiment_review.csv", index=False)
for who in ("alicia", "misimi"):
    blind.to_csv(OUT / f"content_sentiment_labels_{who}.csv", index=False)
auto = cs[["content_category", "category_confidence", "sentiment_target", "sent_toward_home", "sent_toward_away",
           "prediction", "prediction_direction", "availability", "avail_direction", "reaction", "stratum"]].copy()
auto.insert(0, "review_id", blind.review_id)
auto.to_csv(SEALED / "content_sentiment_automated.csv", index=False)

# ---------------------------------------------------------------- 2. candidate novel events (prioritised)
n = c[c.in_game & c.novelty_class.eq("potentially_novel")].drop_duplicates(["slug", "uri"]).copy()
n["priority"] = (n.credible_source.astype(int) * 2 + n.avail_direction.ne(0).astype(int)
                 + n.content_category.isin(["availability", "breaking_report"]).astype(int)
                 - n.source_category.eq("automated_feed").astype(int))
n = n.sort_values(["priority", "observable_at"], ascending=[False, True]).head(150).reset_index(drop=True)
ev = pd.read_parquet(rx.EXT / "data/processed/expanded/events.parquet")
ev["ts"] = rx.utc(ev.ts)
prior_posts, espn_ctx = [], []
for r in n.itertuples():
    g = c[(c.slug == r.slug) & (c.observable_at < r.observable_at) & (c.availability | c.breaking)]
    prior_posts.append(int(len(g)))
    e = ev[(ev.slug == r.slug) & (ev.ts.between(r.observable_at - pd.Timedelta(minutes=5), r.observable_at + pd.Timedelta(minutes=2)))]
    sub = e[e.text.str.contains(r"enters the game|injur|timeout|ejected|technical", case=False, na=False)]
    espn_ctx.append(" | ".join(f"{t:%H:%M:%S} {x}" for t, x in zip(sub.ts.head(4), sub.text.head(4))))
nv = base_cols(n)
nv.insert(0, "event_id", range(1, len(nv) + 1))
nv["earlier_availability_or_report_posts_in_game"] = prior_posts
nv["espn_plays_5min_before_to_2min_after (substitutions/timeouts/injury mentions)"] = espn_ctx
for col in ["is_new_information (yes/no/unclear)", "information_type (injury/lineup/return/other)", "player_named",
            "team_affected", "first_public_source_url", "first_public_time_utc", "verified_by", "notes"]:
    nv[col] = ""
nv.to_csv(OUT / "novel_events_verification.csv", index=False)
n[["avail_direction", "content_category", "source_role", "priority", "repeated_info", "near_duplicate"]].assign(
    event_id=nv.event_id).to_csv(SEALED / "novel_events_automated.csv", index=False)

# ---------------------------------------------------------------- 3. authors (source roles)
dv = c.groupby("author_did").agg(posts_dev_val=("uri", "nunique"), ingame_posts=("in_game", "sum")).reset_index()
aa = a.merge(dv, on="author_did")
aa["priority"] = np.select([aa.source_role.isin(["official", "official_unverified", "journalist", "journalist_unverified", "analyst"]),
                            aa.source_role.isin(["independent_commentator", "unknown", "automated_feed"])], [2, 1], 0)
sel = aa[(aa.posts_dev_val >= 5) | (aa.priority == 2) & (aa.posts_dev_val >= 2)]
sel = sel.sort_values(["priority", "posts_dev_val"], ascending=False).head(200).reset_index(drop=True)
ar = pd.DataFrame({"author_id": range(1, len(sel) + 1), "author_did": sel.author_did,
                   "profile_url": "https://bsky.app/profile/" + sel.author_did,
                   "handle_at_collection": sel.handle, "display_name_now": sel.display_name_now,
                   "bio_now (present-day, may differ from game time)": sel.bio_now.str[:300],
                   "account_created_at": sel.account_created_at, "posts_in_dev_val_games": sel.posts_dev_val})
for col in ["role (official/journalist/analyst/independent_commentator/general_fan/automated_feed/unknown)",
            "nba_specific (yes/no)", "affiliation_or_outlet", "role_verifiable_for_oct-dec_2026 (yes/no/unclear)",
            "evidence_url", "notes"]:
    ar[col] = ""
ar.to_csv(OUT / "author_roles_review.csv", index=False)
sel[["source_role", "source_role_confidence", "source_role_evidence", "verified_now"]].assign(author_id=ar.author_id).to_csv(
    SEALED / "author_roles_automated.csv", index=False)
print("content sample:", len(blind), cs.stratum.value_counts().to_dict())
print("novel candidates:", len(nv), "| authors:", len(ar), sel.source_role.value_counts().to_dict())
