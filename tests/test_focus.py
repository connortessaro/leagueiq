from coach.focus import (
    ACCOMPLISHED,
    NOT_ACCOMPLISHED,
    UNKNOWN,
    FocusItem,
    evaluate_focus,
    negative_rules,
)
from rules.types import RuleType


def make_rules():
    return [
        RuleType(rule_name="Poor Early CS", message="cs low", severity=4),
        RuleType(rule_name="Good Early CS", message="cs good", severity=1),
        RuleType(rule_name="Poor Vision Control", message="no wards", severity=4),
    ]


def focus_for(rule_name):
    return FocusItem(
        id=1, match_id="NA1_1", rule_name=rule_name, text="focus", status="open"
    )


FEATURES_PRESENT = {"cs_at_10", "vision_score_per_min", "level_at_10"}


def test_accomplished_when_focus_rule_absent():
    rules = make_rules()
    assert (
        evaluate_focus(rules, focus_for("Very Poor Vision Control"), FEATURES_PRESENT)
        == ACCOMPLISHED
    )


def test_not_accomplished_when_focus_rule_triggered():
    rules = make_rules()
    assert (
        evaluate_focus(rules, focus_for("Poor Early CS"), FEATURES_PRESENT)
        == NOT_ACCOMPLISHED
    )


def test_unknown_when_family_feature_missing():
    assert (
        evaluate_focus([], focus_for("Poor Early CS"), {"vision_score_per_min"})
        == UNKNOWN
    )


def test_accomplished_when_no_rules_trigger():
    assert evaluate_focus([], focus_for("Poor Early CS"), FEATURES_PRESENT) == ACCOMPLISHED


def test_unmapped_focus_rule_with_no_features_stays_accomplished():
    assert evaluate_focus([], focus_for("Poor Kill Participation"), set()) == ACCOMPLISHED


def test_negative_rules_filters_by_severity():
    negative = negative_rules(make_rules())
    names = {rule.rule_name for rule in negative}
    assert names == {"Poor Early CS", "Poor Vision Control"}
