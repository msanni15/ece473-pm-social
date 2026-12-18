"""Independent check of the user-study answer key (make_study_kit.py builds the key from the same export the
Courtside condition shows, so a pipeline error would otherwise become the "correct" answer).

    python product/eval/user_study/verify_answer_key.py

T1 (retrieval) is re-derived from primary sources without our parser or ledger: for every key row, the raw text
of the official PDF that first shows the change, and of the team's previous PDF, is searched for the player's
line, and the status word on that line must equal the key's new / old status. Disagreements are listed.

T2-T4 cannot be re-derived mechanically without reusing the same rules, so they go to a hand-verification sheet
(two people, independently, from the linked sources):
  T2: first public time and source -> open the post link and the PDF; record the times you see.
  T3: distinct news items -> read the posts; count distinct claims.
  T4: before/after -> read the chart; share_before within [0.4, 0.6] is flagged AMBIGUOUS and should be dropped
      from scoring (or accept either answer), decided before any session.
Writes $COURTSIDE_DATA/eval/user_study/key_verification.json and key_hand_check.csv (private).
"""
from __future__ import annotations

import csv
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
KIT = DATA / "eval" / "user_study"
PDF = DATA / "raw" / "nba_injury_pdf"
STATUS_WORDS = {"out": "out", "doubtful": "doubtful", "questionable": "questionable", "probable": "probable",
                "available": "available"}
AMBIGUOUS = (0.4, 0.6)


def status_on_line(text: str, last: str, first: str) -> str | None:
    """Status word on the line naming 'Last, First' in raw PDF text; None if the player is not listed."""
    pat = re.compile(rf"{re.escape(last)}\s*(?:Jr\.|Sr\.|II|III|IV)?\s*,\s*{re.escape(first)}", re.I)
    for line in text.splitlines():
        if pat.search(line):
            low = line.lower()
            hits = [w for w in STATUS_WORDS if re.search(rf"\b{w}\b", low)]
            return STATUS_WORDS[hits[0]] if len(hits) == 1 else ("ambiguous" if hits else None)
    return None


def expected(status: str | None) -> str | None:
    """Key status -> what the PDF line shows; 'not_listed' means the player is absent from the report."""
    return None if status in (None, "not_listed") else status


def pdf_text(stem: str) -> str | None:
    f = PDF / f"{stem}.pdf"
    if not f.exists():
        return None
    import pdfplumber
    with pdfplumber.open(f) as pdf:
        return "\n".join(p.extract_text() or "" for p in pdf.pages)


def stem_time(stem: str):
    """'2025-01-08_05PM' or '2025-12-02_05_30PM' -> sortable datetime (naive, report clock)."""
    from datetime import datetime
    for fmt in ("%Y-%m-%d_%I%p", "%Y-%m-%d_%I_%M%p"):
        try:
            return datetime.strptime(stem, fmt)
        except ValueError:
            pass
    return None


def stems_from(url: str | None) -> tuple[str | None, str | None]:
    """(this report's stem, the previous report's stem) from the PDF folder, independent of our ledger."""
    if not url:
        return None, None
    this = str(url).rsplit("Injury-Report_", 1)[-1].removesuffix(".pdf")
    t = stem_time(this)
    earlier = [(stem_time(p.stem), p.stem) for p in PDF.glob("*.pdf")]
    earlier = [x for x in earlier if x[0] is not None and t is not None and x[0] < t]
    return this, (max(earlier)[1] if earlier else None)


def split_name(player: str) -> tuple[str, str]:
    parts = player.split()
    return (parts[-1], parts[0]) if len(parts) > 1 else (player, "")


def main():
    keys = sorted(KIT.glob("answer_key_*.json"))
    if not keys:
        raise SystemExit(f"No answer keys in {KIT}: run make_study_kit.py first.")
    t1_rows, hand = [], []
    for kf in keys:
        day = kf.stem.removeprefix("answer_key_")
        for g in json.loads(kf.read_text()):
            for r in g["T1_retrieval"]:
                last, first = split_name(r["player"])
                after_stem, before_stem = stems_from(r.get("source_url"))
                got_after = status_on_line(pdf_text(after_stem) or "", last, first) if after_stem else "no_source"
                got_before = status_on_line(pdf_text(before_stem) or "", last, first) if before_stem else "no_source"
                ok = got_after == expected(r["after"]) and got_before in (expected(r["before"]), "no_source")
                t1_rows.append({"day": day, "game_id": g["game_id"], "player": r["player"], "key_before": r["before"],
                                "key_after": r["after"], "pdf_before": got_before, "pdf_after": got_after, "agrees": ok})
            hand.append({"day": day, "game_id": g["game_id"], "task": "T2", "player": g["T2_timeline"]["player"],
                         "key": f'{g["T2_timeline"]["first_public_utc"]} via {g["T2_timeline"]["first_source"]}',
                         "flag": "", "checker_1": "", "checker_2": ""})
            if g.get("T3_repeats"):
                hand.append({"day": day, "game_id": g["game_id"], "task": "T3", "player": g["T3_repeats"]["player"],
                             "key": g["T3_repeats"]["distinct_news_items"], "flag": "", "checker_1": "", "checker_2": ""})
            t4 = g["T4_market_timing"]
            sh = t4.get("share_before")
            flag = "AMBIGUOUS" if sh is not None and AMBIGUOUS[0] <= sh <= AMBIGUOUS[1] else ""
            hand.append({"day": day, "game_id": g["game_id"], "task": "T4", "player": t4["player"], "key": t4["answer"],
                         "flag": flag, "checker_1": "", "checker_2": ""})
    n_ok = sum(r["agrees"] for r in t1_rows)
    out = {"T1_rows": len(t1_rows), "T1_agree": n_ok, "T1_disagreements": [r for r in t1_rows if not r["agrees"]],
           "hand_check_items": len(hand), "T4_ambiguous": sum(h["flag"] == "AMBIGUOUS" for h in hand)}
    (KIT / "key_verification.json").write_text(json.dumps(out, indent=1))
    with open(KIT / "key_hand_check.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(hand[0]))
        w.writeheader(); w.writerows(hand)
    print(json.dumps({k: v for k, v in out.items() if k != "T1_disagreements"}), f"{len(out['T1_disagreements'])} disagreements")


if __name__ == "__main__":
    main()
