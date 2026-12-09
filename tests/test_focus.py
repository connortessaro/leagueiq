from coach.focus import (
    ACCOMPLISHED,
    NOT_ACCOMPLISHED,
    UNKNOWN,
    FocusItem,
    evaluate_focus,
    is_off_role,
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


def test_accomplished_when_drill_group_only_has_good_results():
    rules = [RuleType(rule_name="Good Vision Control", message="wards", severity=2)]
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
    assert (
        evaluate_focus([], focus_for("Poor Early CS"), FEATURES_PRESENT) == ACCOMPLISHED
    )


def test_unknown_when_kill_participation_was_not_measured():
    assert evaluate_focus([], focus_for("Poor Kill Participation"), set()) == UNKNOWN


def test_negative_rules_filters_by_severity():
    negative = negative_rules(make_rules())
    names = {rule.rule_name for rule in negative}
    assert names == {"Poor Early CS", "Poor Vision Control"}


def test_more_early_deaths_fail_an_early_death_drill():
    rules = [RuleType("Early Deaths", "died more than once", 4)]
    assert (
        evaluate_focus(rules, focus_for("Early Death"), {"early_death"})
        == NOT_ACCOMPLISHED
    )


def test_worse_vision_fails_a_poor_vision_drill():
    rules = [RuleType("Very Poor Vision Control", "very poor", 5)]
    assert (
        evaluate_focus(
            rules, focus_for("Poor Vision Control"), {"vision_score_per_min"}
        )
        == NOT_ACCOMPLISHED
    )


def test_unknown_when_gold_diff_missing_for_gold_deficit_drill():
    assert (
        evaluate_focus(
            [], focus_for("Significant Gold Deficit"), {"cs_at_10", "level_at_10"}
        )
        == UNKNOWN
    )


def test_drill_name_matches_rules_regardless_of_case():
    rules = [RuleType("Poor Early CS", "cs low", 4)]
    assert (
        evaluate_focus(rules, focus_for("poor early cs"), {"cs_at_10"})
        == NOT_ACCOMPLISHED
    )


def test_unknown_when_drill_rule_is_not_an_engine_rule():
    assert evaluate_focus([], focus_for("Tilted"), FEATURES_PRESENT) == UNKNOWN


def test_a_game_in_your_usual_role_is_on_role():
    recent_lanes = ["BOTTOM"] * 15 + ["UTILITY"] * 5
    assert is_off_role("BOTTOM", recent_lanes) is False


def test_a_game_outside_your_most_common_role_is_off_role():
    recent_lanes = ["BOTTOM"] * 15 + ["UTILITY"] * 5
    assert is_off_role("UTILITY", recent_lanes) is True


def test_a_role_tied_for_most_common_is_on_role():
    assert is_off_role("TOP", ["BOTTOM", "TOP", "BOTTOM", "TOP"]) is False


def test_a_game_without_a_role_is_not_off_role():
    assert is_off_role(None, ["BOTTOM", "BOTTOM"]) is False
    assert is_off_role("BOTTOM", []) is False
