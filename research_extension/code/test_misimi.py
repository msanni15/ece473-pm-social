"""Unit tests use no external data or holdout outcomes."""

import numpy as np
import pandas as pd
import pilot_platforms as platforms
import pilot_politics as pol
import pytest
import rx_framework as fw


def test_allowlist():
    d = platforms.manifest()
    assert set(d.split) == {"development", "validation"}
    assert len(d) == 149 and d.game_date_local.max() == "2026-11-10"


def test_trade_direction_carry_and_edge():
    times = pol.START + pd.to_timedelta([3, 59, 60, 190], unit="s")
    tr = pd.DataFrame(
        {
            "ts": times,
            "outcome": ["Yes", "No", "No", "Yes"],
            "price": [0.53, 0.3, 0.45, 0.6],
            "side": ["BUY", "SELL", "BUY", "SELL"],
            "size": [10] * 4,
        }
    )
    p = pd.DataFrame(
        {
            "ts": times,
            "uri": list("abcd"),
            "author": list("xyxz"),
            "side": [1, 0, -1, 1],
            "topic": 0,
            "tone": 0,
            "novel": 1,
            "source": 0,
        }
    )
    d = pol.bars("Texas", tr, p, None, "1min")
    np.testing.assert_allclose(d.level[:4], [0.7, 0.55, 0.55, 0.6])
    np.testing.assert_allclose(d.flow[:4], [8.3 / 9.3, -4.5 / 5.5, 0, -6 / 7])
    np.testing.assert_allclose(d.log_posts[:4], np.log1p([2, 1, 0, 1]))
    np.testing.assert_allclose(d.net[:4], [1 / 3, -0.5, 0, 0.5])
    assert d.stale.iloc[2] > d.stale.iloc[1]
    assert d.cutoff.iloc[0] == times[2]
    # A future change must leave the entire earlier feature vector untouched.
    tr.loc[3, "price"] = 0.02
    p.loc[3, "side"] = -1
    changed = pol.bars("Texas", tr, p, None, "1min")
    pd.testing.assert_frame_equal(d.iloc[:3], changed.iloc[:3])


def test_observable_time_and_relevance(monkeypatch):
    start = pol.START
    times = [start, start + pd.Timedelta("1h"), pol.END, start]
    raw = pd.DataFrame(
        {
            "uri": ["a", "b", "c", "d"],
            "author": ["x"] * 4,
            "text": ["James Talarico wins", "Ken Paxton", "Texas Senate", "unrelated"],
            "created": [start, start, start, start],
            "indexed": times,
            "links": [[]] * 4,
        }
    )
    monkeypatch.setattr(pd, "read_parquet", lambda _: raw.copy())
    p, _ = pol.posts("Texas")
    assert list(p.uri) == ["a", "b"] and list(p.ts) == times[:2]
    assert list(p.side) == [1, -1] and p.tone.iloc[0] == 1
    assert pol.source(["https://apnews.com.evil.example"]) == 0
    assert pol.source(["https://www.apnews.com/story"]) == 1


@pytest.mark.parametrize("h", [1, 6, 24])
def test_label_purge(h):
    t = pd.date_range(pol.START, pol.END, freq="1h", inclusive="right")
    d = pd.DataFrame({"cutoff": t, "logit_p": np.arange(len(t)), "slug": "Texas"})
    fit, val = pol.partition(d, pd.Timedelta("1h"), h, ["logit_p"])
    assert fit.y.eq(h).all() and val.y.eq(h).all()
    assert fit.cutoff.max() + pd.Timedelta(hours=h) == val.cutoff.min() == pol.SPLIT
    assert val.cutoff.max() + pd.Timedelta(hours=h) == pol.END


def test_equal_volume_and_lags():
    t = pd.date_range("2026-10-23", periods=3, freq="min", tz="UTC")
    d = pd.DataFrame({"slug": ["a"] * 3 + ["b"] * 3, "minute": list(t) * 2, "bsky_ok": True})
    p = pd.DataFrame(
        {
            "slug": "a",
            "minute": [t[0], t[0], t[0], t[1]],
            "site": ["Bluesky", "Bluesky", "Mastodon", "Bluesky"],
            "id": list("abcd"),
            "author": list("xyzw"),
            "side": [1, -1, 1, 1],
        }
    )
    matched = platforms.match(p)
    assert len(matched) == 2 and matched.site.nunique() == 2 and matched.minute.eq(t[0]).all()
    pd.testing.assert_frame_equal(matched, platforms.match(p.iloc[::-1]))
    frame, _ = platforms.design(d, matched)
    assert frame.Mastodon_lag.iloc[1] == 0.5 and np.isnan(frame.Mastodon_lag.iloc[3])
    assert (frame.Mastodon_n == frame.Bluesky_n).all()


def test_metric_sign_and_probability_scale():
    d = pd.DataFrame(
        {"slug": "x", "y": [1.0, 0.0], "logit_p": [0.0, 0.0], "market": 0.0, "model": [0.5, 0.0]}
    )
    m = pol.metrics(d, "model")
    assert m["rmse_gain"] == pytest.approx(50.0)
    assert m["prob_mae"] == pytest.approx((pol.expit(1) - pol.expit(0.5)) / 2)
    assert m["rmse_base"] == pytest.approx(np.sqrt(0.5))


def test_training_only_scaling():
    fit = pd.DataFrame({"x": [0, 1, 2], "y": [1, 2, 3]})
    val = pd.DataFrame({"x": [3, 4]})
    pred = fw.fit_predict(fit, val, ["x"], "y")
    val.loc[1, "x"] = 1e8
    assert pred[0] == pytest.approx(fw.fit_predict(fit, val, ["x"], "y")[0])
