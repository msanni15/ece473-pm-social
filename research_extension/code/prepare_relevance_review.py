"""SUPERSEDED (Dec 15, 2026) by code/build_validation_samples.py (streamlined protocol). Kept for the record; its CSV
outputs contain post text and are git-ignored (docs/privacy/PRIVACY_REVIEW.md).

Verification 3: blind human-review package for the 120-post relevance sample + per-team coverage.

Writes research_extension/review/:
  relevance_review_TEMPLATE.csv   blind sheet (no stratum, query type, rule decision or AI label)
  SEALED_ai_labels.csv            Claude's earlier labels (open only after human labelling)
  SEALED_sample_design.csv        stratum, query types, rule decision, population weights
and results/phase1/verification/team_coverage.csv
"""
import numpy as np
import pandas as pd

import rx_common as rx
import rx_data as dd

R = rx.EXT / "review"
R.mkdir(exist_ok=True)
SEALED = rx.EXT / "review_sealed"          # git-ignored: AI labels and sample design
SEALED.mkdir(exist_ok=True)
QV = rx.EXT / "results/phase1/query_validation"
s = pd.read_csv(SEALED / "review_sample_labels.csv") if (SEALED / "review_sample_labels.csv").exists() \
    else pd.read_csv(QV / "review_sample_labels.csv")
games = dd.candidates().set_index("slug")
posts = pd.read_parquet(dd.EXP / "bluesky_posts_std.parquet",
                        columns=["slug", "side", "uri", "created_at", "indexed_at", "observable_at"])
ts = s.merge(posts, on=["slug", "side", "uri"], how="left", validate="one_to_one")


def post_url(uri):
    did, _, rkey = uri.replace("at://", "").split("/", 2)
    return f"https://bsky.app/profile/{did}/post/{rkey.split('/')[-1]}"


blind = pd.DataFrame({
    "review_id": ts.review_id,
    "post_uri": ts.uri,
    "post_url": ts.uri.map(post_url),
    "game_slug": ts.slug,
    "game_date": ts.slug.map(games.game_date_local),
    "team_searched": ts.team.map(lambda t: rx.TEAMS[t][0]),
    "opponent": ts.opponent.map(lambda t: rx.TEAMS[t][0]),
    "created_at_utc": ts.created_at.astype(str),
    "indexed_at_utc": ts.indexed_at.astype(str),
    "text": ts.text.str.replace("\n", " ", regex=False),
    "label": "", "reviewer": "", "notes": ""})
blind.to_csv(R / "relevance_review_TEMPLATE.csv", index=False)
for who in ("alicia", "misimi"):
    blind.assign(reviewer=who.capitalize()).to_csv(R / f"labels_{who}.csv", index=False)
s[["review_id", "relevant_label", "labeller", "criterion"]].rename(columns={"relevant_label": "ai_label"}).to_csv(
    SEALED / "SEALED_ai_labels.csv", index=False)
pop = pd.read_json(QV / "query_validation_summary.json", typ="series")["stratum_sizes"]
design = s[["review_id", "stratum", "qtypes", "slug", "side", "team", "uri"]].copy()
design["rule_retained"] = design.stratum != "nick_alias_only_rejected"
design["stratum_population_posts"] = design.stratum.map(pop)
design["stratum_sample_size"] = design.stratum.map(design.stratum.value_counts())
design.to_csv(SEALED / "SEALED_sample_design.csv", index=False)

# Per-team coverage: original canonical query vs standardized (66 original games), and all eligible games
cov = pd.read_csv(QV / "coverage_original_vs_standardized.csv")
t1 = cov.groupby(["team", "original_query"]).agg(team_games=("slug", "size"), orig_per_min=("orig_per_min", "mean"),
                                                  std_retained_per_min=("std_retained_per_min", "mean")).reset_index()
el = pd.read_csv(dd.EXP / "games_eligibility.csv")
el = el[el.eligible_social]
long = pd.concat([el.assign(team=el.home, n=el.ingame_posts_retained_home), el.assign(team=el.away, n=el.ingame_posts_retained_away)])
long["per_min"] = long.n / long.in_game_minutes
t2 = long.groupby("team").agg(eligible_games=("slug", "size"), std_per_min_all_eligible=("per_min", "mean"),
                              share_games_zero_ingame_posts=("n", lambda x: float((x == 0).mean()))).reset_index()
team = t2.merge(t1, on="team", how="left")
team["queries_std1"] = team.team.map(lambda t: "; ".join([f'"{rx.TEAMS[t][0]}"', "Blazers" if rx.TEAMS[t][1] == "Trail Blazers" else rx.TEAMS[t][1]]
                                                         + ([{"phi": "Sixers", "cle": "Cavs", "dal": "Mavs", "min": "Wolves", "okc": "OKC",
                                                              "gsw": "Dubs", "nop": "Pels", "mem": "Grizz"}[t]] if t in ("phi", "cle", "dal", "min", "okc", "gsw", "nop", "mem") else [])))
team = team.sort_values("std_per_min_all_eligible", ascending=False)
team.to_csv(rx.EXT / "results/phase1/verification/team_coverage.csv", index=False)
print(team.round(3).to_string(index=False))
print("max/min team ratio original (66 games):", round(t1.orig_per_min.max() / max(t1.orig_per_min.min(), 1e-9), 1),
      "| std (66 games):", round(t1.std_retained_per_min.max() / t1.std_retained_per_min.min(), 1),
      "| std all eligible:", round(t2.std_per_min_all_eligible.max() / t2.std_per_min_all_eligible.min(), 1))
