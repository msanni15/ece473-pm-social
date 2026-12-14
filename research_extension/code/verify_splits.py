"""Verification 1: chronological splits, observation counts, overlap, core-110 assignment.

Test games are only COUNTED here (rows with every feature and target available);
no model is fitted or scored on them.
"""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

import rx_common as rx
import rx_data as dd
import rx_framework as fw

EXP = dd.EXP
OUT = rx.EXT / "results/phase1/verification"
OUT.mkdir(parents=True, exist_ok=True)
FEATS = fw.MARKET + fw.GAME + fw.BSKY_ORIG

man = pd.read_csv(EXP / "split_manifest.csv")
elig = pd.read_csv(EXP / "games_eligibility.csv").set_index("slug")
core = set(pd.read_csv(rx.EXT / "data/processed/fresh_holdout/selected_games.csv").slug)
orig66 = set(dd.original_games().slug)
res = {}

# --- manifest integrity
import hashlib
res["manifest_sha256_now"] = hashlib.sha256((EXP / "split_manifest.csv").read_bytes()).hexdigest()
res["manifest_sha256_frozen"] = json.loads((EXP / "split_manifest.json").read_text())["sha256_split_manifest_csv"]
res["manifest_unchanged"] = res["manifest_sha256_now"] == res["manifest_sha256_frozen"]

# --- reconciliation of counts
res["candidates_total"] = int(len(man))
res["candidates_by_date_rule"] = {"<=2026-11-10": int((man.game_date_local <= "2026-11-10").sum()),
                                  ">=2026-11-11": int((man.game_date_local >= "2026-11-11").sum())}
res["original66_all_dated_before_nov11"] = bool(man[man.slug.isin(orig66)].game_date_local.max() <= "2026-11-10")
res["original66_all_in_development"] = bool((man[man.slug.isin(orig66)].split == "development").all())
res["development_equals_original66"] = set(man[man.split == "development"].slug) == orig66
res["core110_in_manifest"] = int(man.slug.isin(core).sum())
res["core110_by_split"] = man[man.slug.isin(core)].split.value_counts().to_dict()
res["core110_missing_from_universe"] = sorted(core - set(man.slug))
res["core110_ineligible"] = man[man.slug.isin(core) & ~man.eligible_social].slug.tolist()
res["core110_overlap_with_original66"] = sorted(core & orig66)

# --- observations per split (counts only)
m = pd.read_parquet(EXP / "market_minute.parquet")
m["minute"] = rx.utc(m.minute)
m["game_start_utc"] = m.slug.map(dd.candidates().set_index("slug").game_start_utc)
posts = pd.read_parquet(EXP / "bluesky_posts_std.parquet")
wins = pd.read_parquet(EXP / "bluesky_windows_std.parquet")
rows = []
for sp in ("development", "validation", "test"):
    g = man[(man.split == sp) & man.eligible_social]
    s = set(g.slug)
    mm = m[m.slug.isin(s)]
    cov = dd.std_coverage(wins[wins.slug.isin(s)], mm[["slug", "minute"]])
    soc = dd.social_minutes(posts[posts.slug.isin(s) & posts.retained], mm, "observable_at", cov)
    panel = fw.build_panel(mm, soc)
    r = {"split": sp, "games_candidates": int((man.split == sp).sum()), "games_eligible": len(g),
         "first_date": g.game_date_local.min(), "last_date": g.game_date_local.max(),
         "n_dates": int(g.game_date_local.nunique()),
         "first_tip_utc": str(elig.loc[list(s), "tip_utc"].min()), "last_final_play_utc": str(elig.loc[list(s), "final_play_utc"].max()),
         "in_game_minutes": int(panel.in_game.sum())}
    for h in fw.HORIZONS:
        r[f"model_rows_h{h}"] = int(len(fw.model_rows(panel, FEATS, [f"y{h}"])))
    r["core110_games"] = int(g.slug.isin(core).sum())
    rows.append(r)
obs = pd.DataFrame(rows)
obs.to_csv(OUT / "split_observations.csv", index=False)

# --- chronological overlap
dates = {sp: set(man[(man.split == sp) & man.eligible_social].game_date_local) for sp in ("development", "validation", "test")}
res["shared_dates_dev_val"] = len(dates["development"] & dates["validation"])
res["shared_dates_dev_test"] = len(dates["development"] & dates["test"])
res["shared_dates_val_test"] = len(dates["validation"] & dates["test"])
last_val_final = pd.to_datetime(elig.loc[man[(man.split != "test") & man.eligible_social].slug, "final_play_utc"], utc=True).max()
first_test_tip = pd.to_datetime(elig.loc[man[(man.split == "test") & man.eligible_social].slug, "tip_utc"], utc=True).min()
res["last_nontest_final_play_utc"] = str(last_val_final)
res["first_test_tip_utc"] = str(first_test_tip)
res["test_strictly_after_dev_and_val"] = bool(first_test_tip > last_val_final)
# same-day dev/val games: any validation game whose window overlaps a development game's window?
ev = elig.loc[man[man.eligible_social].slug, ["tip_utc", "final_play_utc"]].copy()
ev["split"] = man.set_index("slug").loc[ev.index, "split"]
ev[["tip_utc", "final_play_utc"]] = ev[["tip_utc", "final_play_utc"]].apply(pd.to_datetime, utc=True)
dv = ev[ev.split == "development"]; vv = ev[ev.split == "validation"]
overl = sum(((vv.tip_utc.values[:, None] < dv.final_play_utc.values[None, :]) &
             (vv.final_play_utc.values[:, None] > dv.tip_utc.values[None, :])).any(axis=1))
res["validation_games_overlapping_in_time_with_a_development_game"] = int(overl)

# --- code audit: which scripts read test games and for what
code_dir = rx.EXT / "code"
audit = []
for f in sorted(code_dir.glob("*.py")):
    t = f.read_text()
    audit.append({"script": f.name,
                  "reads_expanded_data": "market_minute.parquet" in t or "per_game" in t or "games_eligibility" in t,
                  "fits_or_scores_models": bool(re.search(r"predict_models|fit_predict|compare\(", t)) and f.name not in ("rx_framework.py", "test_rx_framework.py"),
                  "restricts_to_dev_val": "development" in t and "validation" in t,
                  "asserts_no_test": "test games must not be modelled" in t})
audit = pd.DataFrame(audit)
audit.to_csv(OUT / "code_audit_test_usage.csv", index=False)
(OUT / "split_verification.json").write_text(json.dumps(res, indent=2, default=str))
print(json.dumps(res, indent=1, default=str))
print(obs.to_string(index=False))
print(audit.to_string(index=False))
