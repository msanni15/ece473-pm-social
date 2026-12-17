"""Contract tests. Both halves of the team run these before merging: `python -m pytest product/tests`."""
import sys
from pathlib import Path

import pandas as pd
import pytest

PRODUCT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PRODUCT))
import contract  # noqa: E402

FIX = PRODUCT / "fixtures"


@pytest.mark.parametrize("table", sorted(contract.SCHEMAS))
def test_fixture_matches_contract(table):
    df = contract.read(FIX / f"{table}.csv", table)
    assert len(df) > 0
    assert list(df.columns) == list(contract.SCHEMAS[table])


def _fx(table):
    return pd.read_csv(FIX / f"{table}.csv", dtype=str, keep_default_na=False, na_values=[""])


def test_naive_timestamp_rejected():
    df = _fx("social_posts")
    df.loc[0, "observable_utc"] = "2025-11-01 21:12:03"
    assert any("observable_utc" in e for e in contract.validate(df, "social_posts"))


def test_failed_window_with_zero_rejected():
    df = _fx("collection_windows")
    df.loc[df.status == "failed", "n_items"] = "0"
    assert any("missing is not zero" in e for e in contract.validate(df, "collection_windows"))


def test_bad_team_and_game_id_rejected():
    df = _fx("games")
    df.loc[0, "home"] = "xyz"
    df.loc[1, "game_id"] = "nba-lal-den-25-11-2"
    errs = contract.validate(df, "games")
    assert any("games.home" in e for e in errs) and any("games.game_id" in e for e in errs)


def test_unknown_column_and_enum_rejected():
    df = _fx("social_posts")
    df["sentiment"] = "x"
    df.loc[0, "platform"] = "x_twitter"
    errs = contract.validate(df, "social_posts")
    assert any("unexpected columns" in e for e in errs) and any("platform" in e for e in errs)


def test_long_excerpt_rejected():
    df = _fx("social_posts")
    df.loc[0, "text_excerpt"] = "a" * 281
    assert any("280" in e for e in contract.validate(df, "social_posts"))


def test_duplicate_key_rejected():
    df = _fx("trades")
    df = pd.concat([df, df.iloc[[0]]])
    assert any("duplicate" in e for e in contract.validate(df, "trades"))


def test_probability_bounds():
    df = _fx("market_prices")
    df.loc[0, "price"] = "1.2"
    df.loc[2, "bid"] = "0.5"  # bid above ask 0.38
    errs = contract.validate(df, "market_prices")
    assert any("market_prices.price" in e for e in errs) and any("bid above ask" in e for e in errs)
