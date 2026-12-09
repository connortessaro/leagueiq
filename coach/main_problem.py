from dataclasses import dataclass

import storage.db as db
from analysis.death_patterns import PATTERN_FEATURES, PATTERN_ORDER, PATTERNS
from coach.focus import negative_rules
from rules.registry import group_for_rule
from rules.types import RuleType

MAIN_PROBLEM_GAMES = 10


@dataclass(frozen=True)
class MainProblem:
    pattern: str
    deaths: int
    total_deaths: int
    games: int


def main_problem(puuid: str) -> MainProblem | None:
    match_ids = db.get_recent_riot_match_ids_with_feature(
        puuid, PATTERN_FEATURES["lane"], MAIN_PROBLEM_GAMES
    )
    deaths_by_pattern = {pattern: 0 for pattern in PATTERN_ORDER}
    for match_id in match_ids:
        values = {
            feature["feature_name"]: feature["feature_value"]
            for feature in db.get_features(match_id, puuid)
        }
        for pattern in PATTERN_ORDER:
            deaths_by_pattern[pattern] += int(values.get(PATTERN_FEATURES[pattern], 0))
    total_deaths = sum(deaths_by_pattern.values())
    if total_deaths == 0:
        return None
    most_common = max(PATTERN_ORDER, key=lambda pattern: deaths_by_pattern[pattern])
    return MainProblem(
        pattern=most_common,
        deaths=deaths_by_pattern[most_common],
        total_deaths=total_deaths,
        games=len(match_ids),
    )


def main_problem_drill(
    problem: MainProblem | None, rules: list[RuleType]
) -> dict | None:
    if problem is None:
        return None
    feature_name = PATTERN_FEATURES[problem.pattern]
    for rule in negative_rules(rules):
        if group_for_rule(rule.rule_name) == feature_name:
            return {"rule_name": rule.rule_name, "text": PATTERNS[problem.pattern].rule}
    return None
