"""Modular forecasting framework (Phase 1).

One code path builds every panel, feature set, target and comparison so later
experiments can add a single feature group while everything else stays fixed.

Feature groups follow the original study (src/pmsocial/ingame_models.py):
    MARKET      recent log-odds changes, trades, volume, signed order flow
    GAME        score margin (raw and time-scaled), points just scored, time left,
                ESPN win probability minus market price
    BSKY_ORIG   original Bluesky activity features (counts, abnormal attention,
                home/away imbalance and its lag, injury-keyword counts)
Models: M0 no change, M1 MARKET, M2 MARKET+GAME, M3 MARKET+GAME+BSKY_ORIG.

Statistical utilities: paired comparisons, whole-game / date-cluster bootstrap,
game-level sign-flip randomization p-values, Holm and Benjamini-Hochberg
corrections, block-shift placebo tests, coarsened matched control windows,
feature-group ablation and minimum-detectable-effect calculations.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

SEED = 473
DRAWS = 10_000
P_CLIP = 0.01

MARKET = [f"dlogit_lag{k}" for k in range(5)] + ["log_trades", "log_volume", "flow", "flow_lag1"]
GAME = ["score_diff", "score_diff_scaled", "pts_net", "pts_net_lag1", "time_left", "espn_gap"]
BSKY_ORIG = ["abn_away", "abn_home", "imbalance", "imbalance_lag1", "injury_away", "injury_home",
             "log_posts_away", "log_posts_home"]
BSKY_COUNTS = ["log_posts_home", "log_posts_away"]
MODELS = {"M0": None, "M1": MARKET, "M2": MARKET + GAME, "M3": MARKET + GAME + BSKY_ORIG}
HORIZONS = (1, 5, 15)


def logit(p):
    p = np.clip(p, P_CLIP, 1 - P_CLIP)
    return np.log(p / (1 - p))


def _slog(x):
    return np.sign(x) * np.log1p(np.abs(x))


# ----------------------------------------------------------------------------- panel
def build_panel(market: pd.DataFrame, social: pd.DataFrame | None, horizons=HORIZONS,
                price_col="p_home") -> pd.DataFrame:
    """market: one row per (slug, minute) on the full grid with exact in_game flags.

    social: (slug, minute, posts_home, posts_away, abn_home, abn_away, imbalance,
    injury_home, injury_away, bsky_ok) or None. Features at minute t use only data
    time-stamped inside or before minute t of the same game; targets use t+1..t+h.
    """
    df = market.copy()
    if price_col != "p_home":
        df["p_home"] = df[price_col]
    df["logit_p"] = logit(df.p_home)
    if social is not None:
        df = df.merge(social, on=["slug", "minute"], how="left", validate="one_to_one")
    df = df.sort_values(["slug", "minute"]).reset_index(drop=True)
    g = df.groupby("slug")
    df["dlogit"] = g.logit_p.diff()
    for h in horizons:
        df[f"y{h}"] = g.logit_p.shift(-h) - df.logit_p
        df.loc[~g.in_game.shift(-h).fillna(False).astype(bool), f"y{h}"] = np.nan
    for k in range(5):
        df[f"dlogit_lag{k}"] = g.dlogit.shift(k)
    df["log_trades"] = np.log1p(df.n_trades)
    df["log_volume"] = np.log1p(df.volume_usd)
    df["flow"] = _slog(df.flow_home)
    df["flow_lag1"] = df.groupby("slug").flow.shift(1)
    df["score_diff_scaled"] = df.score_diff / np.sqrt(df.sec_remaining + 60)
    df["pts_net"] = df.pts_home - df.pts_away
    df["pts_net_lag1"] = df.groupby("slug").pts_net.shift(1)
    df["time_left"] = df.sec_remaining / 2880
    df["espn_gap"] = logit(df.espn_wp_home) - df.logit_p
    if social is not None:
        df["log_posts_home"] = np.log1p(df.posts_home)
        df["log_posts_away"] = np.log1p(df.posts_away)
        df["imbalance_lag1"] = df.groupby("slug").imbalance.shift(1)
    return df


def model_rows(panel: pd.DataFrame, features: list[str], targets: list[str]) -> pd.DataFrame:
    """In-game rows with every listed feature and target observed (same rows for all models)."""
    df = panel[panel.in_game]
    return df.dropna(subset=list(dict.fromkeys(features + targets))).reset_index(drop=True)


# ----------------------------------------------------------------------------- fitting
def fit_predict(train: pd.DataFrame, test: pd.DataFrame, features: list[str] | None, target: str,
                estimator="ridge", alpha=1.0) -> np.ndarray:
    if not features:
        return np.zeros(len(test))
    reg = Ridge(alpha=alpha) if estimator == "ridge" else LinearRegression()
    model = make_pipeline(StandardScaler(), reg).fit(train[features], train[target])
    return model.predict(test[features])


def predict_models(train, test, models: dict, target, estimator="ridge"):
    out = test[["slug", "minute", target]].rename(columns={target: "y"}).copy()
    for name, feats in models.items():
        out[name] = fit_predict(train, test, feats, target, estimator)
    return out


# ----------------------------------------------------------------------------- inference
def _group_sums(err_a, err_b, groups, power):
    d = pd.DataFrame({"a": np.abs(err_a) ** power, "b": np.abs(err_b) ** power, "g": groups})
    s = d.groupby("g", sort=True)[["a", "b"]].sum()
    return s.a.to_numpy(), s.b.to_numpy(), s.index.to_numpy()


def bootstrap_change(err_a, err_b, groups, metric="rmse", draws=DRAWS, seed=SEED):
    """Paired cluster bootstrap of the % change in pooled RMSE (or MAE) of a vs b."""
    power = 2 if metric == "rmse" else 1
    a, b, _ = _group_sums(err_a, err_b, groups, power)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), size=(draws, len(a)))
    ratio = a[idx].sum(axis=1) / b[idx].sum(axis=1)
    change = 100 * ((np.sqrt(ratio) if power == 2 else ratio) - 1)
    lo, hi = np.quantile(change, [.025, .975])
    return float(lo), float(hi), float(change.std(ddof=1)), len(a)


def signflip_p(err_a, err_b, groups, metric="rmse", draws=DRAWS, seed=SEED):
    """Randomization p-value: per-game loss differences have random sign under H0."""
    power = 2 if metric == "rmse" else 1
    a, b, _ = _group_sums(err_a, err_b, groups, power)
    d = a - b
    obs = abs(d.sum())
    rng = np.random.default_rng(seed + 1)
    signs = rng.choice([-1.0, 1.0], size=(draws, len(d)))
    return float((np.abs((signs * d).sum(axis=1)) >= obs - 1e-12).mean())


def compare(pred: pd.DataFrame, a: str, b: str, dates: pd.Series | None = None, label=None) -> dict:
    """Paired comparison of model a against reference b on identical rows."""
    ea, eb = (pred[a] - pred.y).to_numpy(), (pred[b] - pred.y).to_numpy()
    games = pred.slug.to_numpy()
    rmse_a, rmse_b = np.sqrt(np.mean(ea ** 2)), np.sqrt(np.mean(eb ** 2))
    mae_a, mae_b = np.mean(np.abs(ea)), np.mean(np.abs(eb))
    lo, hi, se, n_games = bootstrap_change(ea, eb, games, "rmse")
    mlo, mhi, mse, _ = bootstrap_change(ea, eb, games, "mae")
    per_game = pd.DataFrame({"a": ea ** 2, "b": eb ** 2, "g": games}).groupby("g")[["a", "b"]].sum()
    row = {"model": a, "vs": b, "n_rows": len(pred), "n_games": n_games,
           "rmse_model": rmse_a, "rmse_ref": rmse_b, "rmse_change_pct": 100 * (rmse_a / rmse_b - 1),
           "rmse_ci_low": lo, "rmse_ci_high": hi, "rmse_boot_se": se,
           "p_signflip_rmse": signflip_p(ea, eb, games, "rmse"),
           "mae_model": mae_a, "mae_ref": mae_b, "mae_change_pct": 100 * (mae_a / mae_b - 1),
           "mae_ci_low": mlo, "mae_ci_high": mhi, "p_signflip_mae": signflip_p(ea, eb, games, "mae"),
           "games_improved": int((per_game.a < per_game.b).sum())}
    if dates is not None:
        dl, dh, _, nd = bootstrap_change(ea, eb, pred.slug.map(dates).to_numpy(), "rmse")
        row.update(date_ci_low=dl, date_ci_high=dh, n_dates=nd)
    if label:
        row = {**label, **row}
    return row


def holm(p):
    p = np.asarray(p, float)
    order = np.argsort(p)
    adj = np.empty(len(p))
    adj[order] = np.minimum(1, np.maximum.accumulate(p[order] * np.arange(len(p), 0, -1)))
    return adj


def benjamini_hochberg(p):
    p = np.asarray(p, float)
    n = len(p)
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    adj = np.empty(n)
    adj[order] = np.minimum(1, np.minimum.accumulate(ranked[::-1])[::-1])
    return adj


def mde(se, alpha=0.05, power=0.80):
    """Minimum detectable |% change| for a two-sided test with bootstrap SE `se`."""
    from scipy.stats import norm
    return float((norm.ppf(1 - alpha / 2) + norm.ppf(power)) * se)


# ----------------------------------------------------------------------------- designs
def placebo_shift(df: pd.DataFrame, cols: list[str], rng, min_shift=30):
    """Circularly shift `cols` within each game by a random offset >= min_shift minutes.

    Preserves each game's own autocorrelation and marginal distribution while breaking
    alignment with the market. Rows are assumed sorted by (slug, minute).
    """
    out = df.copy()
    for slug, idx in out.groupby("slug").indices.items():
        n = len(idx)
        if n <= 2 * min_shift:
            k = rng.integers(1, max(n, 2))
        else:
            k = rng.integers(min_shift, n - min_shift)
        out.loc[out.index[idx], cols] = np.roll(out.loc[out.index[idx], cols].to_numpy(), k, axis=0)
    return out


def placebo_test(train, test, base_feats, extra_feats, target, n=200, seed=SEED, estimator="ridge"):
    """Correctly timed extra features vs block-shifted placebos (shift applied to train and test)."""
    rng = np.random.default_rng(seed)
    base = fit_predict(train, test, base_feats, target, estimator)
    y = test[target].to_numpy()
    def pct(pred):
        return 100 * (np.sqrt(np.mean((pred - y) ** 2)) / np.sqrt(np.mean((base - y) ** 2)) - 1)
    actual = pct(fit_predict(train, test, base_feats + extra_feats, target, estimator))
    dist = []
    for _ in range(n):
        tr = placebo_shift(train, extra_feats, rng)
        te = placebo_shift(test, extra_feats, rng)
        dist.append(pct(fit_predict(tr, te, base_feats + extra_feats, target, estimator)))
    dist = np.array(dist)
    return {"actual_change_pct": actual, "placebo_mean": float(dist.mean()),
            "placebo_q025": float(np.quantile(dist, .025)), "placebo_q975": float(np.quantile(dist, .975)),
            "p_placebo_le_actual": float((dist <= actual).mean()), "n_placebo": n}


def matched_controls(df: pd.DataFrame, treated: pd.Series, match_on: dict, seed=SEED, ratio=1):
    """Coarsened exact matching of treated minutes to untreated minutes in other strata cells.

    match_on: {column: bins (list of edges) or None for exact categorical}. Returns the
    treated and matched control row indices (controls drawn without replacement where possible).
    """
    keys = []
    for col, bins in match_on.items():
        keys.append(df[col].astype(str) if bins is None else pd.cut(df[col], bins, include_lowest=True).astype(str))
    cell = pd.Series(list(zip(*keys)), index=df.index).astype(str)
    rng = np.random.default_rng(seed)
    t_idx, c_idx = [], []
    pool = {k: list(v) for k, v in df[~treated].groupby(cell[~treated]).groups.items()}
    for i in df.index[treated]:
        cands = pool.get(cell[i], [])
        if len(cands) >= ratio:
            pick = rng.choice(len(cands), size=ratio, replace=False)
            chosen = [cands[j] for j in pick]
            for j in sorted(pick, reverse=True):
                cands.pop(j)
            t_idx.append(i)
            c_idx.extend(chosen)
    return np.array(t_idx), np.array(c_idx)


def ablation(train, test, base_feats, groups: dict, target, estimator="ridge"):
    """Add-one and drop-one feature-group ablation relative to base_feats (pooled RMSE)."""
    y = test[target].to_numpy()
    def rmse(feats):
        return float(np.sqrt(np.mean((fit_predict(train, test, feats, target, estimator) - y) ** 2)))
    base = rmse(base_feats)
    allf = base_feats + [c for v in groups.values() for c in v]
    full = rmse(allf)
    rows = []
    for name, cols in groups.items():
        add = rmse(base_feats + cols)
        drop = rmse([c for c in allf if c not in cols])
        rows.append({"group": name, "add_one_change_pct": 100 * (add / base - 1),
                     "drop_one_change_pct_vs_full": 100 * (drop / full - 1)})
    return pd.DataFrame(rows)
