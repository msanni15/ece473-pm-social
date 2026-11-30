"""Integrate the joint human review and rebuild its descriptive results offline."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
INPUT = ROOT / "data" / "raw" / "social_validation" / "joint_review.csv"
OUTPUT = PROCESSED / "social_validation_review"
KEY = ["slug", "uri"]
SOURCE_FIELDS = ["sort_at", "text", "matched_sides"]
LABELS = {
    "game_relevant": ("yes", "no", "unclear"),
    "information_type": ("play_reaction", "opinion", "availability_report", "promotion", "other", "unclear"),
    "injured_team": ("home", "away", "neither", "unknown"),
    "new_information": ("candidate_new", "already_reported", "unknown"),
}
REVIEW_FIELDS = [*LABELS, "source_reference", "reviewer", "notes"]
REVIEW_CREDIT = "Misimi Sanni and Alicia Cheng"


def read_csv(path):
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def integrate(sample, reviewed, posts):
    """Match by game and URI, preserve canonical metadata, and audit review rows."""
    for frame in (sample, reviewed):
        if frame[KEY].eq("").any(axis=None) or frame.duplicated(KEY).any():
            raise ValueError("Blank or duplicate game/post key")
    if sample[REVIEW_FIELDS].ne("").any(axis=None):
        raise ValueError("Expected the original unlabelled sample")
    if set(sample[KEY].itertuples(index=False, name=None)) != set(reviewed[KEY].itertuples(index=False, name=None)):
        raise ValueError("Review and original sample have different game/post keys")
    for field, choices in LABELS.items():
        invalid = ~reviewed[field].isin(("", *choices))
        if invalid.any():
            bad = reviewed.loc[invalid, [*KEY, field]].to_dict("records")
            raise ValueError(f"Invalid annotations in {field}: {bad}")

    canonical = sample[[*KEY, *SOURCE_FIELDS]]
    source = canonical[KEY].merge(posts[[*KEY, "side", "sort_at", "text"]], on=KEY,
                                  how="left", indicator=True, validate="one_to_many")
    if not source["_merge"].eq("both").all():
        raise ValueError("Sample contains posts absent from the collected source")
    source["text"] = source.text.fillna("")
    if source.groupby(KEY)[["sort_at", "text"]].nunique(dropna=False).gt(1).any(axis=None):
        raise ValueError("Collected source has conflicting metadata for a game/post key")
    source["matched_sides"] = source.groupby(KEY).side.transform(lambda sides: ";".join(sorted(set(sides))))
    source = canonical.merge(source.drop_duplicates(KEY), on=KEY, suffixes=("", "_source"),
                             validate="one_to_one")
    if (not pd.to_datetime(source.sort_at, utc=True).eq(source.sort_at_source).all()
            or not source.text.eq(source.text_source).all()
            or not source.matched_sides.eq(source.matched_sides_source).all()):
        raise ValueError("Original sample metadata differs from collected source")

    joined = canonical.merge(reviewed[[*KEY, *SOURCE_FIELDS, *REVIEW_FIELDS]], on=KEY,
                             suffixes=("", "_submitted"), validate="one_to_one")
    if (not pd.to_datetime(joined.sort_at, utc=True).eq(pd.to_datetime(joined.sort_at_submitted, utc=True)).all()
            or not joined.matched_sides.eq(joined.matched_sides_submitted).all()):
        raise ValueError("Submitted timestamp or matched sides differ from original sample")
    canonical_text = joined.text.str.replace("\r\n", "\n", regex=False)
    submitted_text = joined.text_submitted.str.replace("\r\n", "\n", regex=False)
    if not canonical_text.eq(submitted_text).all():
        raise ValueError("Submitted post text differs from original sample")

    audit = joined[KEY].assign(
        text_line_endings_differ=joined.text.ne(joined.text_submitted),
        relevant_missing_type=joined.game_relevant.eq("yes") & joined.information_type.eq(""),
        relevant_promotion=joined.game_relevant.eq("yes") & joined.information_type.eq("promotion"),
        non_availability_novelty=joined.new_information.ne("") & joined.information_type.ne("availability_report"),
        novelty_without_source=joined.new_information.isin(["candidate_new", "already_reported"])
        & joined.source_reference.eq(""),
    )
    annotations = joined[[*KEY, *SOURCE_FIELDS, *REVIEW_FIELDS]].assign(
        review_credit=REVIEW_CREDIT, review_method="joint"
    )
    return annotations, audit


def distribution(values, choices):
    count = values.value_counts().reindex([*choices, ""], fill_value=0)
    denominator = len(values)
    return pd.DataFrame({
        "category": [*choices, "unlabelled"],
        "count": count.to_numpy(),
        "denominator": denominator,
        "percent": count.to_numpy() * 100 / denominator if denominator else float("nan"),
    })


def summarize(annotations):
    relevant = annotations.loc[annotations.game_relevant.eq("yes")]
    scope = {"all": annotations, "relevant": relevant}
    game_rates = pd.concat([
        distribution(group.game_relevant, LABELS["game_relevant"]).assign(slug=slug)
        for slug, group in annotations.groupby("slug", sort=True)
    ], ignore_index=True)
    missing = pd.DataFrame([
        {"scope": name, "field": field, "missing": int(group[field].eq("").sum()), "denominator": len(group)}
        for name, group in scope.items() for field in REVIEW_FIELDS
    ])
    novelty = pd.concat([
        distribution(group.new_information, LABELS["new_information"]).assign(information_type=kind)
        for kind, group in [("all", annotations), *annotations.groupby("information_type")]
    ], ignore_index=True)
    novelty["information_type"] = novelty.information_type.replace("", "unlabelled")
    return {
        "relevance": distribution(annotations.game_relevant, LABELS["game_relevant"]),
        "relevance_by_game": game_rates,
        "information_types": pd.concat([
            distribution(group.information_type, LABELS["information_type"]).assign(scope=name)
            for name, group in scope.items()
        ], ignore_index=True),
        "completeness": missing,
        "novelty": novelty,
    }


def plot(distribution_table, *, title, subtitle, labels, colors, output):
    rows = distribution_table.loc[distribution_table["count"].gt(0)]
    fig, ax = plt.subplots(figsize=(11.5, 6.4), layout="constrained")
    names = rows.category.map(labels)
    bars = ax.barh(names, rows.percent, color=[colors.get(key, "#168078") for key in rows.category],
                   height=.57)
    ax.bar_label(bars, labels=[f"{p:.1f}%  ({n})" for p, n in zip(rows.percent, rows["count"], strict=True)],
                 padding=8, fontsize=16, color="#182731", fontweight="bold")
    ax.invert_yaxis()
    ax.set(xlim=(0, max(15, rows.percent.max() * 1.29)))
    ax.xaxis.set_visible(False)
    ax.spines[:].set_visible(False)
    ax.tick_params(axis="y", length=0, pad=10, labelsize=17)
    fig.suptitle(title, fontsize=26, fontweight="bold", color="#182731")
    ax.set_title(subtitle, loc="left", fontsize=16, color="#43545e", pad=18)
    fig.savefig(output, dpi=180, facecolor="#ffffff")
    plt.close(fig)


def main():
    annotations, audit = integrate(read_csv(PROCESSED / "social_validation_sample.csv"),
                                   read_csv(INPUT),
                                   pd.read_parquet(PROCESSED / "ingame_bluesky_posts.parquet"))
    if len(annotations) != 100 or annotations.slug.nunique() != 8:
        raise ValueError("Expected the fixed 100-post, eight-game sample")
    tables = summarize(annotations)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, table in {"annotations": annotations, "audit": audit, **tables}.items():
        table.to_csv(OUTPUT / f"{name}.csv", index=False, float_format="%.10g")
    figures = ROOT / "figures"
    plot(tables["relevance"], title="Potential relevance to the ongoing game",
         subtitle=f"{len(annotations)} reviewed posts across {annotations.slug.nunique()} pilot games",
         labels={"yes": "Relevant", "no": "Irrelevant", "unclear": "Unclear", "unlabelled": "Unlabelled"},
         colors={"no": "#a54e25", "unclear": "#625693", "unlabelled": "#62717c"},
         output=figures / "fig_social_review_relevance.png")
    relevant = tables["information_types"].loc[tables["information_types"].scope.eq("relevant")]
    plot(relevant, title="Information types in game-relevant posts",
         subtitle=f"{relevant.denominator.iloc[0]} posts classified as relevant",
         labels={"play_reaction": "Play reaction", "opinion": "Opinion", "availability_report": "Availability report",
                 "promotion": "Promotion", "other": "Other", "unclear": "Unclear", "unlabelled": "Type unlabelled"},
         colors={"unlabelled": "#62717c"}, output=figures / "fig_social_review_information_types.png")
    print(tables["relevance"].to_string(index=False))


if __name__ == "__main__":
    main()
