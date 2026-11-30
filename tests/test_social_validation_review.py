"""Synthetic checks for joint annotation reconciliation and reporting."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import run_social_validation as review  # noqa: E402


@pytest.fixture
def inputs():
    stamp = "2026-10-22T00:00:00Z"
    sample = pd.DataFrame({
        "slug": ["a", "b", "b"], "uri": ["shared", "shared", "missing"], "sort_at": stamp,
        "text": ["line1\r\nline2", "game b same post", ""], "matched_sides": ["away;home", "away", "home"],
        **{field: "" for field in review.REVIEW_FIELDS},
    })
    submitted = sample.assign(
        text=["line1\nline2", "game b same post", ""],
        game_relevant=["yes", "unclear", ""],
        information_type=["promotion", "", ""],
        new_information=["candidate_new", "", ""],
    ).iloc[::-1]
    posts = sample[[*review.KEY, "sort_at", "text"]].assign(
        sort_at=lambda f: pd.to_datetime(f.sort_at, utc=True),
        side=["away", "away", "home"],
    )
    return sample, submitted, pd.concat([posts, posts.iloc[:1].assign(side="home")])


def test_composite_key_reconciliation_and_unlabelled_denominators(inputs):
    annotations, audit = review.integrate(*inputs)
    assert annotations.game_relevant.tolist() == ["yes", "unclear", ""]
    assert annotations.text.tolist() == inputs[0].text.tolist()
    assert annotations.review_credit.eq("Misimi Sanni and Alicia Cheng").all()
    assert annotations.reviewer.eq("").all()
    assert audit.text_line_endings_differ.tolist() == [True, False, False]
    assert audit.relevant_promotion.tolist() == [True, False, False]
    assert audit.non_availability_novelty.tolist() == [True, False, False]
    assert audit.novelty_without_source.tolist() == [True, False, False]

    tables = review.summarize(annotations)
    overall = tables["relevance"].set_index("category")
    assert overall["count"].to_dict() == {"yes": 1, "no": 0, "unclear": 1, "unlabelled": 1}
    assert overall.denominator.eq(3).all()
    assert overall.percent.sum() == pytest.approx(100)
    assert tables["relevance_by_game"].query("slug == 'b' and category == 'unlabelled'").percent.item() == 50
    relevant = tables["information_types"].query("scope == 'relevant' and category == 'promotion'")
    assert relevant.percent.item() == 100
    assert tables["completeness"].query("scope == 'all' and field == 'information_type'").missing.item() == 2


@pytest.mark.parametrize("edit, error", [
    (lambda frame: pd.concat([frame, frame.iloc[:1]]), "duplicate game/post"),
    (lambda frame: frame.iloc[1:], "different game/post keys"),
    (lambda frame: frame.assign(game_relevant="maybe"), "Invalid annotations"),
    (lambda frame: frame.assign(text="edited"), "post text differs"),
])
def test_rejects_discrepancies_that_would_invalidate_identity_or_labels(inputs, edit, error):
    sample, submitted, posts = inputs
    with pytest.raises(ValueError, match=error):
        review.integrate(sample, edit(submitted), posts)


def test_rejects_missing_collected_post(inputs):
    sample, submitted, posts = inputs
    with pytest.raises(ValueError, match="absent from the collected source"):
        review.integrate(sample, submitted, posts.loc[posts.uri.ne("missing")])
