"""Information categories for official report rows (docs/FRONTEND_INTEGRATION.md, section 4.5).

Classified from the report's reason text. Order matters: the first match wins, and roster/assignment
reasons are checked before injury words (a G League player can also list an injury).
Reason text in modern PDFs sometimes loses its spaces, so matching ignores spaces and case.
"""
from __future__ import annotations

import re

RULES = [
    ("report.not_submitted", r"notyetsubmitted"),
    ("roster.assignment", r"gleague|two-?way|onassignment"),
    ("roster.trade_pending", r"tradepending"),
    ("discipline.suspension", r"suspension"),
    ("availability.protocol", r"healthandsafetyprotocols|concussionprotocol|protocols"),
    ("availability.reconditioning", r"returntocompetitionreconditioning|reconditioning"),
    ("availability.rest", r"^rest$|^rest\b|injurymanagement|loadmanagement"),
    ("availability.personal", r"personalreasons|notwithteam|personal"),
    ("team.coach_decision", r"coach'?s?decision"),
    ("availability.injury_illness", r"injury|illness"),
]
CATEGORIES = [c for c, _ in RULES] + ["unknown"]


def category_of(reason) -> str:
    s = re.sub(r"\s+", "", str(reason or "")).lower()
    if s in ("", "-", "nan", "none"):
        return "unknown"
    for cat, pat in RULES:
        if re.search(pat, s):
            return cat
    return "unknown"
