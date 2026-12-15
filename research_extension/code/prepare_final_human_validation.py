"""SUPERSEDED (Dec 15, 2026) by code/build_validation_samples.py (streamlined protocol). Kept for the record; its CSV
outputs contain post text and are git-ignored (docs/privacy/PRIVACY_REVIEW.md).

Consolidated human-validation package (independent reliability assessment of the automated classifications).

Builds review/human_validation/{alicia,misimi}/ from the original blind files (kept unchanged in review/archive/)
plus one new file: the test-period credible-source availability candidates behind the pre-specified
event-study replication (100 event-minutes in 64 test games). Rows, IDs and order of every existing sample
are unchanged, so any labels already entered in an old copy can be pasted across row for row.

Automated labels never enter these folders: they stay in review_sealed/ (git-ignored, Alicia's machine only).
Nothing here changes, refits or re-evaluates any forecasting model.
"""
import numpy as np
import pandas as pd

import rx_common as rx

ARCH = rx.EXT / "review/archive"
OUT = rx.EXT / "review/human_validation"
SEALED = rx.EXT / "review_sealed/phase2"
WHO = ("alicia", "misimi")

CRED_LABELS = ["A_is_injury_or_availability_news (yes/no)", "A_team_affected (home/away/both/none)",
               "A_implied_effect_on_team (negative/positive/none)", "A_author_is_credible_nba_source (yes/no/unclear)",
               "B_is_new_information (yes/no/unclear)", "B_player_named", "B_first_public_source_url",
               "B_first_public_time_utc", "notes"]


def url(uri):
    did, _, rkey = uri.replace("at://", "").split("/", 2)
    return f"https://bsky.app/profile/{did}/post/{rkey.split('/')[-1]}"


def test_credible_candidates():
    """Same selection as phase3_holdout.events() study c and prepare_credible_events_review.py, on test games."""
    posts = pd.read_parquet(rx.EXT / "data/processed/social/posts_features.parquet")
    posts = posts[posts.split.eq("test")]
    posts = posts[(posts.observable_at >= posts.tip_utc) & (posts.observable_at <= posts.final_play_utc)].drop_duplicates(["slug", "uri"])
    sign = np.select([posts.sentiment_target.eq("home"), posts.sentiment_target.eq("away")], [1, -1], 0)
    posts = posts.assign(direction=posts.avail_direction * sign, minute=posts.observable_at.dt.floor("min"))
    cred = posts[posts.availability & posts.credible_source.fillna(False).astype(bool) & (posts.direction != 0)].copy()
    net = cred.groupby(["slug", "minute"]).direction.sum()
    used = set(net[np.sign(net) != 0].index)
    cred["in_event_study"] = [(s, m) in used for s, m in zip(cred.slug, cred.minute)]
    assert len(used) == 100 and len({s for s, _ in used}) == 64, "does not match the logged test event study (100 / 64)"
    games = pd.read_csv(rx.EXT / "data/processed/expanded/candidate_games.csv").set_index("slug")
    ev = pd.read_parquet(rx.EXT / "data/processed/expanded/events.parquet")
    ev["ts"] = rx.utc(ev.ts)
    ctx = []
    for r in cred.itertuples():
        e = ev[(ev.slug == r.slug) & ev.ts.between(r.observable_at - pd.Timedelta(minutes=5), r.observable_at + pd.Timedelta(minutes=2))]
        sub = e[e.text.str.contains(r"enters the game|injur|timeout|ejected|technical|official", case=False, na=False)]
        ctx.append(" | ".join(f"{t:%H:%M:%S} {x}" for t, x in zip(sub.ts.head(5), sub.text.head(5))))
    cred["ctx"] = ctx
    cred = cred.sort_values(["slug", "observable_at"]).reset_index(drop=True)
    blind = pd.DataFrame({
        "event_post_id": [f"T{i}" for i in range(1, len(cred) + 1)], "post_uri": cred.uri, "post_url": cred.uri.map(url),
        "game_slug": cred.slug, "home_team": cred.slug.map(lambda s: rx.TEAMS[games.loc[s, "home"]][0]),
        "away_team": cred.slug.map(lambda s: rx.TEAMS[games.loc[s, "away"]][0]),
        "created_at_utc": cred.created_at.astype(str), "indexed_at_utc": cred.indexed_at.astype(str),
        "author_handle": cred.handle, "text": cred.text.str.replace("\n", " ", regex=False),
        "espn_plays_5min_before_to_2min_after": cred.ctx})
    auto = cred[["direction", "avail_direction", "sentiment_target", "source_role", "content_category", "novelty_class",
                 "in_event_study"]].assign(event_post_id=blind.event_post_id)
    auto.to_csv(SEALED / "credible_injury_events_test_automated.csv", index=False)
    print(f"test credible candidates: {len(blind)} posts, {len(used)} event-minutes, {cred.slug.nunique()} games")
    return blind


def with_labels(base, label_cols, who):
    d = base.copy()
    for c in label_cols:
        d[c] = ""
    d["annotator"] = who
    return d


def main():
    for w in WHO:
        (OUT / w).mkdir(parents=True, exist_ok=True)
    (OUT / "resolved").mkdir(parents=True, exist_ok=True)

    content = pd.read_csv(ARCH / "phase2/content_sentiment_review.csv", dtype=str, keep_default_na=False)
    relevance = {w: pd.read_csv(ARCH / f"phase1_relevance/labels_{w}.csv", dtype=str, keep_default_na=False) for w in WHO}
    cred_dv = pd.read_csv(ARCH / "phase2/credible_injury_events_verification.csv", dtype=str, keep_default_na=False)
    cred_dv = cred_dv[[c for c in cred_dv.columns if c in
                       ["event_post_id", "post_uri", "post_url", "game_slug", "home_team", "away_team", "created_at_utc",
                        "indexed_at_utc", "author_handle", "text", "espn_plays_5min_before_to_2min_after"]]]
    cred_dv["event_post_id"] = "D" + cred_dv.event_post_id
    cred_test = test_credible_candidates()
    novelty = pd.read_csv(ARCH / "phase2/novel_events_verification.csv", dtype=str, keep_default_na=False)
    authors = pd.read_csv(ARCH / "phase2/author_roles_review.csv", dtype=str, keep_default_na=False)

    for w in WHO:
        d = OUT / w
        content.assign(annotator=w).to_csv(d / "P1a_content_sentiment.csv", index=False)
        relevance[w].to_csv(d / "P1b_relevance.csv", index=False)
        with_labels(cred_dv, CRED_LABELS, w).to_csv(d / "P2a_credible_injury_devval.csv", index=False)
        with_labels(cred_test, CRED_LABELS, w).to_csv(d / "P2b_credible_injury_test.csv", index=False)
        novelty.assign(annotator=w).to_csv(d / "P3a_novelty.csv", index=False)
        authors.assign(annotator=w).to_csv(d / "P3b_author_roles.csv", index=False)
    print("written:", sorted(p.name for p in (OUT / "alicia").iterdir()))


if __name__ == "__main__":
    main()
