"""Build the controlled-comparison kit: replay days, task sheets and an objective answer key.

    python product/eval/user_study/make_study_kit.py --season 2024-25 --days 4 [--seed 473]

Reads only the exported v1 API (product/app/site/data/v1), the same data both conditions see.
Writes to $COURTSIDE_DATA/eval/user_study/ (private: contains post links and the key):
  days.csv                one row per replay day (two games each), chosen with a fixed seed
  tasks_<day>.md          the participant task sheet (identical wording in both conditions)
  answer_key_<day>.json   objective answers, fixed before any session
  baseline_packet_<day>.csv  every official report PDF and social post link, with its public time, for the
                          manual-monitoring condition (the facilitator reveals rows as the replay clock passes them)
  counterbalance.csv      participant -> (condition order, day order), Latin-square

Eligibility of a game (decided here, before any session): >= 2 official status changes in the 3 h before tip,
>= 1 social report cluster, a Polymarket series, and the reactions are not locked (development season, or the
spec has been frozen and the confirmatory run done).
"""
from __future__ import annotations

import argparse
import json
import os
import random
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
API = ROOT / "product" / "app" / "site" / "data" / "v1"
OUT = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private")) / "eval" / "user_study"


def load(rel):
    f = API / rel
    return json.loads(f.read_text()) if f.exists() else None


def eligible_games(season: str) -> list[dict]:
    out = []
    for g in load(f"seasons/{season}/games.json") or []:
        d = load(f"games/{g['game_id']}.json")
        if not d:
            continue
        tip = pd.Timestamp(g["tipoff_utc"])
        ch = [r for r in d.get("ledger", []) if not r["initial_listing"]
              and tip - pd.Timedelta(hours=3) <= pd.Timestamp(r["knowable_utc"]) <= tip]
        rx_ok = [r for r in ch if (r.get("reaction") or {}).get("missing") is None]
        if len(ch) >= 2 and d.get("feed") and rx_ok and (API / "games" / g["game_id"] / "prices.json").exists():
            out.append({"game": g, "detail": d, "changes": ch})
    return out


def key_for(entry: dict) -> dict:
    g, d, ch = entry["game"], entry["detail"], entry["changes"]
    feed = d.get("feed", [])
    # T1 retrieval: every change in the window
    t1 = [{"player": r["player"], "team": r["team"], "before": r["before"], "after": r["after"],
           "time_utc": r["knowable_utc"], "source_url": r.get("source_url")} for r in ch]
    # T2 timeline: the change with the earliest social report, when first public, and where
    def first_public(r):
        s = r.get("social") or {}
        times = [(r["knowable_utc"], "official report")]
        if s.get("first_observable_utc"):
            times.append((s["first_observable_utc"], s["first_platform"]))
        return min(times)
    t2_ev = sorted(ch, key=lambda r: first_public(r)[0])[0]
    t, src = first_public(t2_ev)
    t2 = {"player": t2_ev["player"], "first_public_utc": t, "first_source": src,
          "official_report_utc": t2_ev["knowable_utc"]}
    # T3 repeats: the player with the most posts; distinct news items vs total posts
    by_player = {}
    for c in feed:
        if c.get("player"):
            b = by_player.setdefault(c["player"], {"posts": 0, "items": 0})
            b["posts"] += c["n_posts"]; b["items"] += 1
    p3 = max(by_player.items(), key=lambda kv: kv[1]["posts"]) if by_player else None
    t3 = {"player": p3[0], "total_posts": p3[1]["posts"], "distinct_news_items": p3[1]["items"]} if p3 else None
    # T4 market timing: for the change with the largest total move, was most of it before the report?
    rx = [r for r in ch if (r.get("reaction") or {}).get("missing") is None]
    big = max(rx, key=lambda r: abs(r["reaction"]["pre"]["value"]) + abs(r["reaction"]["post"]["value"]))
    sh = big["reaction"]["share_before_report"]
    t4 = {"player": big["player"], "pre_pts": round(big["reaction"]["pre"]["value"] * 100, 1),
          "post_pts": round(big["reaction"]["post"]["value"] * 100, 1),
          "answer": None if sh is None else ("mostly before the report" if sh > 0.5 else "mostly after the report"),
          "share_before": sh}
    return {"game_id": g["game_id"], "tipoff_utc": g["tipoff_utc"], "window_start_utc": str(pd.Timestamp(g["tipoff_utc"]) - pd.Timedelta(hours=3)),
            "T1_retrieval": t1, "T2_timeline": t2, "T3_repeats": t3, "T4_market_timing": t4}


def task_sheet(day: str, games: list[dict]) -> str:
    lines = [f"# Courtside study: task sheet (day {day})",
             "Use only the sources available in your condition. The facilitator controls the clock; you cannot look past it.",
             "Write each answer and the clock time when you finish it.", ""]
    for i, e in enumerate(games, 1):
        g, k = e["game"], key_for(e)
        lines += [f"## Game {i}: {g['away'].upper()} at {g['home'].upper()} (tip-off {g['tipoff_utc']} UTC)",
                  "1. **Retrieval.** List every player on either team whose injury-report status changed in the 3 hours before tip-off. For each, give the old and new status.",
                  f"2. **Timeline.** For {k['T2_timeline']['player']}: when did the news first become public, and on which source? When did the official report show it?",
                  (f"3. **Repeats.** How many *distinct* pieces of news about {k['T3_repeats']['player']} were posted on social media (count repeats of the same news once)?"
                   if k["T3_repeats"] else "3. **Repeats.** (no social reports for this game; skip)"),
                  f"4. **Market timing.** For {k['T4_market_timing']['player']}: did the Polymarket price move mostly *before* or mostly *after* the official report?",
                  ""]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", default="2024-25")
    ap.add_argument("--days", type=int, default=4)
    ap.add_argument("--seed", type=int, default=473)
    ap.add_argument("--participants", type=int, default=12)
    a = ap.parse_args()
    meta = load("meta.json") or {}
    if a.season in meta.get("confirmatory_seasons", []) and not meta.get("frozen"):
        raise SystemExit("Refusing: confirmatory-season reactions are locked until the spec is frozen and the test run.")
    games = eligible_games(a.season)
    by_day = {}
    for e in games:
        by_day.setdefault(e["game"]["date"], []).append(e)
    days = sorted(d for d, gs in by_day.items() if len(gs) >= 2)
    if len(days) < a.days:
        raise SystemExit(f"Only {len(days)} eligible days in {a.season} (need {a.days}); social data may not be imported yet.")
    rng = random.Random(a.seed)
    chosen = sorted(rng.sample(days, a.days))
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for day in chosen:
        pair = sorted(rng.sample(by_day[day], 2), key=lambda e: e["game"]["tipoff_utc"])
        rows.append({"day": day, "games": " ".join(e["game"]["game_id"] for e in pair)})
        (OUT / f"tasks_{day}.md").write_text(task_sheet(day, pair))
        (OUT / f"answer_key_{day}.json").write_text(json.dumps([key_for(e) for e in pair], indent=1))
        packet = []
        for e in pair:
            for r in e["detail"]["ledger"]:
                packet.append({"public_utc": r["knowable_utc"], "source": "NBA injury report (PDF)", "url": r["source_url"], "game_id": e["game"]["game_id"]})
            for c in e["detail"].get("feed", []):
                for p in c.get("posts", []):
                    packet.append({"public_utc": p["observable_utc"], "source": p["platform"], "url": p["url"], "game_id": e["game"]["game_id"]})
            packet.append({"public_utc": "", "source": "Polymarket price chart", "url": f"(screenshot series from games/{e['game']['game_id']}/prices.json, cut at each clock step)", "game_id": e["game"]["game_id"]})
        pd.DataFrame(packet).drop_duplicates().sort_values("public_utc").to_csv(OUT / f"baseline_packet_{day}.csv", index=False)
    pd.DataFrame(rows).to_csv(OUT / "days.csv", index=False)
    # Latin square: condition order x day pair, balanced over participants
    cb = []
    for i in range(a.participants):
        first = "courtside" if i % 2 == 0 else "manual"
        d1, d2 = (chosen[(i // 2) % len(chosen)], chosen[((i // 2) + 1) % len(chosen)])
        cb.append({"participant": f"P{i + 1}", "first_condition": first, "day_condition_1": d1, "day_condition_2": d2})
    pd.DataFrame(cb).to_csv(OUT / "counterbalance.csv", index=False)
    print(f"{len(chosen)} days from {len(days)} eligible ({len(games)} eligible games) -> {OUT}")


if __name__ == "__main__":
    main()
