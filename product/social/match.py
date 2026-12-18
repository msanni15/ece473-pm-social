"""Roster-aware game, team and player labels for one pregame window."""
from collections import defaultdict
from pathlib import Path
from datetime import date
import re
import sys

from .claims import extract, normalize

# The research helpers use sibling imports and are kept frozen.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "research_extension/code"))
try:
    from rx_common import TEAMS, mentions, team_aliases
    from rx_relevance import OTHER_SPORT, passes_context
finally:
    sys.path.pop(0)

RULE = "rx_relevance@05f9ff3+player_v2"

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_DAY = re.compile(r"\b(" + "|".join(DAYS) + r")\b", re.I)
_NOW = re.compile(r"\b(?:tonight|today|this evening)\b", re.I)
_PAST = re.compile(r"\b(?:missed|sat out|left|exited|suffered|sustained|injured|hurt|since|last|after|before|from)\b"
                   r"[^.]{0,40}$", re.I)
_VS = r"(?:vs\.?|versus|against|at|@)\s+(?:the\s+)?"


def other_game(text, game):
    """True if a claim is about a different game than this window's: the post names this team's other game day or
    another opponent, in forward-looking phrasing, and does not point at this game (e.g. a late "ruled out Thursday
    vs Pistons" landing in Friday's window on a back-to-back)."""
    sides = (game["away"], game["home"])

    def forward(m):
        return not _PAST.search(text[max(0, m.start() - 60):m.start()])

    def named(abbr):
        for alias in team_aliases(abbr):
            flags = 0 if alias.isupper() else re.I
            if any(forward(m) for m in re.finditer(_VS + re.escape(alias) + r"\b", text, flags)):
                return True
        return False

    if any(named(s) for s in sides):
        return False
    days = {m.group(1).lower() for m in _DAY.finditer(text) if forward(m)}
    local = game.get("game_date_local")
    game_day = DAYS[date.fromisoformat(local).weekday()] if local else None
    if game_day and days and game_day not in days and not _NOW.search(text):
        return True
    return any(named(a) for a in TEAMS if a not in sides)


class Matcher:
    def __init__(self, game, roster):
        self.game = game
        self.sides = (game["away"], game["home"])
        self.players = {p["player_id"]: p["team"] for p in roster}
        self.full = defaultdict(set)
        self.short = defaultdict(set)
        for p in roster:
            pid = p["player_id"]
            name = normalize(p["name"])
            self.full[name].add(pid)
            self.full[normalize(p["name_normalized"])].add(pid)
            surname = re.sub(r" (?:jr|sr|ii|iii|iv|v)$", "", name).split()[-1]
            for alias in [surname, *p["aliases"].split("|")]:
                if normalize(alias):
                    self.short[normalize(alias)].add(pid)
        names = sorted((set(self.full) | set(self.short)) - {""}, key=len, reverse=True)
        self.pattern = re.compile(r"\b(?:" + "|".join(map(re.escape, names)) + r")\b") if names else None

    def label(self, row):
        text = row.get("_text", row["text_excerpt"])
        clean = re.sub(r"https?://\S+", "", text)
        norm = normalize(clean)
        teams = {team for team in self.sides if mentions(clean, team)}
        context = {team for team, opponent in (self.sides, self.sides[::-1])
                   if passes_context(clean, team, opponent)}
        relevant_teams = {team for team in teams if team in context or
                          TEAMS[team][0].lower() in clean.lower()}
        resolved = {}
        for name in self.pattern.findall(norm) if self.pattern else ():
            ids = self.full.get(name) or self.short[name]
            if name not in self.full and (OTHER_SPORT.search(clean) or not (teams or context)):
                continue
            if len(ids) > 1:
                ids = {pid for pid in ids if self.players[pid] in teams}
            if len(ids) == 1:
                resolved[name] = next(iter(ids))
        ids = sorted(set(resolved.values()))
        status, player = extract(clean, resolved)
        if status != "none" and other_game(clean, self.game):
            status, player = "none", ""
        sides = {self.players[pid] for pid in ids} or relevant_teams
        team = self.players[player] if player else (next(iter(sides)) if len(sides) == 1 else "")
        passed = bool(ids or relevant_teams)
        row.update(game_id=self.game["game_id"] if passed else "", team=team,
                   player_ids="|".join(ids), relevance_pass=passed, relevance_rule=RULE,
                   availability_claim=status, claim_player_id=player)
        return row
