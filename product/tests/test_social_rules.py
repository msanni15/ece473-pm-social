from datetime import timedelta

import pytest

from product.collectors.social.common import iso, utc
from product.collectors.social.reddit import normalize_record
from product.social.dedup import annotate
from product.social.match import Matcher

GAME = dict(game_id="nba-bos-orl-2025-04-02", away="bos", home="orl", game_date_local="2025-04-02")  # a Wednesday
ROSTER = [
    dict(player_id="espn:1", team="bos", name="Test García", name_normalized="test garcia", aliases="TG"),
    dict(player_id="espn:2", team="orl", name="Other Garcia", name_normalized="other garcia", aliases=""),
]
MATCH = Matcher(GAME, ROSTER)


def label(text):
    return MATCH.label(dict(text_excerpt=text))


@pytest.mark.parametrize("body,status", [
    ("Test Garcia (ankle) downgraded from Questionable to Out.", "out"),
    ("Test García is questionable", "questionable"),
    ("Test Garcia is a game-time decision", "questionable"),
    ("Test Garcia ruled out", "out"),
    ("Test Garcia (Out)", "out"),
    ("Test Garcia will miss tonight's game", "out"),
    ("Test Garcia won't play", "out"),
    ("Test Garcia Questionable → Out", "out"),
    ("OUT: Test Garcia (knee)", "out"),
    ("Test García will play", "available"),
    ("Test García upgraded to available", "available"),
    ("Test García cleared", "available"),
    ("Test García is questionable but now available", "available"),
    ("Celtics: Garcia listed as probable", "probable"),
    ("NBA: TG out", "out"),
    ("Test Garcia doubtful for tonight", "doubtful"),
])
def test_claim(body, status):
    row = label(body)
    assert row["availability_claim"] == status
    assert row["claim_player_id"] == "espn:1"
    assert row["game_id"] == GAME["game_id"] and row["team"] == "bos"


@pytest.mark.parametrize("body", [
    "Test Garcia out?", "If Test Garcia is out", "Test Garcia not ruled out",
    "Test Garcia out of the locker room", "Test Garcia expected to play",
    "Test Garcia was out yesterday", "Test Garcia is out tomorrow",
    "Test Garcia is out there", "Test Garcia available for trade",
    "Celtics haven't ruled Test Garcia out", "Test Garcia out shooting before warmups",
    "Test Garcia is out or questionable", "Test Garcia ruled out for the rest of the game",
    "Test Garcia (tomorrow) Out", "Test Garcia is out, Other Garcia available",
    "Test Garcia was ruled out last game", "Test Garcia will miss practice",
])
def test_unassigned(body):
    row = label(body)
    assert row["availability_claim"] == "none" and not row["claim_player_id"]


def test_context_and_ambiguity():
    assert not label("TG out")["relevance_pass"]
    assert not label("TG ruled out of NFL game")["relevance_pass"]
    assert not label("Garcia questionable for tonight")["player_ids"]
    assert not label("Magic vs Celtics Garcia out")["player_ids"]
    assert label("Orlando Magic Garcia out")["claim_player_id"] == "espn:2"
    assert label("Test Garcia")["relevance_pass"]
    assert not label("Magic tricks")["relevance_pass"]
    assert label("Other Garcia out? Test Garcia will play.")["claim_player_id"] == "espn:1"
    assert label("Other Garcia (out) and Test Garcia (available)")["player_ids"] == "espn:1|espn:2"


def test_duplicate_and_cluster_boundaries():
    start = utc("2025-04-02T10:00:00Z")
    rows = [dict(label("Test Garcia out tonight"), post_id=str(i),
                 observable_utc=iso(start + timedelta(minutes=mins)))
            for i, mins in enumerate([0, 30, 61, 360, 361])]
    rows[1]["text_excerpt"] += " https://example.invalid/x"
    rows.append(dict(rows[1], query="second"))
    rows.append(dict(rows[0], post_id="different", availability_claim="available",
                     text_excerpt="Test Garcia available"))
    annotate(rows[::-1])
    assert rows[1]["duplicate_of"] == rows[5]["duplicate_of"] == "0"
    assert not rows[2]["near_duplicate"]
    assert rows[0]["cluster_id"] == rows[3]["cluster_id"]
    assert rows[0]["cluster_id"] != rows[4]["cluster_id"]
    assert rows[0]["cluster_id"] != rows[6]["cluster_id"]


def test_reddit_offline_only():
    row = dict(subreddit="nba", name="t3_test", title="synthetic", created_utc=1740000000,
               url="https://example.invalid", author_id="fake")
    submission = normalize_record(row)
    assert submission["post_id"] == "reddit:t3_test"
    assert submission["query"] == "nba/new"
    assert submission["observable_utc"] == submission["created_utc"]
    comment = normalize_record(dict(row, name="t1_reply", link_id="t3_test", body="example"))
    assert comment["query"] == "nba/comments/test"
    assert normalize_record(dict(row, edited=True)) is None


@pytest.mark.parametrize("body,status", [
    # back-to-back: a late post about yesterday's game lands in this game's window
    ('Test Garcia (knee) ruled out Tuesday. Garcia has been ruled out for Tuesday"s game against the Pistons.', "none"),
    ("Test Garcia will not play Friday vs Pistons", "none"),
    ("Test Garcia will return tonight vs. Nets", "none"),
    # this game's day or opponent, or past games mentioned in passing, keep the claim
    ("Test Garcia ruled out Wednesday", "out"),
    ("Test Garcia is out tonight vs Magic; he left Monday's game vs Nets early", "out"),
    ("Test Garcia is questionable against the Magic, status for Friday vs Pistons unclear", "questionable"),
    ("Test Garcia is out tonight with the injury he suffered against the Pacers on Saturday", "out"),
])
def test_claim_about_another_game(body, status):
    assert label(body)["availability_claim"] == status
