"""Streamlined human-validation samples (config/human_validation_sampling_protocol.json, frozen first).

Writes (all git-ignored except the manifest and the docs):
  review/human_validation/private/{alicia,misimi}/T1..T5_*.csv          core samples (identical rows and order)
  review/human_validation/private/optional/{alicia,misimi}/*.csv        optional ambiguous/consequential samples
  review_sealed/validation_v2/*.csv                                      automated labels, strata, design weights
  review/human_validation/sample_manifest.csv                            public: task, item_id, hashed item key only

Reads only data-preparation outputs (posts, authors, ESPN plays). Fits nothing; changes no feature or model.
"""
import hashlib
import json

import numpy as np
import pandas as pd

import rx_common as rx

PROTOCOL = rx.EXT / "config/human_validation_sampling_protocol.json"
PROTOCOL_SHA = "8982b6cb1692b6892990280e0028f8297303f9629d45bcf34eccc6759562a568"
HV = rx.EXT / "review/human_validation"
PRIV = HV / "private"
SEALED = rx.EXT / "review_sealed/validation_v2"
WHO = ("alicia", "misimi")
SEED = 473
CTX_RE = r"enters the game|injur|timeout|ejected|technical|official"


def url(uri):
    did, _, rkey = uri.replace("at://", "").split("/", 2)
    return f"https://bsky.app/profile/{did}/post/{rkey.split('/')[-1]}"


def h(s):
    return hashlib.sha256(str(s).encode()).hexdigest()[:16]


def rng():
    return np.random.default_rng(SEED)        # a fresh generator per task (protocol: seed 473)


def srs(df, n, g):
    n = min(n, len(df))
    return df.iloc[np.sort(g.choice(len(df), size=n, replace=False))]


def shuffle(df, g):
    return df.iloc[g.permutation(len(df))].reset_index(drop=True)


def largest_remainder(pop, total, minimum):
    base = {k: min(minimum, v) for k, v in pop.items()}
    rest = total - sum(base.values())
    share = {k: rest * v / sum(pop.values()) for k, v in pop.items()}
    alloc = {k: base[k] + int(np.floor(share[k])) for k in pop}
    for k in sorted(pop, key=lambda k: share[k] - np.floor(share[k]), reverse=True)[: total - sum(alloc.values())]:
        alloc[k] += 1
    return alloc


class Data:
    def __init__(self):
        c = pd.read_parquet(rx.EXT / "data/processed/social/posts_features.parquet")
        c["in_game"] = (c.observable_at >= c.tip_utc) & (c.observable_at <= c.final_play_utc)
        self.all = c
        self.u = c[c.in_game].drop_duplicates(["slug", "uri"]).sort_values(["slug", "observable_at", "uri"]).reset_index(drop=True)
        self.games = pd.read_csv(rx.EXT / "data/processed/expanded/candidate_games.csv").set_index("slug")
        ev = pd.read_parquet(rx.EXT / "data/processed/expanded/events.parquet")
        ev["ts"] = rx.utc(ev.ts)
        self.ev = ev
        self.authors = pd.read_parquet(rx.EXT / "data/processed/social/authors.parquet")

    def team(self, slug, side):
        return rx.TEAMS[self.games.loc[slug, side]][0]

    def espn(self, slug, t):
        e = self.ev[(self.ev.slug == slug) & self.ev.ts.between(t - pd.Timedelta(minutes=5), t + pd.Timedelta(minutes=2))]
        e = e[e.text.str.contains(CTX_RE, case=False, na=False)]
        return " | ".join(f"{x:%H:%M:%S} {y}" for x, y in zip(e.ts.head(5), e.text.head(5)))

    def post_cols(self, d, handle=False):
        out = pd.DataFrame({
            "game_date": d.slug.map(self.games.game_date_local).to_numpy(),
            "home_team": [self.team(s, "home") for s in d.slug], "away_team": [self.team(s, "away") for s in d.slug],
            "minutes_after_tip": ((d.observable_at - d.tip_utc).dt.total_seconds() / 60).round(1).to_numpy(),
            "text": d.text.str.replace("\n", " ", regex=False).to_numpy(), "post_url": d.uri.map(url).to_numpy()})
        if handle:
            out.insert(4, "author_handle", d.handle.to_numpy())
        return out


def write(task, core, labels, auto, key, opt=None, opt_auto=None, opt_labels=None):
    core = core.copy()
    for c in labels:
        core[c] = ""
    core["notes"] = ""
    for w in WHO:
        (PRIV / w).mkdir(parents=True, exist_ok=True)
        core.assign(annotator=w).to_csv(PRIV / w / f"{task}.csv", index=False)
    auto.to_csv(SEALED / f"{task}_automated.csv", index=False)
    man = pd.DataFrame({"task": task, "item_id": core.item_id, "item_key_sha256_16": key, "sample": "core"})
    if opt is not None:
        opt = opt.copy()
        for c in (opt_labels or labels):
            opt[c] = ""
        opt["notes"] = ""
        for w in WHO:
            (PRIV / "optional" / w).mkdir(parents=True, exist_ok=True)
            opt.assign(annotator=w).to_csv(PRIV / "optional" / w / f"{task}_optional.csv", index=False)
        opt_auto.to_csv(SEALED / f"{task}_optional_automated.csv", index=False)
        man = pd.concat([man, pd.DataFrame({"task": task, "item_id": opt.item_id, "item_key_sha256_16": opt_auto.pop("_key"),
                                            "sample": "optional"})])
    return man


def t1_content(D, spec):
    g = rng()
    u = D.u
    pop = u.content_category.value_counts().to_dict()
    alloc = largest_remainder(pop, spec["n"], 6)
    parts = [srs(u[u.content_category == k], n, g).assign(stratum=k, weight=pop[k] / n) for k, n in sorted(alloc.items())]
    s = shuffle(pd.concat(parts), g)
    s["item_id"] = [f"T1-{i:03d}" for i in range(1, len(s) + 1)]
    core = pd.concat([s[["item_id"]], D.post_cols(s)], axis=1)
    auto = s[["item_id", "stratum", "weight", "content_category", "category_confidence", "sentiment_target", "sent_toward_home",
              "sent_toward_away", "compound", "prediction", "prediction_direction", "availability", "avail_direction", "reaction", "split"]]
    # optional: ambiguous test-game posts
    t = u[(u.split == "test") & ~u.uri.isin(s.uri)]
    o = pd.concat([srs(t[t.category_confidence <= 0.35], 15, g).assign(stratum="low_confidence_category"),
                   srs(t[t.sentiment_target.eq("both") & (t.abs_compound >= 0.4) & (t.category_confidence > 0.35)], 15, g)
                   .assign(stratum="both_teams_strong_sentiment")])
    o = shuffle(o, g)
    o["item_id"] = [f"T1o-{i:03d}" for i in range(1, len(o) + 1)]
    opt = pd.concat([o[["item_id"]], D.post_cols(o)], axis=1)
    oauto = o[["item_id", "stratum", "content_category", "category_confidence", "sentiment_target", "sent_toward_home",
               "sent_toward_away", "compound", "prediction_direction", "availability", "reaction"]].assign(_key=o.uri.map(h).to_numpy())
    labels = ["content_category", "sentiment_toward_home", "sentiment_toward_away", "explicit_prediction", "availability_info",
              "reaction_to_game_event"]
    print("T1 allocation", alloc)
    return write("T1_content_sentiment", core, labels, auto, s.uri.map(h), opt, oauto)


def t2_relevance():
    man = None
    for w in WHO:
        d = pd.read_csv(rx.EXT / f"review/human_validation/private/archive_superseded/phase1_relevance/labels_{w}.csv", dtype=str, keep_default_na=False)
        (PRIV / w).mkdir(parents=True, exist_ok=True)
        d.to_csv(PRIV / w / "T2_relevance.csv", index=False)
        if man is None:
            man = pd.DataFrame({"task": "T2_relevance", "item_id": d.review_id, "item_key_sha256_16": d.post_uri.map(h), "sample": "core"})
    return man


def credible_candidates(D):
    c = D.u.copy()
    sign = np.select([c.sentiment_target.eq("home"), c.sentiment_target.eq("away")], [1, -1], 0)
    c = c.assign(direction=c.avail_direction * sign, minute=c.observable_at.dt.floor("min"))
    cred = c[c.availability & c.credible_source.fillna(False).astype(bool) & (c.direction != 0)].copy()
    test = cred[cred.split == "test"]
    net = test.groupby(["slug", "minute"]).direction.sum()
    used = set(net[np.sign(net) != 0].index)
    cred["in_event_study"] = [(s, m) in used if sp == "test" else False for s, m, sp in zip(cred.slug, cred.minute, cred.split)]
    cred["stratum"] = np.where(cred.in_event_study, "test_event_study", np.where(cred.split == "test", "test_other", "devval"))
    n = cred.stratum.value_counts().to_dict()
    assert n.get("test_event_study") == 101 and n.get("devval") == 76 and len(used) == 100, n
    return cred


def t3_credible(D, spec):
    g = rng()
    cred = credible_candidates(D)
    pop = cred.stratum.value_counts().to_dict()
    parts = [srs(cred[cred.stratum == k], n, g).assign(weight=pop[k] / n) for k, n in spec["allocation"].items()]
    s = shuffle(pd.concat(parts), g)
    s["item_id"] = [f"T3-{i:03d}" for i in range(1, len(s) + 1)]

    def cols(d):
        x = pd.concat([d[["item_id"]], D.post_cols(d, handle=True)], axis=1)
        x["espn_plays_5min_before_to_2min_after"] = [D.espn(a, b) for a, b in zip(d.slug, d.observable_at)]
        return x

    auto = s[["item_id", "stratum", "weight", "direction", "avail_direction", "sentiment_target", "source_role", "content_category",
              "novelty_class", "in_event_study"]]
    rest = cred[(cred.stratum == "test_event_study") & ~cred.uri.isin(s.uri)].sort_values(["slug", "observable_at"])
    rest = shuffle(rest, g)
    rest["item_id"] = [f"T3o-{i:03d}" for i in range(1, len(rest) + 1)]
    oauto = rest[["item_id", "stratum", "direction", "avail_direction", "sentiment_target", "source_role", "in_event_study"]].assign(
        _key=rest.uri.map(h).to_numpy())
    labels = ["is_injury_or_availability_news", "team_affected", "implied_effect_on_team", "author_is_credible_nba_source"]
    stage_b = ["is_new_information", "first_public_source_url", "first_public_time_utc"]
    return write("T3_credible_injury", cols(s), labels, auto, s.uri.map(h), cols(rest), oauto, labels + stage_b)


def t4_novelty(D, spec):
    g = rng()
    u = D.u
    pop = u[u.novelty_class.eq("potentially_novel")]
    s = shuffle(srs(pop, spec["n"], g).assign(stratum="potentially_novel", weight=len(pop) / spec["n"]), g)
    s["item_id"] = [f"T4-{i:03d}" for i in range(1, len(s) + 1)]
    allp = D.all[D.all.in_game]

    def cols(d):
        x = pd.concat([d[["item_id"]], D.post_cols(d)], axis=1)
        earlier = []
        for r in d.itertuples():
            e = allp[(allp.slug == r.slug) & (allp.observable_at < r.observable_at) & (allp.availability | allp.breaking)]
            e = e.drop_duplicates("uri").sort_values("observable_at").tail(3)
            earlier.append(" || ".join(f"[{(t - r.tip_utc).total_seconds() / 60:.1f} min] {txt.replace(chr(10), ' ')[:200]}"
                                       for t, txt in zip(e.observable_at, e.text)))
        x["earlier_availability_or_report_posts_same_game (up to 3, no handles)"] = earlier
        x["espn_plays_5min_before_to_2min_after"] = [D.espn(a, b) for a, b in zip(d.slug, d.observable_at)]
        return x

    auto = s[["item_id", "stratum", "weight", "novelty_class", "content_category", "availability", "breaking", "source_role",
              "repeated_info", "near_duplicate"]]
    pri = pop[~pop.uri.isin(s.uri)].copy()
    pri["priority"] = (pri.credible_source.fillna(False).astype(int) * 2 + pri.avail_direction.ne(0).astype(int)
                       + pri.content_category.isin(["availability", "breaking_report"]).astype(int))
    o = pri.sort_values(["priority", "observable_at"], ascending=[False, True]).head(spec["optional_sample"]["n"])
    o = shuffle(o.assign(stratum="high_priority"), g)
    o["item_id"] = [f"T4o-{i:03d}" for i in range(1, len(o) + 1)]
    oauto = o[["item_id", "stratum", "novelty_class", "content_category", "source_role", "priority"]].assign(_key=o.uri.map(h).to_numpy())
    labels = ["contains_game_information_beyond_score", "new_relative_to_shown_evidence", "information_type"]
    return write("T4_novelty", cols(s), labels, auto, s.uri.map(h), cols(o), oauto,
                 labels + ["is_new_information_after_web_search", "first_public_source_url", "first_public_time_utc"])


def t5_authors(D, spec):
    g = rng()
    n_in = D.u.groupby("author_did").uri.nunique()
    a = D.authors[D.authors.author_did.isin(n_in.index)].drop_duplicates("author_did").copy()
    a["ingame_posts"] = a.author_did.map(n_in)
    a["stratum"] = np.where(a.credible_source.fillna(False).astype(bool), "credible", "other")
    a = a.sort_values("author_did").reset_index(drop=True)
    pop = a.stratum.value_counts().to_dict()
    s = shuffle(pd.concat([srs(a[a.stratum == k], n, g).assign(weight=pop[k] / n) for k, n in spec["allocation"].items()]), g)
    s["item_id"] = [f"T5-{i:03d}" for i in range(1, len(s) + 1)]

    def cols(d):
        return pd.DataFrame({"item_id": d.item_id, "profile_url": "https://bsky.app/profile/" + d.author_did,
                             "handle": d.handle_now.fillna(d.handle), "display_name_now": d.display_name_now,
                             "bio_now (present-day)": d.bio_now.fillna("").str.replace("\n", " ", regex=False).str[:300],
                             "ingame_posts_in_sample_games": d.ingame_posts})

    auto = s[["item_id", "stratum", "weight", "source_role", "source_role_confidence", "credible_source", "verified_now"]]
    o = a[(a.stratum == "credible") & ~a.author_did.isin(s.author_did)].sort_values("ingame_posts", ascending=False).head(20)
    o = shuffle(o, g)
    o["item_id"] = [f"T5o-{i:03d}" for i in range(1, len(o) + 1)]
    oauto = o[["item_id", "stratum", "source_role", "source_role_confidence", "credible_source"]].assign(_key=o.author_did.map(h).to_numpy())
    print("T5 author population", pop)
    return write("T5_author_roles", cols(s), ["role", "nba_specific"], auto, s.author_did.map(h), cols(o), oauto)


def main():
    assert hashlib.sha256(PROTOCOL.read_bytes()).hexdigest() == PROTOCOL_SHA, "sampling protocol changed"
    spec = json.loads(PROTOCOL.read_text())["tasks"]
    SEALED.mkdir(parents=True, exist_ok=True)
    D = Data()
    man = pd.concat([t1_content(D, spec["T1_content_sentiment"]), t2_relevance(), t3_credible(D, spec["T3_credible_injury"]),
                     t4_novelty(D, spec["T4_novelty"]), t5_authors(D, spec["T5_author_roles"])])
    man.to_csv(HV / "sample_manifest.csv", index=False)
    print(man.groupby(["task", "sample"]).size().to_string())


if __name__ == "__main__":
    main()
