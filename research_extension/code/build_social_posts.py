"""Phase 2, Task 2: common post-level social-media feature dataset (Experiments 1, 3, 4, 5).

Free, reproducible, rule-based classification (VADER + a fixed sports lexicon + regular
expressions). Rules were written before any Phase 2 model was fitted and are not tuned on
forecasting results. Automated labels are NOT verified information.

Input : relevance-retained standardized posts of all 351 eligible games (data preparation only;
        no model is fitted or scored on test games here).
Output: research_extension/data/processed/social/posts_features.parquet (one row per game, side, post)
        research_extension/data/processed/social/authors.parquet (one row per author)
        research_extension/data/raw/bluesky_profiles/*.json (present-day profiles; role evidence only)
"""
import json
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from sklearn.feature_extraction.text import TfidfVectorizer
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

import rx_common as rx
import rx_data as dd

OUT = rx.EXT / "data/processed/social"
OUT.mkdir(parents=True, exist_ok=True)
PROF = rx.EXT / "data/raw/bluesky_profiles"
PROF.mkdir(parents=True, exist_ok=True)
VERSION = "social_rules_v1"

# ----------------------------------------------------------------------------- lexicons (fixed)
SPORTS_LEXICON = {"cooking": 2.0, "rolling": 1.5, "clutch": 2.0, "unstoppable": 2.5, "dominant": 2.0,
                  "dominating": 2.0, "heater": 1.5, "goated": 2.5, "lfg": 2.5, "splash": 1.5, "comeback": 1.5,
                  "cooked": -2.0, "brick": -1.5, "bricks": -1.5, "bricked": -1.5, "bricking": -1.5,
                  "choke": -2.5, "choking": -2.5, "choked": -2.5, "blown": -1.5, "sloppy": -1.5, "washed": -2.0,
                  "turnover": -1.0, "turnovers": -1.0, "ejected": -1.5, "flop": -1.0, "flopping": -1.0,
                  "collapse": -2.0, "collapsing": -2.0, "injured": -2.0, "injury": -1.5, "sidelined": -1.5}
R = lambda p: re.compile(p, re.I)
AVAIL_NEG = R(r"\b(ruled out|won'?t return|will not return|not return|out for the (rest|remainder|game|night)|"
              r"left the game|leaves the game|to the locker room|heads? to the locker room|injur(y|ed|ies)|hurt|"
              r"limp(ing|ed)?|sprain(ed)?|strain(ed)?|x-?rays?|concussion|questionable|doubtful|sidelined|dnp|"
              r"(is|are) out\b|will miss|won'?t play|not playing|day-to-day)\b")
AVAIL_POS = R(r"\b(cleared|available|will play|is playing|returns?|returning|back in the (lineup|game)|upgraded|"
              r"probable|active tonight|will start|starting tonight|good to go|back on the floor)\b")
LINEUP = R(r"\b(starting lineup|starters|starting five|will start|lineup change|starting (at|in place of)|"
           r"injury report|status report|minutes restriction)\b")
AVAIL_STRONG = R(r"\b(ruled out|won'?t return|will not return|injury report|starting lineup|questionable|doubtful|"
                 r"left the game|locker room|will play|cleared)\b")
BREAKING = R(r"\b(breaking|per sources|sources?:|source says|reportedly|is reporting|report(s|ed)? that|"
             r"according to|report:|update:|status update|officially|announced|has been (ruled|downgraded|upgraded))\b")
BREAKING_STRONG = R(r"\b(breaking|per sources|sources?:|reportedly|is reporting)\b")
PREDICT = R(r"\b((will|gonna|going to|gon|finna) (win|lose|take|beat|come back|blow|cover)|"
            r"(game|ballgame) (is )?over|this (game )?is over|it'?s over|calling it|mark my words|my pick|"
            r"predict(ion|ing)?|bet (on|the)|take the (over|under)|lock (it )?in|guaranteed?|no way .{0,20}(win|lose)|"
            r"(we|they)('re| are) (winning|losing) this|by \d{1,2}\b)")
PRED_NEG = R(r"\b(lose|losing|blow|blown|over|cooked|done|finished|no way)\b")
PRED_POS = R(r"\b(win|winning|take|beat|come back|cover|lock)\b")
TACTICAL = R(r"\b(zone|man[- ]to[- ]man|switch(ing|es)?|pick[- ]and[- ]roll|pnr|drop coverage|double[- ]team(ed|ing)?|"
             r"rotations?|small[- ]ball|spacing|pace|transition|rebound(ing|s)?|boards|foul trouble|in the bonus|"
             r"press|trap(ping)?|isolation|iso|post[- ]up|paint|perimeter|defen[cs]e|defensive|offen[cs]e|offensive|"
             r"adjustments?|bench unit|second unit|closing lineup|matchup|guarding|hack[- ]a|timeout|"
             r"\d+-of-\d+|\d+/\d+ from|fg%|shooting \d+%|plus[- ]minus|\+/-)\b")
PLAY = R(r"\b(dunk|slam|three|3|triple|trey|layup|lay-up|and[- ]?one|and[- ]?1|bucket|buckets|jumper|floater|"
         r"alley[- ]?oop|block(ed)?|steal|swat|poster(ized)?|splash|deep|logo|buzzer|beater|step-?back|fadeaway|"
         r"tip[- ]?in|putback|free throws?|technical|flagrant|run)\b")
SCORE = re.compile(r"\b\d{2,3}\s?[-–]\s?\d{2,3}\b")
SCOREWORDS = R(r"\b(halftime|half time|final|end of (the )?(1st|2nd|3rd|first|second|third|q[1-4])|lead(s)? by \d+|"
               r"after (1|2|3|one|two|three) (quarters?|q)|q[1-4]|[1-4](st|nd|rd|th) quarter)\b")
OPINION = R(r"\b(i think|imo|imho|i feel|should(n'?t)?|needs? to|gotta|why (is|are|does|do|did)|can'?t believe|"
            r"cant believe|love|hate|overrated|underrated|best|worst|terrible|awful|amazing|great|bad|good|annoying|"
            r"ridiculous|insane|wtf|lol|lmao|smh)\b|[😂🤣😭🔥]|\?")
PROMO = R(r"\b(watch (live|free|here)|stream(ing)?|free (picks?|bets?)|odds|parlay|promo|tickets?|subscribe|"
          r"podcast|episode|newsletter|preview|recap|highlights|link in bio)\b")
URL = re.compile(r"https?://\S+|www\.\S+|\b\S+\.(com|org|net|io|app|blog|co)/\S*", re.I)

# source roles (author level; bios and verification are PRESENT-DAY -> role evidence only)
OUTLETS = R(r"\b(the athletic|espn|nba\.com|nba tv|yahoo|bleacher|the ringer|ringer|sports illustrated|si\.com|"
            r"usa today|associated press|\bap\b|cbs sports|nbc sports|fox sports|thescore|tsn|sportsnet|spotrac|"
            r"hoopshype|clutchpoints|sb ?nation|fansided|the score|basketball news|hoopshype|marca|"
            r"globe|times|tribune|post|chronicle|star|journal|gazette|free press|inquirer|herald|examiner|"
            r"dispatch|news(paper)?|radio|\bwfan\b|\b\d{2,3}\.\d\b|fm\b|network|daily)\b")
JOURNALIST = R(r"\b(writer|reporter|columnist|correspondent|journalist|beat|covers?|covering|insider|editor|"
               r"staff writer|sportswriter|senior writer|national (nba )?writer)\b")
ANALYST = R(r"\b(analyst|analytics|stats?|data|numbers|film|x'?s and o'?s|scout(ing)?|capologist|salary cap|"
            r"modeling|projections?)\b")
COMMENTATOR = R(r"\b(blog(ger)?|substack|newsletter|podcast|pod|host|youtube(r)?|creator|content|streamer|show|"
                r"commentator|opinions?)\b")
AUTOMATED = R(r"\b(bot|alerts?|auto(mated)?|feed|updates|scores|real-?time|realtime|aggregat\w*|rss|news wire|"
              r"wire|ticker|tracker)\b")
FAN = R(r"\b(fan|fans|fanatic|season tix|season ticket|die ?hard|lifelong|#\w*nation|go \w+|ride or die)\b")


def norm_text(t):
    return re.sub(r"\s+", " ", URL.sub(" ", (t or "").lower())).strip()


# ----------------------------------------------------------------------------- profiles
def fetch_profiles(dids):
    have = {p.stem for p in PROF.glob("*.json")}
    todo = [d for d in dids if d.replace(":", "_") not in have]
    s = requests.Session()
    for i in range(0, len(todo), 25):
        batch = todo[i:i + 25]
        for attempt in range(3):
            try:
                r = s.get("https://api.bsky.app/xrpc/app.bsky.actor.getProfiles",
                          params=[("actors", d) for d in batch], timeout=40)
                if r.status_code == 200:
                    got = {p["did"]: p for p in r.json().get("profiles", [])}
                    for d in batch:
                        (PROF / f"{d.replace(':', '_')}.json").write_text(json.dumps(got.get(d, {"did": d, "missing": True,
                                                                                                    "retrieved_at": pd.Timestamp.now(tz='UTC').isoformat()})))
                    break
            except requests.RequestException:
                pass
            time.sleep(2 * (attempt + 1))
        time.sleep(.15)


def author_table(posts):
    rows = []
    for did in posts.author_did.dropna().unique():
        f = PROF / f"{did.replace(':', '_')}.json"
        p = json.loads(f.read_text()) if f.exists() else {"missing": True}
        rows.append({"author_did": did, "profile_missing": bool(p.get("missing")),
                     "handle_now": p.get("handle"), "display_name_now": p.get("displayName") or "",
                     "bio_now": (p.get("description") or "").replace("\n", " "),
                     "verified_now": (p.get("verification") or {}).get("verifiedStatus") == "valid",
                     "account_created_at": p.get("createdAt")})
    a = pd.DataFrame(rows)
    stats = posts.groupby("author_did").agg(n_posts=("uri", "nunique"), n_games=("slug", "nunique"),
                                            handle=("handle", "first"), display_name=("display_name", "first"))
    a = a.merge(stats.reset_index(), on="author_did", how="left")
    team_full = {v[0].lower(): k for k, v in rx.TEAMS.items()}
    roles, conf, evidence = [], [], []
    for r in a.itertuples():
        handle = (r.handle or r.handle_now or "").lower()
        name = f"{r.display_name or ''} {r.display_name_now or ''}".lower()
        bio = (r.bio_now or "").lower()
        text = f"{handle} {name} {bio}"
        custom = not handle.endswith(".bsky.social")
        ev = []
        if handle in ("nba.com",) or (r.display_name_now or "").strip().lower() in team_full and r.verified_now:
            role, c = "official", .9; ev.append("verified official name/domain")
        elif (r.display_name_now or "").strip().lower() in team_full or "official" in name:
            role, c = "official_unverified", .4; ev.append("team-like name, not verified")
        elif AUTOMATED.search(handle + " " + name) or (r.n_games or 0) >= 150 or ("bot" in bio):
            role, c = "automated_feed", .8; ev.append("bot/alert/feed cue or posts in >=150 games")
        elif JOURNALIST.search(bio) and (OUTLETS.search(bio) or r.verified_now):
            role, c = "journalist", .85; ev.append("journalist cue + outlet/verified")
        elif JOURNALIST.search(bio):
            role, c = "journalist_unverified", .55; ev.append("journalist cue, no outlet")
        elif ANALYST.search(bio):
            role, c = "analyst", .6; ev.append("analyst cue")
        elif COMMENTATOR.search(bio) or (custom and OUTLETS.search(handle)):
            role, c = "independent_commentator", .55; ev.append("commentator/blog/pod cue")
        elif r.profile_missing or (not bio and not name.strip()):
            role, c = "unknown", .3; ev.append("no profile or empty profile")
        else:
            role, c = "general_fan", .6 if FAN.search(bio) else .45
            ev.append("fan cue" if FAN.search(bio) else "no role cue (default)")
        if r.verified_now:
            ev.append("bluesky-verified (present-day)")
        if custom:
            ev.append(f"custom-domain handle ({handle})")
        roles.append(role); conf.append(c); evidence.append("; ".join(ev))
    a["source_role"], a["source_role_confidence"], a["source_role_evidence"] = roles, conf, evidence
    coarse = {"official": "official", "official_unverified": "unknown", "journalist": "journalist",
              "journalist_unverified": "journalist", "analyst": "analyst",
              "independent_commentator": "independent_commentator", "general_fan": "general_fan",
              "automated_feed": "automated_feed", "unknown": "unknown"}
    a["source_category"] = a.source_role.map(coarse)
    a["credible_source"] = a.source_role.isin(["official", "journalist", "analyst"])
    return a


# ----------------------------------------------------------------------------- team-targeted sentiment
def clause_targets(text, home, away, side_team):
    clauses = [c for c in re.split(r"[.!?;\n]+|\bbut\b", text or "") if c.strip()]
    out = []
    for c in clauses:
        h, a = rx.mentions(c, home), rx.mentions(c, away)
        out.append((c, "home" if h and not a else "away" if a and not h else "both" if (h and a) else "none"))
    return out


def classify(posts, plays):
    an = SentimentIntensityAnalyzer()
    an.lexicon.update(SPORTS_LEXICON)
    games = dd.candidates().set_index("slug")
    rows = []
    for r in posts.itertuples():
        g = games.loc[r.slug]
        home, away = g.home, g.away
        text = r.text or ""
        comp = an.polarity_scores(text)["compound"]
        mh, ma = rx.mentions(text, home), rx.mentions(text, away)
        target = "home" if mh and not ma else "away" if ma and not mh else ("both" if (mh and ma) else r.side)
        sh, sa = [], []
        if target == "both":
            for c, t in clause_targets(text, home, away, r.side):
                s = an.polarity_scores(c)["compound"]
                (sh if t == "home" else sa if t == "away" else []).append(s)
        elif target == "home":
            sh.append(comp)
        else:
            sa.append(comp)
        sent_home = float(np.mean(sh)) if sh else np.nan
        sent_away = float(np.mean(sa)) if sa else np.nan
        f = {"avail_neg": bool(AVAIL_NEG.search(text)), "avail_pos": bool(AVAIL_POS.search(text)),
             "lineup": bool(LINEUP.search(text)), "breaking": bool(BREAKING.search(text)),
             "prediction": bool(PREDICT.search(text)), "tactical": bool(TACTICAL.search(text)),
             "play_words": bool(PLAY.search(text)), "score_update": bool(SCORE.search(text) or SCOREWORDS.search(text)),
             "opinion_cue": bool(OPINION.search(text)), "promo": bool(PROMO.search(text))}
        f["availability"] = f["avail_neg"] or f["avail_pos"] or f["lineup"]
        avail_dir = (1 if f["avail_pos"] and not f["avail_neg"] else -1 if f["avail_neg"] else 0)
        pred_dir = 0
        if f["prediction"]:
            pred_dir = -1 if PRED_NEG.search(text) and not PRED_POS.search(text) else 1 if PRED_POS.search(text) else int(np.sign(comp))
        rows.append({"compound": comp, "abs_compound": abs(comp), "mentions_home": mh, "mentions_away": ma,
                     "sentiment_target": target, "sent_toward_home": sent_home, "sent_toward_away": sent_away,
                     "avail_direction": avail_dir, "prediction_direction": pred_dir,
                     "avail_strong": bool(AVAIL_STRONG.search(text)), "breaking_strong": bool(BREAKING_STRONG.search(text)),
                     **f})
    c = pd.concat([posts.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    # timing relative to ESPN scoring plays (by wall clock; plays known at their timestamp)
    sc = plays[plays.scoring_play].copy()
    sc["ts"] = rx.utc(sc.ts)
    c["secs_since_scoring_play"] = np.nan
    c["secs_since_side_team_scored"] = np.nan
    for slug, idx in c.groupby("slug").groups.items():
        s = sc[sc.slug == slug].sort_values("ts")
        t = s.ts.dt.tz_convert(None).to_numpy()
        obs = c.loc[idx, "observable_at"].dt.tz_convert(None).to_numpy()
        j = np.searchsorted(t, obs, side="right") - 1
        c.loc[idx, "secs_since_scoring_play"] = np.where(j >= 0, (obs - t[np.clip(j, 0, None)]) / np.timedelta64(1, "s"), np.nan)
        for side in ("home", "away"):
            ss = s[s.scoring_side == side].ts.dt.tz_convert(None).to_numpy()
            sub = c.loc[idx]
            m = (sub.side == side).to_numpy()
            if len(ss):
                k = np.searchsorted(ss, obs[m], side="right") - 1
                c.loc[np.array(idx)[m], "secs_since_side_team_scored"] = np.where(k >= 0, (obs[m] - ss[np.clip(k, 0, None)]) / np.timedelta64(1, "s"), np.nan)
    c["after_scoring_120s"] = c.secs_since_scoring_play.le(120)
    c["reaction"] = c.after_scoring_120s & (c.play_words | c.score_update | c.text.fillna("").str.count("!").ge(2) | c.text.fillna("").str.len().le(60))
    # primary content category (priority order) and confidence
    cat, conf = [], []
    for r in c.itertuples():
        if r.availability:
            k, q = "availability", .9 if r.avail_strong else .6
        elif r.breaking:
            k, q = "breaking_report", .85 if r.breaking_strong else .6
        elif r.prediction:
            k, q = "prediction", .7
        elif r.reaction:
            k, q = "reaction", .8 if (r.play_words or r.score_update) else .5
        elif r.score_update:
            k, q = "score_update", .85
        elif r.tactical:
            k, q = "tactical", .6
        elif r.promo:
            k, q = "promo", .6
        elif r.opinion_cue:
            k, q = "opinion", .6
        else:
            k, q = "opinion", .3
        n_flags = sum([r.availability, r.breaking, r.prediction, r.reaction, r.tactical])
        cat.append(k); conf.append(q if n_flags <= 1 else q * .8)
    c["content_category"], c["category_confidence"] = cat, conf
    c["sentiment_confidence"] = np.where(c.sentiment_target == "both", .5, np.where(c.abs_compound < .05, .4, .7))
    return c


# ----------------------------------------------------------------------------- novelty
def novelty(c, plays):
    c = c.sort_values(["slug", "observable_at"]).reset_index(drop=True)
    c["norm"] = c.text.map(norm_text)
    c["near_duplicate"] = False
    c["duplicate_of_uri"] = None
    c["secs_since_similar_post"] = np.nan
    c["repeated_info"] = False
    c["secs_since_related_info"] = np.nan
    team_words = {w.lower() for v in rx.TEAMS.values() for w in (v[0] + " " + v[1]).split()}
    stop = {"The", "A", "An", "And", "But", "In", "On", "At", "For", "With", "To", "Of", "He", "She", "They", "We", "I",
            "It", "This", "That", "Game", "Tonight", "Final", "Halftime", "NBA", "Breaking", "Sources", "Per", "Update",
            "Injury", "Report", "Out", "Questionable", "Starting", "Lineup", "Q1", "Q2", "Q3", "Q4", "OT"}
    for slug, g in c.groupby("slug", sort=False):
        u = g.drop_duplicates("uri")
        if len(u) >= 2:
            X = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1).fit_transform(u.norm.fillna(""))
            S = (X @ X.T).tocsr()
            obs = u.observable_at.to_numpy()
            dup, dup_uri, since = {}, {}, {}
            for i in range(len(u)):
                row = S.getrow(i)
                js = [j for j, v in zip(row.indices, row.data) if j < i and v >= .85
                      and (obs[i] - obs[j]) <= np.timedelta64(30, "m")]
                if js:
                    j0 = min(js)
                    dup[u.uri.iat[i]] = True; dup_uri[u.uri.iat[i]] = u.uri.iat[j0]
                    since[u.uri.iat[i]] = (obs[i] - obs[max(js)]) / np.timedelta64(1, "s")
            idx = g.index
            c.loc[idx, "near_duplicate"] = g.uri.map(dup).fillna(False).astype(bool).to_numpy()
            c.loc[idx, "duplicate_of_uri"] = g.uri.map(dup_uri).to_numpy()
            c.loc[idx, "secs_since_similar_post"] = g.uri.map(since).to_numpy()
        # repeated information: availability/breaking posts sharing a proper-name token with an earlier info post
        info = g[g.availability | g.breaking].drop_duplicates("uri")
        seen = []
        for i, r in info.iterrows():
            names = {w for w in re.findall(r"\b[A-Z][a-z]+(?:[-'][A-Z][a-z]+)?\b", r.text or "")
                     if w not in stop and w.lower() not in team_words}
            prior = [(t, nm) for t, nm in seen if (r.observable_at - t).total_seconds() >= 60 and names & nm]
            if prior:
                mask = (c.slug == slug) & (c.uri == r.uri)
                c.loc[mask, "repeated_info"] = True
                c.loc[mask, "secs_since_related_info"] = (r.observable_at - prior[0][0]).total_seconds()
            if names:
                seen.append((r.observable_at, names))
    c["novelty_class"] = np.select(
        [c.reaction | (c.content_category == "score_update"),
         c.near_duplicate | c.repeated_info,
         (c.availability | c.breaking),
         c.content_category.isin(["opinion", "prediction", "tactical"])],
        ["reaction_to_public_event", "repeated_information", "potentially_novel", "general_opinion"], "other")
    c["verified_new_information"] = pd.NA   # pending human verification; never inferred from prices
    return c.drop(columns=["norm"])


def main():
    man = pd.read_csv(dd.EXP / "split_manifest.csv").set_index("slug")
    p = pd.read_parquet(dd.EXP / "bluesky_posts_std.parquet")
    p = p[p.slug.map(man.eligible_social).fillna(False).astype(bool) & p.retained].copy()
    p["split"] = p.slug.map(man.split)
    plays = pd.read_parquet(dd.EXP / "events.parquet")
    print("posts", len(p), "authors", p.author_did.nunique(), flush=True)
    fetch_profiles(sorted(p.author_did.dropna().unique()))
    authors = author_table(p)
    authors.to_parquet(OUT / "authors.parquet", index=False)
    c = classify(p, plays)
    c = novelty(c, plays)
    c = c.merge(authors[["author_did", "source_role", "source_category", "source_role_confidence", "credible_source",
                         "verified_now", "account_created_at"]], on="author_did", how="left")
    c["account_age_days_at_post"] = (c.observable_at - rx.utc(c.account_created_at)).dt.total_seconds() / 86400
    # observable author history: posts by the author in games that tipped strictly before this game
    tips = c.groupby("slug").tip_utc.first().sort_values()
    order = {s: i for i, s in enumerate(tips.index)}
    c["game_order"] = c.slug.map(order)
    first_game = c.groupby("author_did").game_order.transform("min")
    games_by_author = c.drop_duplicates(["author_did", "slug"])[["author_did", "game_order", "availability"]]
    prior = []
    for did, g in games_by_author.groupby("author_did"):
        g = g.sort_values("game_order")
        prior.append(pd.DataFrame({"author_did": did, "game_order": g.game_order.to_numpy(),
                                   "author_prior_games": np.arange(len(g))}))
    c = c.merge(pd.concat(prior), on=["author_did", "game_order"], how="left")
    c["rules_version"] = VERSION
    c.to_parquet(OUT / "posts_features.parquet", index=False)
    summ = {"posts": len(c), "authors": int(c.author_did.nunique()),
            "content_category": c.content_category.value_counts().to_dict(),
            "novelty_class": c.novelty_class.value_counts().to_dict(),
            "source_category_posts": c.source_category.value_counts().to_dict(),
            "sentiment_target": c.sentiment_target.value_counts().to_dict(),
            "near_duplicate_share": float(c.near_duplicate.mean()), "repeated_info": int(c.repeated_info.sum()),
            "profiles_missing": int(authors.profile_missing.sum())}
    (OUT / "posts_features_summary.json").write_text(json.dumps(summ, indent=2, default=str))
    print(json.dumps(summ, indent=1, default=str))


if __name__ == "__main__":
    main()
