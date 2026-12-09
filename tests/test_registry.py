import pytest

from rules.registry import (
    FAMILIES_BY_FEATURE,
    family_for_rule,
    score_cs,
    score_deaths,
    score_levels,
    score_vision_per_min,
)
from rules.rules_engine import early_game_check, vision_check


def feature(name, value):
    return {"feature_name": name, "feature_value": value}


def rule_names(rules):
    return [rule.rule_name for rule in rules]


@pytest.mark.parametrize(
    "level, rule_name, severity",
    [
        (7, "Good Early Levels", 1),
        (6, "Decent Early Levels", 2),
        (5, "Poor Early Levels", 4),
    ],
)
def test_levels_boundaries(level, rule_name, severity):
    rule = score_levels(level)
    assert (rule.rule_name, rule.severity) == (rule_name, severity)


@pytest.mark.parametrize(
    "cs, rule_name, severity",
    [
        (70, "Good Early CS", 1),
        (50, "Decent Early CS", 2),
        (49, "Poor Early CS", 4),
    ],
)
def test_cs_boundaries(cs, rule_name, severity):
    rule = score_cs(cs)
    assert (rule.rule_name, rule.severity) == (rule_name, severity)


@pytest.mark.parametrize(
    "vision_per_min, rule_name, severity",
    [
        (1.6, "Excellent Vision Control", 1),
        (1.2, "Good Vision Control", 2),
        (0.6, "Average Vision Control", 3),
        (0.4, "Poor Vision Control", 4),
        (0.39, "Very Poor Vision Control", 5),
    ],
)
def test_vision_boundaries(vision_per_min, rule_name, severity):
    rule = score_vision_per_min(vision_per_min)
    assert (rule.rule_name, rule.severity) == (rule_name, severity)


@pytest.mark.parametrize(
    "count, rule_name, severity",
    [
        (1, "Early Death", 3),
        (2, "Early Deaths", 4),
        (3, "Early Deaths", 4),
    ],
)
def test_deaths_boundaries(count, rule_name, severity):
    rule = score_deaths(count)
    assert (rule.rule_name, rule.severity) == (rule_name, severity)


def test_feature_lookup_finds_each_family():
    assert FAMILIES_BY_FEATURE["level_at_10"].key == "levels"
    assert FAMILIES_BY_FEATURE["cs_at_10"].key == "cs"
    assert FAMILIES_BY_FEATURE["vision_score_per_min"].key == "vision"
    assert FAMILIES_BY_FEATURE["early_death"].key == "deaths"


def test_family_for_rule_matches_exact_names_only():
    assert family_for_rule("poor early cs") is FAMILIES_BY_FEATURE["cs_at_10"]
    assert family_for_rule("Poor Kill Participation") is None
    assert family_for_rule("CS") is None


@pytest.mark.parametrize(
    "value, rule_name",
    [(70, "Good Early CS"), (50, "Decent Early CS"), (49, "Poor Early CS")],
)
def test_engine_cs_names_unchanged(value, rule_name):
    assert rule_names(early_game_check([feature("cs_at_10", value)])) == [rule_name]


@pytest.mark.parametrize(
    "value, rule_name",
    [(7, "Good Early Levels"), (6, "Decent Early Levels"), (5, "Poor Early Levels")],
)
def test_engine_level_names_unchanged(value, rule_name):
    assert rule_names(early_game_check([feature("level_at_10", value)])) == [rule_name]


@pytest.mark.parametrize(
    "value, rule_name",
    [
        (1.6, "Excellent Vision Control"),
        (1.2, "Good Vision Control"),
        (0.6, "Average Vision Control"),
        (0.4, "Poor Vision Control"),
        (0.39, "Very Poor Vision Control"),
    ],
)
def test_engine_vision_names_unchanged(value, rule_name):
    assert rule_names(vision_check([feature("vision_score_per_min", value)])) == [
        rule_name
    ]


@pytest.mark.parametrize(
    "deaths, expected",
    [(0, []), (1, ["Early Death"]), (2, ["Early Deaths"]), (3, ["Early Deaths"])],
)
def test_engine_death_names_unchanged(deaths, expected):
    features = [feature("early_death", 1) for _ in range(deaths)]
    assert rule_names(early_game_check(features)) == expected


@pytest.mark.parametrize(
    "deaths, rule_name, severity",
    [
        (0, "Outnumbered: no deaths", 1),
        (1, "Outnumbered: 1 death", 2),
        (2, "Outnumbered: 2+ deaths", 4),
        (5, "Outnumbered: 2+ deaths", 4),
    ],
)
def test_pattern_death_boundaries(deaths, rule_name, severity):
    rule = FAMILIES_BY_FEATURE["outnumbered_deaths"].score(deaths)
    assert (rule.rule_name, rule.severity) == (rule_name, severity)


@pytest.mark.parametrize(
    "share, rule_name, severity",
    [
        (0.8, "Stays near your team", 1),
        (0.79, "Sometimes away from your team", 2),
        (0.65, "Sometimes away from your team", 2),
        (0.64, "Often away from your team", 4),
    ],
)
def test_teammate_share_boundaries(share, rule_name, severity):
    rule = FAMILIES_BY_FEATURE["teammate_near_share"].score(share)
    assert (rule.rule_name, rule.severity) == (rule_name, severity)


def test_timeline_families_have_no_live_check():
    for feature_name in (
        "lane_deaths",
        "caught_alone_deaths",
        "outnumbered_deaths",
        "teamfight_deaths",
        "even_fight_deaths",
        "teammate_near_share",
    ):
        assert FAMILIES_BY_FEATURE[feature_name].live is None
