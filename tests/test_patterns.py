from coach.patterns import (
    RepeatedRule,
    build_pattern_prompt,
    find_repeated_rules,
)
from rules.types import RuleType


def make_rule(name, severity, message="msg"):
    return RuleType(rule_name=name, message=message, severity=severity)


def test_finds_rule_firing_in_multiple_games():
    rules_by_match = {
        "m1": [make_rule("Poor Early XP", 4)],
        "m2": [make_rule("Poor Early XP", 4)],
        "m3": [make_rule("Poor Vision Control", 4)],
    }
    repeated = find_repeated_rules(rules_by_match)
    assert len(repeated) == 1
    assert repeated[0].rule_name == "Poor Early XP"
    assert repeated[0].games == 2


def test_ignores_low_severity_repeats():
    rules_by_match = {
        "m1": [make_rule("Good Early CS", 1)],
        "m2": [make_rule("Good Early CS", 1)],
    }
    assert find_repeated_rules(rules_by_match) == []


def test_sorted_most_frequent_and_worst_first():
    rules_by_match = {
        "m1": [make_rule("A", 4), make_rule("B", 3)],
        "m2": [make_rule("A", 4), make_rule("B", 3)],
        "m3": [make_rule("B", 3)],
    }
    repeated = find_repeated_rules(rules_by_match)
    assert [rule.rule_name for rule in repeated] == ["B", "A"]


def test_min_games_threshold_respected():
    rules_by_match = {
        "m1": [make_rule("A", 4)],
        "m2": [make_rule("A", 4)],
    }
    assert find_repeated_rules(rules_by_match, min_games=3) == []


def test_prompt_names_every_repeat_with_counts():
    repeated = [
        RepeatedRule(
            rule_name="Poor Early XP", severity=4, message="low xp", games=3
        ),
        RepeatedRule(
            rule_name="Poor Vision Control", severity=4, message="low vision", games=2
        ),
    ]
    prompt = build_pattern_prompt(repeated, games_analyzed=10)
    assert "last 10 games" in prompt
    assert "Poor Early XP" in prompt
    assert "3 games" in prompt
    assert "Poor Vision Control" in prompt
    assert "2 games" in prompt
