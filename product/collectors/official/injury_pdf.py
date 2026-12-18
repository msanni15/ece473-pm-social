"""Parse an official NBA injury-report PDF into rows.

The layout is a 7-column table (Game Date, Game Time, Matchup, Team, Player Name, Current Status, Reason).
Since about 2023 pdfplumber's table/text extraction drops spaces and long reasons wrap above and below
their player's line, so parsing is positional: words are assigned to columns by the x-position of the
header words, a row is anchored by its Current Status word, and wrapped Reason fragments are assigned to
the nearest anchor vertically. Game date/time/matchup/team carry forward (also across pages).

The report time comes from the PDF header ("Injury Report: 01/10/21 05:30 PM", US Eastern), not from the
file name: hourly-era files named _05PM are stamped 05:30 PM.
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import pdfplumber

COLS = ["game_date", "game_time", "matchup", "team", "player", "status", "reason"]
HEAD = re.compile(r"Injury\s*Report:\s*(\d{2}/\d{2}/\d{2})\s*(\d{1,2}:\d{2})\s*(AM|PM)")
STATUSES = {"out", "doubtful", "questionable", "probable", "available"}
FOOTER = re.compile(r"^Page\s*\d+\s*of\s*\d+$")


def _header_x(words) -> list[float] | None:
    """x0 of each column header on this page (the header repeats on every page)."""
    labels = [("Game", "Date"), ("Game", "Time"), ("Matchup",), ("Team",), ("Player",), ("Current",), ("Reason",)]
    texts = [w["text"] for w in words]
    xs, i = [], 0
    for lab in labels:
        while i < len(words):
            t = texts[i]
            if t.startswith(lab[0]) and (len(lab) == 1 or lab[1] in t or (i + 1 < len(words) and texts[i + 1].startswith(lab[1]))):
                xs.append(words[i]["x0"]); i += 1
                break
            i += 1
        else:
            return None
    return xs


def _col(x: float, xs: list[float]) -> int:
    c = 0
    for j, x0 in enumerate(xs):
        if x >= x0 - 3:
            c = j
    return c


PARSER_VERSION = 3  # 2: page-break overflow stays with its row; 3: but centred multi-line cells (2024-25) are not overflow


def parse(path: str | Path) -> tuple[pd.Timestamp, pd.DataFrame]:
    rows, report_ts, xs = [], None, None
    carry = dict.fromkeys(["game_date", "game_time", "matchup", "team"])
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            words = page.extract_words(x_tolerance=1.2, keep_blank_chars=False)
            if not words:
                continue
            if report_ts is None:
                m = HEAD.search(" ".join(w["text"] for w in words[:12]))
                if m:
                    report_ts = pd.Timestamp(f"{m.group(1)} {m.group(2)} {m.group(3)}").tz_localize("America/New_York")
            page_xs = _header_x(words)
            if page_xs is not None:
                xs = page_xs
                top0 = min(w["top"] for w in words if w["text"] == "Reason" and abs(w["x0"] - xs[6]) < 1) + 5  # the header row
            elif xs is not None:
                # continuation pages repeat only the title line
                top0 = max(w["top"] for w in words[:6] if w["top"] < 70) + 5
            else:
                continue
            lines: list[list[dict]] = []
            for w in sorted((w for w in words if w["top"] > top0), key=lambda w: (round(w["top"]), w["x0"])):
                if lines and abs(lines[-1][0]["top"] - w["top"]) < 3:
                    lines[-1].append(w)
                else:
                    lines.append([w])
            lines = [ln for ln in lines if not FOOTER.match(" ".join(w["text"] for w in ln))]
            cells = []
            for ln in lines:
                c = {k: [] for k in COLS}
                for w in ln:
                    c[COLS[_col(w["x0"], xs)]].append(w["text"])
                cells.append({"top": ln[0]["top"], **{k: " ".join(v) for k, v in c.items()}})
            is_anchor = [c["status"].lower().replace(" ", "") in STATUSES or _not_sub(c["reason"]) for c in cells]
            anchors = [i for i, a in enumerate(is_anchor) if a]
            # A reason that wraps across a page break continues at the top of the next page, above that
            # page's first row. It belongs to the previous page's last row, not to the first row here.
            if rows and anchors and page_xs is None:
                spill, cells = split_page_spill(cells, anchors)
                if spill:
                    rows[-1]["reason"] = " ".join([rows[-1]["reason"] or ""] + spill).strip()
                    is_anchor = [c["status"].lower().replace(" ", "") in STATUSES or _not_sub(c["reason"]) for c in cells]
                    anchors = [i for i, a in enumerate(is_anchor) if a]
            for k, i in enumerate(anchors):
                a = cells[i]
                lo = (cells[anchors[k - 1]]["top"] + a["top"]) / 2 if k else -1
                hi = (a["top"] + cells[anchors[k + 1]]["top"]) / 2 if k + 1 < len(anchors) else 1e9
                frag = sorted((c for j, c in enumerate(cells) if lo < c["top"] < hi and (j == i or not is_anchor[j])),
                              key=lambda c: c["top"])
                new = {key: " ".join(c[key] for c in frag if c[key]).strip() for key in carry}
                # a new value at one level resets the levels below it
                levels = ["game_date", "game_time", "matchup", "team"]
                for lvl, key in enumerate(levels):
                    if new[key]:
                        carry[key] = new[key]
                        for lower in levels[lvl + 1:]:
                            carry[lower] = new[lower] or None
                        break
                reason = " ".join(c["reason"] for c in frag if c["reason"]).strip()
                rows.append({**carry, "player": a["player"].strip() or None,
                             "status": a["status"].strip().lower() or None, "reason": reason or None})
    df = pd.DataFrame(rows, columns=COLS)
    df["not_submitted"] = df.reason.map(_not_sub)
    return report_ts, df


def split_page_spill(cells: list[dict], anchors: list[int]) -> tuple[list[str], list[dict]]:
    """Reason-only lines above a continuation page's first row that are the previous page's overflow.

    Two layouts exist. 2026-27 reports: a reason that does not fit continues on the next page, above the
    first row (lines above, none below). 2024-25 reports: a multi-line cell is centred on its row, so
    its reason lines sit symmetrically above and below the player line. Only the lines above in excess
    of those below are overflow. Returns (overflow reason texts in order, remaining cells)."""
    if not anchors:
        return [], cells
    a0 = anchors[0]
    reason_only = lambda c: bool(c.get("reason")) and not any(c.get(k) for k in COLS if k != "reason")  # noqa: E731
    above = [i for i in range(a0) if reason_only(cells[i])]
    lim = (cells[a0]["top"] + cells[anchors[1]]["top"]) / 2 if len(anchors) > 1 else float("inf")
    below = [i for i in range(a0 + 1, len(cells)) if cells[i]["top"] < lim and reason_only(cells[i])]
    spill = above[:max(0, len(above) - len(below))]
    return [cells[i]["reason"] for i in spill], [c for i, c in enumerate(cells) if i not in set(spill)]


def _not_sub(reason) -> bool:
    return "NOTYETSUBMITTED" in str(reason or "").replace(" ", "").upper()


def tidy_name(raw: str) -> str:
    """'Porter Jr., Otto' / 'PaytonII,Gary' -> 'otto porter jr' / 'gary payton ii' (spaces are restored
    before capitals and suffixes because modern PDFs drop them)."""
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", raw)              # PaytonII -> Payton II ; RayJ -> Ray J
    s = re.sub(r"\b(Jr|Sr)\.", r"\1", s)
    # "Udeh, Jr., Ernest": the suffix sits between two commas
    s = re.sub(r"^([^,]+),\s*(Jr|Sr|II|III|IV)\s*,", r"\1 \2,", s)
    last, _, first = s.partition(",")
    full = f"{first.strip()} {last.strip()}".strip()
    full = re.sub(r"\s+", " ", full)
    return full


def tidy_team(raw: str) -> str:
    return re.sub(r"(?<=[a-z])(?=[A-Z0-9])", " ", raw or "").strip()   # GoldenStateWarriors -> Golden State Warriors


if __name__ == "__main__":
    import sys
    ts, d = parse(sys.argv[1])
    print(ts, len(d))
    print(d.head(25).to_string())
