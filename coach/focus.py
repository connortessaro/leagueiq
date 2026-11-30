
from dataclasses import dataclass

from rules.registry import family_for_rule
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


def evaluate_focus(
    rules: list[RuleType], focus: FocusItem, feature_names: set[str]
) -> str:
    triggered_names = {rule.rule_name for rule in rules}
    if focus.rule_name in triggered_names:
        return NOT_ACCOMPLISHED
    family = family_for_rule(focus.rule_name)
    if family is not None and family.feature_name not in feature_names:
        return UNKNOWN
    return ACCOMPLISHED
