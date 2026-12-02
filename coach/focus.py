
from collections import Counter
from dataclasses import dataclass

from rules.registry import group_for_rule
from rules.types import RuleType


@dataclass
class FocusItem:
    id: int | None
    match_id: str | None
    rule_name: str
    text: str
    status: str
    checked_match_id: str | None = None
    created_at: int | None = None


ACCOMPLISHED = "accomplished"
NOT_ACCOMPLISHED = "not_accomplished"
UNKNOWN = "unknown"


def negative_rules(rules: list[RuleType]) -> list[RuleType]:
    return [rule for rule in rules if rule.severity >= 3]


def is_off_role(lane: str | None, recent_lanes: list[str]) -> bool:
    if lane is None or not recent_lanes:
        return False
    games_per_lane = Counter(recent_lanes)
    return games_per_lane[lane] < max(games_per_lane.values())


def evaluate_focus(
    rules: list[RuleType], focus: FocusItem, measured_features: set[str]
) -> str:
    drill_group = group_for_rule(focus.rule_name)
    if drill_group is None or drill_group not in measured_features:
        return UNKNOWN
    for rule in negative_rules(rules):
        if group_for_rule(rule.rule_name) == drill_group:
            return NOT_ACCOMPLISHED
    return ACCOMPLISHED
