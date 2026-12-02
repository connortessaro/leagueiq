from report.report_builder import build_match_report, categorize_rule
from rules.registry import FAMILIES_BY_FEATURE
from rules.types import RuleType


def test_total_deaths_rules_get_their_own_category():
    family = FAMILIES_BY_FEATURE["deaths_per_10_min"]
    for rule_name in family.focus_rules:
        assert categorize_rule(rule_name) == "Survival"


def test_early_death_rules_stay_in_early_game():
    assert categorize_rule("Early Death") == "Early Game"
    assert categorize_rule("Early Deaths") == "Early Game"


def test_report_builds_for_a_total_deaths_rule():
    rule = RuleType("Many Deaths", "Player died often across the game.", 4)
    assert build_match_report([rule], False)
