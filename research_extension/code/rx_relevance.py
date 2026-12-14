"""Uniform relevance rule for standardized Bluesky queries (identical for every team).

A post retrieved by the quoted full-name query (Q_full) is retained. A post found only
by the nickname (Q_nick) or alias (Q_alias) query is retained when it
  (a) contains no marker of another sport / league, and
  (b) contains at least one basketball-context signal: a basketball or game term,
      a mention of the opponent, the team's city, 'NBA', or a score pattern like 104-99.
The rule was written before the expanded posts were examined and is validated
against human labels (existing 100-post review) and a new review sample.
"""
import re

from rx_common import TEAMS, team_aliases

BASKETBALL = re.compile(
    r"\b(nba|basketball|hoops?|game|games|tonight|quarter|qtr|[1-4](st|nd|rd|th)\s+(q|qtr|quarter)|q[1-4]|"
    r"half|halftime|overtime|ot|points?|pts|rebounds?|reb|assists?|ast|dunks?|slam|threes?|3pt|3-pointer|"
    r"three-pointer|triple[- ]double|double[- ]double|layups?|free throws?|turnovers?|fouls?|bench|starters?|"
    r"starting|lineups?|coach|timeout|tip[- ]?off|wins?|won|winning|lose|loses|lost|losing|loss|beat|beats|"
    r"comeback|leads?|score[sd]?|scoring|final|buzzer|clutch|playoffs?|season|roster|injur(y|ed|ies)|"
    r"questionable|ruled out|mvp|all-star|defen[cs]e|offen[cs]e|court|rookie|ejected|technical|flagrant|"
    r"go\s+\w+|let'?s go)\b", re.I)
OTHER_SPORT = re.compile(
    r"\b(nhl|hockey|puck|goalie|power play|premier league|epl|tottenham|soccer|nfl|touchdown|quarterback|"
    r"mlb|baseball|inning|homer|ncaa|college|nascar|formula 1|f1|rugby|cricket|wnba)\b", re.I)
SCORE = re.compile(r"\b\d{2,3}\s?[-–]\s?\d{2,3}\b")


def city(abbr):
    full, nick, _ = TEAMS[abbr]
    c = full[: -len(nick)].strip().lower()
    return c


def passes_context(text: str, team: str, opponent: str) -> bool:
    t = text or ""
    if OTHER_SPORT.search(t):
        return False
    if BASKETBALL.search(t) or SCORE.search(t):
        return True
    low = t.lower()
    if city(team) and city(team) in low:
        return True
    for a in team_aliases(opponent):
        if (a.isupper() and re.search(rf"\b{a}\b", t)) or (not a.isupper() and re.search(rf"\b{re.escape(a)}\b", low)):
            return True
    return False


def retained(row) -> bool:
    """row needs: qtypes (set/list of query types that found the post), text, team, opponent."""
    if "Q_full" in row["qtypes"]:
        return True
    return passes_context(row["text"], row["team"], row["opponent"])
