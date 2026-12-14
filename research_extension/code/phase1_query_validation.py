"""Task 1.1: validate the standardized Bluesky queries and the uniform relevance rule.

(a) Existing 100 human-labelled pilot posts (joint review): how the standardized
    collection retrieves and classifies them.
(b) A new stratified review sample (seed 473) from standardized posts of the original
    games: 40 Q_full posts, 40 nickname/alias-only posts kept by the rule, 40 rejected.
    Labels are entered in review_sample_labels.csv (labeller recorded per row).
(c) Coverage: original canonical-query posts versus standardized posts per team-game;
    re-retrieval stability for queries identical in both collections.
"""
import json
import sys

import numpy as np
import pandas as pd

import rx_common as rx
import rx_data as dd

OUT = rx.EXT / "results/phase1/query_validation"
OUT.mkdir(parents=True, exist_ok=True)


def collected_original_slugs():
    done = []
    for slug in dd.original_games().slug:
        st = dd.EXP / "per_game" / slug / "status.json"
        if st.exists() and json.loads(st.read_text()).get("complete"):
            done.append(slug)
    return tuple(sorted(done))


def main(draw=False):
    slugs = collected_original_slugs()
    posts, wins = dd.std_posts_for(slugs)
    g = dd.original_games().set_index("slug")
    res = {"original_games_with_std_collection": len(slugs),
           "std_windows": int(len(wins)), "std_windows_status": wins.status.value_counts().to_dict(),
           "std_posts": int(len(posts)), "std_posts_retained": int(posts.retained.sum())}

    # (a) human labels
    lab = pd.read_csv(rx.P / "social_validation_review/annotations.csv")
    lab = lab[lab.slug.isin(slugs)]
    m = lab.merge(posts.groupby(["slug", "uri"]).agg(found=("uri", "size"), retained=("retained", "max"),
                                                       qtypes=("qtypes", lambda s: ";".join(sorted(set(";".join(s).split(";")))))).reset_index(),
                  on=["slug", "uri"], how="left")
    m["found"] = m.found.notna()
    m["retained"] = m.retained.fillna(False).astype(bool)
    rel = m.game_relevant == "yes"
    res["human_labelled_in_collected_games"] = int(len(m))
    res["human_labelled_found_by_std"] = int(m.found.sum())
    res["human_relevant"] = int(rel.sum())
    res["rule_recall_on_human_relevant"] = float(m[rel].retained.mean()) if rel.any() else None
    res["rule_precision_among_retained"] = float((m[m.retained].game_relevant == "yes").mean()) if m.retained.any() else None
    res["human_irrelevant_rejected_share"] = float((~m[m.game_relevant == "no"].retained).mean())
    res["baseline_precision_original_queries"] = float(rel.mean())
    m.to_csv(OUT / "human_labels_vs_rule.csv", index=False)

    # (b) stratified review sample
    p = posts.copy()
    p["stratum"] = np.where(p.qtypes.str.contains("Q_full"), "Q_full",
                            np.where(p.retained, "nick_alias_only_kept", "nick_alias_only_rejected"))
    sample_path = OUT / "review_sample.csv"
    if draw and not sample_path.exists():
        rng = np.random.default_rng(rx.SEED)
        parts = []
        for s, d in p.groupby("stratum"):
            d = d.drop_duplicates("uri")
            parts.append(d.iloc[rng.choice(len(d), size=min(40, len(d)), replace=False)])
        samp = pd.concat(parts)[["stratum", "slug", "side", "team", "opponent", "qtypes", "uri", "text"]]
        samp = samp.sample(frac=1, random_state=rx.SEED).reset_index(drop=True)
        samp.insert(0, "review_id", range(1, len(samp) + 1))
        samp.to_csv(sample_path, index=False)
    res["stratum_sizes"] = p.drop_duplicates(["slug", "uri"]).stratum.value_counts().to_dict()

    # (c) coverage: original vs standardized, per team-game, in-game window
    orig = dd.original_posts()
    rows = []
    for slug in slugs:
        gm = g.loc[slug]
        for side in ("home", "away"):
            team = gm[side]
            canon = rx.TEAMS[team][2]
            o = orig[(orig.slug == slug) & (orig.side == side)]
            s = p[(p.slug == slug) & (p.side == side)]
            inwin = lambda d: d[(d.observable_at >= gm.tip_utc) & (d.observable_at <= gm.final_play_utc)]
            same_q = s[s.queries.str.split(";").apply(lambda q: canon in q)]
            rows.append({"slug": slug, "side": side, "team": team, "original_query": canon,
                         "original_quoted_full_name": canon.startswith('"'),
                         "orig_posts_window": len(o), "std_same_query_posts_window": len(same_q),
                         "orig_ingame": len(inwin(o)), "std_all_ingame": len(inwin(s)),
                         "std_retained_ingame": len(inwin(s[s.retained])),
                         "overlap_uris": len(set(o.uri) & set(same_q.uri)),
                         "ingame_minutes": (gm.final_play_utc - gm.tip_utc).total_seconds() / 60})
    cov = pd.DataFrame(rows)
    cov["orig_per_min"] = cov.orig_ingame / cov.ingame_minutes
    cov["std_retained_per_min"] = cov.std_retained_ingame / cov.ingame_minutes
    cov.to_csv(OUT / "coverage_original_vs_standardized.csv", index=False)
    res["rerun_same_query_recovery_share"] = float(cov.overlap_uris.sum() / max(cov.orig_posts_window.sum(), 1))
    res["rerun_same_query_new_posts"] = int((cov.std_same_query_posts_window - cov.overlap_uris).sum())
    by = cov.groupby("original_quoted_full_name")[["orig_per_min", "std_retained_per_min"]].mean()
    res["posts_per_ingame_minute_by_original_query_type"] = by.round(3).to_dict("index")
    res["ratio_nickname_to_fullname_teams_original"] = float(by.loc[False, "orig_per_min"] / by.loc[True, "orig_per_min"])
    res["ratio_nickname_to_fullname_teams_std"] = float(by.loc[False, "std_retained_per_min"] / by.loc[True, "std_retained_per_min"])
    res["team_games_zero_retained_ingame_posts"] = int((cov.std_retained_ingame == 0).sum())
    (OUT / "query_validation_summary.json").write_text(json.dumps(res, indent=2, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main("--draw" in sys.argv)
