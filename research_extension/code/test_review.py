"""Timing, pair alignment and replication tests for the professor-review checks."""

import numpy as np
import pandas as pd
from pilot_collect import OUT
from review_platforms import SEEDS, rate_and_sample, support
from review_senate import DEST, HOUR, SOCIAL, add_controls


def fixture():
    parts = []
    for i, s in enumerate(["Alaska", "Michigan", "Texas"], 1):
        t = pd.date_range("2026-10-20", periods=48, freq="h", tz="UTC")
        x = np.arange(len(t), dtype=float) * i
        f = pd.DataFrame({"slug": s, "cutoff": t, "logit_p": x, "dlogit_lag0": float(i)})
        for k in SOCIAL:
            f[k] = np.log1p(x)
        parts.append(f)
    return pd.concat(parts, ignore_index=True)


def test_negatives_and_controls():
    d = add_controls(fixture())
    row = d[(d.slug == "Michigan")].iloc[30]
    assert row.other_one == 2 and row.other_six == 12 and row.own_six == 12
    assert np.isclose(row.volatility, np.sqrt(24))
    assert np.isclose(row.old_log_posts, np.log1p(12))
    assert np.isclose(row.wrong1_log_posts, np.log1p(90))
    assert np.isclose(row.wrong2_log_posts, np.log1p(30))
    assert np.isclose(row.topic_rate, 60 / 61)
    assert d.groupby("slug").old_net.count().eq(24).all()


def test_no_future_impact():
    x = fixture()
    y = add_controls(x)
    cutoff = x.cutoff.min() + 30 * HOUR
    x.loc[x.cutoff > cutoff, ["logit_p", "dlogit_lag0", *SOCIAL]] = 12.3
    z = add_controls(x)
    pd.testing.assert_frame_equal(y[y.cutoff <= cutoff], z[z.cutoff <= cutoff])


def test_only_train_activity_controls_thinning():
    meta = pd.DataFrame({"fit": [True, False]}, index=["a", "b"])
    p = pd.DataFrame(
        {
            "slug": ["a", "a", "a", "b", "b"],
            "minute": [1] * 5,
            "id": list("ABCDE"),
            "site": ["Bluesky", "Bluesky", "Mastodon", "Bluesky", "Mastodon"],
            "author": list("ABCDE"),
        }
    )
    m = pd.DataFrame({"slug": ["a", "b"], "minute": [1, 1], "in_game": True})
    assert rate_and_sample(p, meta, m)[0] == rate_and_sample(p.iloc[:-1], meta, m)[0] == 0.5
    assert support(m.iloc[1:], p, 1, "validation")["shared_minutes"] == 1
    assert support(m.iloc[1:], p.iloc[:-1], 1, "validation")["shared_minutes"] == 0


def test_published_pairs_and_replay():
    data = pd.read_csv(DEST / "senate_horizons.csv")
    offsets = pd.read_csv(DEST / "senate_offsets.csv")
    for (search, h), g in offsets.groupby(["search", "hours"]):
        assert len(g) == h
        fixed = data[
            (data.search == search)
            & (data.hours == h)
            & (data.scheme == "original")
            & (data.model == "full")
            & (data.reference == "market")
        ].iloc[0]
        assert g.n.sum() == fixed.n
        assert np.isclose(np.average(g.rmse**2, weights=g.n), fixed.rmse**2)
    d = pd.read_csv(DEST / "nba_draws.csv")
    reference = pd.read_csv(OUT / "platform_expanded.csv")
    for (mode, h, site), g in d[(d.seed > 0)].groupby(["mode", "minutes", "model"]):
        assert sorted(g.seed) == list(SEEDS)
        if mode == "matched":
            target = reference[
                (reference["mode"] == "matched")
                & (reference.horizon == h)
                & (reference.model == site)
                & (reference.reference == "M2")
            ].iloc[0]
            assert np.isclose(g.iloc[0].rmse, target.rmse)
    for frame in [data, offsets, d, pd.read_csv(DEST / "senate_controls.csv")]:
        np.testing.assert_allclose(frame.rmse_gain, 100 * (1 - frame.rmse / frame.rmse_base), atol=1e-9)
