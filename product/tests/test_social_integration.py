"""End to end: Misimi's social code (post -> Matcher.label -> dedup.annotate, window) feeds Alicia's join
(ledger/social_join) and the analysis rule (stats/event_moves.first_social). Synthetic posts, no network."""
import sys
from pathlib import Path

import pandas as pd

P = Path(__file__).resolve().parents[1]
for sub in ("ledger", "stats", "app", "", "collectors/official", "collectors/reference"):
    sys.path.insert(0, str(P / sub))
sys.path.insert(0, str(P.parent / "src"))

from product.collectors.social.common import post, window  # noqa: E402
from product.social.dedup import annotate  # noqa: E402
from product.social.match import Matcher  # noqa: E402
import social_join  # noqa: E402
from event_moves import first_social  # noqa: E402

GAME = {"game_id": "nba-bos-nyk-2025-01-10", "away": "bos", "home": "nyk", "tipoff_utc": "2025-01-11T00:30:00Z"}
ROSTER = [{"player_id": "espn:1", "team": "nyk", "name": "Jordan Doe", "name_normalized": "jordan doe", "aliases": ""},
          {"player_id": "espn:2", "team": "bos", "name": "Sam Roe", "name_normalized": "sam roe", "aliases": ""}]
T_OFF = pd.Timestamp("2025-01-10T21:30:00Z")


def _posts():
    m = Matcher(GAME, ROSTER)
    raw = [("bluesky", "a", "2025-01-10T20:00:00Z", "Knicks: Jordan Doe (ankle) is out tonight vs Celtics"),
           ("bluesky", "b", "2025-01-10T20:05:00Z", "Knicks: Jordan Doe (ankle) is out tonight vs Celtics!"),   # repeat
           ("reddit", "c", "2025-01-10T19:00:00Z", "Knicks say Jordan Doe is available tonight vs Celtics"),  # wrong direction
           ("bluesky", "d", "2025-01-09T12:00:00Z", "Knicks: Jordan Doe is out tonight vs Celtics")]             # > 24 h before
    rows = []
    for plat, nid, ts, text in raw:
        r = post(plat, nid, f"https://x/{nid}", f"did:{nid}", "", ts, ts, text)
        r = m.label(r)
        for q in ("player:jordan doe", "team:knicks"):            # same post found by two searches
            rows.append(dict(r, query=q, run_id=f"{plat}-{GAME['game_id']}"))
    annotate(rows)
    return pd.DataFrame([{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]).astype(str)


def _windows(status="ok"):
    return pd.DataFrame([window(f"{p}-{GAME['game_id']}", p, "q", "2025-01-10T00:30:00Z", GAME["tipoff_utc"], status, 1)
                         for p in ("bluesky", "reddit")]
                        + [window(f"kalshi-{GAME['game_id']}", "kalshi", "KX", "2025-01-10T00:30:00Z", GAME["tipoff_utc"], "ok", 9)])


def test_her_labels_reach_the_join_and_agree_with_the_analysis_rule():
    soc = _posts()
    assert set(soc[soc.post_id == "bluesky:a"].availability_claim) == {"out"}
    assert set(soc[soc.post_id == "bluesky:a"].claim_player_id) == {"espn:1"}
    cov = social_join.coverage(_windows())
    assert cov == {GAME["game_id"]: {"bluesky": "complete", "reddit": "complete"}}   # Kalshi ignored (market)
    out = social_join.event_social(soc, cov, GAME["game_id"], "espn:1", -1, T_OFF)
    t_soc = first_social(soc, "espn:1", -1, T_OFF - pd.Timedelta(hours=24), T_OFF + pd.Timedelta(minutes=30))
    assert pd.Timestamp(out["first_observable_utc"]) == t_soc == pd.Timestamp("2025-01-10T20:00:00Z")
    assert out["social_first"] is True and out["lead_minutes"] == 90.0
    assert out["n_posts"] == 2            # a and b, each counted once although found by two queries
    assert out["n_news_items"] == 1       # her cluster rule groups the repeat
    assert out["first_platform"] == "bluesky"
    assert "not first on the internet" in out["basis"]


def test_uncovered_game_is_missing_not_zero_and_partial_coverage_is_flagged():
    soc = _posts()
    assert social_join.event_social(soc, {}, GAME["game_id"], "espn:1", -1, T_OFF)["missing"] == "not_collected"
    cov = social_join.coverage(_windows("failed"))
    assert cov[GAME["game_id"]] == {"bluesky": "partial", "reddit": "partial"}


def test_kalshi_home_series():
    import export_v1
    px = pd.DataFrame([{"venue": "kalshi", "game_id": "g", "outcome_team": "bos", "ts_utc": "2025-01-10T20:00:00Z", "price": "0.4"},
                       {"venue": "polymarket", "game_id": "g", "outcome_team": "nyk", "ts_utc": "2025-01-10T20:00:00Z", "price": "0.9"}])
    s = export_v1.kalshi_home(px, "g", "nyk")
    assert list(s.round(3)) == [0.6]      # 1 - away, and Polymarket rows never mixed in


def test_windows_without_their_post_shard_are_not_coverage(tmp_path):
    (tmp_path / "bluesky" / "2024-25").mkdir(parents=True)
    (tmp_path / "bluesky" / "2024-25" / "2025-02.csv.gz").write_bytes(b"")
    present = social_join.post_months(tmp_path)
    assert present == {("bluesky", "2025-02")}
    assert social_join.coverage(_windows(), present) == {}          # game is in 2025-01: posts not imported
    assert social_join.coverage(_windows(), {("bluesky", "2025-01")}) == {GAME["game_id"]: {"bluesky": "complete"}}


def test_game_clusters_confirmation_states():
    soc = _posts()
    off = pd.DataFrame([{"event_id": "e1", "player_id": "espn:1", "status_after": "out",
                         "report_ts_utc": "2025-01-10T21:30:00Z", "is_initial_listing": "False"}])
    cl = social_join.game_clusters(soc, off)
    out_cl = [c for c in cl if c["claim"] == "out"]
    assert len(out_cl) == 2                   # the in-window pair (a, b) and the day-old post d (>6 h apart)
    pair = [c for c in out_cl if c["first_observable_utc"] == "2025-01-10T20:00:00.000Z"
            or c["first_observable_utc"].startswith("2025-01-10T20:00")][0]
    assert pair["status"] == "confirmed_later" and pair["lead_minutes"] == 90.0 and pair["n_posts"] == 2
    avail = [c for c in cl if c["claim"] == "available"][0]
    assert avail["status"] == "contradicted"  # official said out after the 'available' post
    later = pd.DataFrame([{"event_id": "e0", "player_id": "espn:1", "status_after": "out",
                           "report_ts_utc": "2025-01-10T18:00:00Z", "is_initial_listing": "True"}])
    assert {c["status"] for c in social_join.game_clusters(soc, later) if c["claim"] == "out"} >= {"already_official"}


def test_player_subset_gives_same_answer_as_full_table():
    soc = _posts()
    cov = social_join.coverage(_windows())
    sub = soc[soc.claim_player_id == "espn:1"]
    assert social_join.event_social(soc, cov, GAME["game_id"], "espn:1", -1, T_OFF) == \
        social_join.event_social(sub, cov, GAME["game_id"], "espn:1", -1, T_OFF)
    empty = social_join.event_social(soc.iloc[0:0], cov, GAME["game_id"], "espn:9", -1, T_OFF)
    assert empty["social_first"] is False and empty["missing"] is None


def test_claim_rule_repeating_old_status_is_not_news():
    """Spec §4 claim rule: for questionable -> out, a 'questionable' post was already public, so it is neither
    social-first news of the change nor 'confirmed later' by it; 'out' and 'doubtful' posts are."""
    from event_moves import claim_beyond
    assert not claim_beyond("questionable", -1, "questionable")
    assert claim_beyond("out", -1, "questionable") and claim_beyond("doubtful", -1, "questionable")
    assert claim_beyond("questionable", -1, "available")          # available -> questionable: news
    assert claim_beyond("questionable", 1, "out") and not claim_beyond("out", 1, "out")
    t = pd.Timestamp("2025-01-10T20:00:00Z")
    soc = pd.DataFrame([{"post_id": "q", "claim_player_id": "espn:1", "relevance_pass": "true", "platform": "bluesky",
                         "availability_claim": "questionable", "observable_utc": "2025-01-10T15:00:00Z"}])
    assert pd.isna(first_social(soc, "espn:1", -1, t - pd.Timedelta(hours=24), t, before="questionable"))
    assert first_social(soc, "espn:1", -1, t - pd.Timedelta(hours=24), t, before="available") == pd.Timestamp("2025-01-10T15:00:00Z")


def test_cluster_repeating_official_status_is_already_official():
    posts = pd.DataFrame([{"post_id": "q", "cluster_id": "c1", "claim_player_id": "espn:1", "team": "bos",
                           "relevance_pass": "true", "platform": "bluesky", "availability_claim": "questionable",
                           "observable_utc": "2025-01-10T16:00:00Z", "url": "u", "text_excerpt": "x",
                           "near_duplicate": "false", "duplicate_of": ""}])
    off = pd.DataFrame([
        {"event_id": "e0", "player_id": "espn:1", "status_before": "not_listed", "status_after": "questionable",
         "report_ts_utc": "2025-01-10T12:00:00Z"},
        {"event_id": "e1", "player_id": "espn:1", "status_before": "questionable", "status_after": "out",
         "report_ts_utc": "2025-01-10T21:30:00Z"}])
    c = social_join.game_clusters(posts, off)[0]
    assert c["status"] == "already_official" and c["official_event_id"] == "e0"


def test_post_about_another_game_never_counts_and_lookback_starts_at_searched_window():
    from event_moves import social_window
    t_off, tip = pd.Timestamp("2025-01-10T22:00:00Z"), pd.Timestamp("2025-01-11T00:30:00Z")
    lo, hi = social_window(t_off, tip)
    assert lo == tip - pd.Timedelta(hours=24) and hi == t_off + pd.Timedelta(minutes=30)
    soc = pd.DataFrame([
        {"post_id": "prev", "game_id": "nba-bos-nyk-2025-01-09", "claim_player_id": "espn:1", "relevance_pass": "true",
         "platform": "bluesky", "availability_claim": "out", "observable_utc": "2025-01-10T12:00:00Z"},
        {"post_id": "early", "game_id": "g", "claim_player_id": "espn:1", "relevance_pass": "true",
         "platform": "bluesky", "availability_claim": "out", "observable_utc": "2025-01-09T23:00:00Z"},
        {"post_id": "ok", "game_id": "g", "claim_player_id": "espn:1", "relevance_pass": "true",
         "platform": "bluesky", "availability_claim": "out", "observable_utc": "2025-01-10T18:00:00Z"}])
    assert first_social(soc, "espn:1", -1, lo, hi, before="questionable", game_id="g") == pd.Timestamp("2025-01-10T18:00:00Z")


def _range_windows(status_feb="ok", gap=False):
    """Reddit-style month windows: one per subreddit per month."""
    rows = []
    for q in ("nba/new", "lakers/new"):
        rows.append({"run_id": "reddit-archive-2025-01", "platform": "reddit", "query": q,
                     "window_start_utc": "2025-01-01T00:00:00Z",
                     "window_end_utc": "2025-01-31T12:00:00Z" if gap and q == "lakers/new" else "2025-02-01T00:00:00Z",
                     "status": "ok", "n_items": "5"})
        rows.append({"run_id": "reddit-archive-2025-02", "platform": "reddit", "query": q,
                     "window_start_utc": "2025-02-01T00:00:00Z", "window_end_utc": "2025-03-01T00:00:00Z",
                     "status": status_feb if q == "nba/new" else "ok", "n_items": "5"})
    return pd.DataFrame(rows)


def test_month_windows_cover_a_game_only_if_every_source_spans_its_social_window():
    games = pd.DataFrame({"game_id": ["nba-lal-bos-2025-01-15", "nba-lal-bos-2025-02-01"],
                          "tipoff_utc": ["2025-01-16T00:30:00Z", "2025-02-01T20:00:00Z"]})
    cov = social_join.coverage(_range_windows(), None, games)
    assert cov["nba-lal-bos-2025-01-15"] == {"reddit": "complete"}
    assert cov["nba-lal-bos-2025-02-01"] == {"reddit": "complete"}     # lookback spans two monthly windows
    # a failed February window touching the second game's span makes it partial; the January game is unaffected
    cov = social_join.coverage(_range_windows(status_feb="failed"), None, games)
    assert cov["nba-lal-bos-2025-02-01"] == {"reddit": "partial"} and cov["nba-lal-bos-2025-01-15"] == {"reddit": "complete"}
    # a gap in one subreddit's windows inside the span makes it partial
    cov = social_join.coverage(_range_windows(gap=True), None, games)
    assert cov["nba-lal-bos-2025-02-01"] == {"reddit": "partial"}
    # without games, range runs are ignored rather than misread as game ids
    assert social_join.coverage(_range_windows()) == {}


def test_month_windows_need_the_post_shard_too():
    games = pd.DataFrame({"game_id": ["nba-lal-bos-2025-01-15"], "tipoff_utc": ["2025-01-16T00:30:00Z"]})
    assert social_join.coverage(_range_windows(), {("bluesky", "2025-01")}, games) == {}
    assert social_join.coverage(_range_windows(), {("reddit", "2025-01")}, games) == {"nba-lal-bos-2025-01-15": {"reddit": "complete"}}
