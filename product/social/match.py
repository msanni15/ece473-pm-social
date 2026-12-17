"""Roster-aware game, team and player labels for one pregame window."""
from collections import defaultdict
from pathlib import Path
import re
import sys

from .claims import extract, normalize

# The research helpers use sibling imports and are kept frozen.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "research_extension/code"))
try:
    from rx_common import TEAMS, mentions
    from rx_relevance import OTHER_SPORT, passes_context
finally:
    sys.path.pop(0)

RULE = "rx_relevance@05f9ff3+player_v1"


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
        sides = {self.players[pid] for pid in ids} or relevant_teams
        team = self.players[player] if player else (next(iter(sides)) if len(sides) == 1 else "")
        passed = bool(ids or relevant_teams)
        row.update(game_id=self.game["game_id"] if passed else "", team=team,
                   player_ids="|".join(ids), relevance_pass=passed, relevance_rule=RULE,
                   availability_claim=status, claim_player_id=player)
        return row
