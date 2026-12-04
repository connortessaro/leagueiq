from rules.rules_engine import (
    combat_stat_check,
    early_game_check,
    economy_check,
    objective_check,
    vision_check,
)


def feature(name, value):
    return {"feature_name": name, "feature_value": value}


def rule_names(rules):
    return [rule.rule_name for rule in rules]


def single_rule(rules):
    assert len(rules) == 1
    return rules[0]


def test_cs_at_10_good_boundary():
    rule = single_rule(early_game_check([feature("cs_at_10", 70)]))
    assert rule.rule_name == "Good Early CS"
    assert rule.severity == 1


def test_cs_at_10_decent_band():
    rule = single_rule(early_game_check([feature("cs_at_10", 69)]))
    assert rule.rule_name == "Decent Early CS"
    rule = single_rule(early_game_check([feature("cs_at_10", 50)]))
    assert rule.rule_name == "Decent Early CS"


def test_cs_at_10_poor_band():
    rule = single_rule(early_game_check([feature("cs_at_10", 49)]))
    assert rule.rule_name == "Poor Early CS"
    assert rule.severity == 4


def test_gold_diff_at_15_bands():
    assert (
        single_rule(early_game_check([feature("gold_diff_at_15", 600)])).rule_name
        == "Strong Gold Lead"
    )
    assert (
        single_rule(early_game_check([feature("gold_diff_at_15", 599)])).rule_name
        == "Slight Gold Lead"
    )
    assert (
        single_rule(early_game_check([feature("gold_diff_at_15", 0)])).rule_name
        == "Slight Gold Lead"
    )
    assert (
        single_rule(early_game_check([feature("gold_diff_at_15", -1)])).rule_name
        == "Slight Gold Deficit"
    )
    assert (
        single_rule(early_game_check([feature("gold_diff_at_15", -601)])).rule_name
        == "Significant Gold Deficit"
    )


def test_gold_diff_at_15_exactly_minus_600_gets_a_rule():
    rules = early_game_check([feature("gold_diff_at_15", -600)])
    assert len(rules) == 1
    assert rules[0].rule_name == "Significant Gold Deficit"


def test_xp_at_10_bands():
    good = single_rule(early_game_check([feature("xp_at_10", 3180)]))
    assert (good.rule_name, good.severity) == ("Good Early XP", 1)
    decent = single_rule(early_game_check([feature("xp_at_10", 3179)]))
    assert (decent.rule_name, decent.severity) == ("Decent Early XP", 2)
    assert (
        single_rule(early_game_check([feature("xp_at_10", 2400)])).rule_name
        == "Decent Early XP"
    )
    poor = single_rule(early_game_check([feature("xp_at_10", 2399)]))
    assert (poor.rule_name, poor.severity) == ("Poor Early XP", 4)


def test_one_early_death_gives_one_rule():
    rules = early_game_check([feature("early_death", 1)])
    assert rule_names(rules) == ["Early Death"]


def test_two_early_deaths_give_one_aggregated_rule():
    rules = early_game_check(
        [feature("early_death", 1), feature("early_death", 1)]
    )
    assert rule_names(rules) == ["Early Deaths"]
    assert rules[0].severity == 4


def test_gold_per_min_bands():
    assert (
        single_rule(economy_check([feature("gold_per_min", 400)])).rule_name
        == "Excellent Gold Income"
    )
    assert (
        single_rule(economy_check([feature("gold_per_min", 399)])).rule_name
        == "Good Gold Income"
    )
    assert (
        single_rule(economy_check([feature("gold_per_min", 299)])).rule_name
        == "Average Gold Income"
    )
    assert (
        single_rule(economy_check([feature("gold_per_min", 199)])).rule_name
        == "Poor Gold Income"
    )


def test_objective_participation_sums_across_events():
    rules = objective_check(
        [feature("dragon_participation", 1), feature("dragon_participation", 1)]
    )
    assert single_rule(rules).rule_name == "Good Dragon Participation"


def test_missing_objective_produces_no_rule():
    assert objective_check([feature("gold_per_min", 350)]) == []
    assert objective_check([]) == []


def test_zero_dragon_participation_is_flagged():
    rule = single_rule(objective_check([feature("dragon_participation", 0)]))
    assert rule.rule_name == "No Dragon Participation"


def test_herald_participation_bands():
    assert (
        single_rule(objective_check([feature("herald_participation", 1)])).rule_name
        == "Herald Participation"
    )
    assert (
        single_rule(objective_check([feature("herald_participation", 0)])).rule_name
        == "No Herald Participation"
    )


def test_structure_participation_bands():
    assert (
        single_rule(objective_check([feature("structure_participation", 0)])).rule_name
        == "No Structure Pressure"
    )
    rules = objective_check(
        [
            feature("structure_participation", 1),
            feature("structure_participation", 1),
            feature("structure_participation", 1),
            feature("structure_participation", 1),
        ]
    )
    assert single_rule(rules).rule_name == "Strong Structure Pressure"
    assert objective_check([feature("structure_participation", 2)]) == []


def test_kill_participation_bands():
    assert (
        single_rule(combat_stat_check([feature("kill_participation", 0.7)])).rule_name
        == "Excellent Kill Participation"
    )
    assert (
        single_rule(combat_stat_check([feature("kill_participation", 0.69)])).rule_name
        == "Good Kill Participation"
    )
    assert (
        single_rule(combat_stat_check([feature("kill_participation", 0.49)])).rule_name
        == "Average Kill Participation"
    )
    assert (
        single_rule(combat_stat_check([feature("kill_participation", 0.29)])).rule_name
        == "Poor Kill Participation"
    )


def test_damage_per_min_bands():
    assert (
        single_rule(combat_stat_check([feature("damage_per_min", 299)])).rule_name
        == "Low Damage Output"
    )
    assert (
        single_rule(combat_stat_check([feature("damage_per_min", 300)])).rule_name
        == "Below Average Damage Output"
    )
    assert (
        single_rule(combat_stat_check([feature("damage_per_min", 450)])).rule_name
        == "Average Damage Output"
    )
    assert (
        single_rule(combat_stat_check([feature("damage_per_min", 650)])).rule_name
        == "High Damage Output"
    )
    assert (
        single_rule(combat_stat_check([feature("damage_per_min", 850)])).rule_name
        == "Very High Damage Output"
    )


def test_vision_score_per_min_bands():
    assert (
        single_rule(vision_check([feature("vision_score_per_min", 1.6)])).rule_name
        == "Excellent Vision Control"
    )
    assert (
        single_rule(vision_check([feature("vision_score_per_min", 1.59)])).rule_name
        == "Good Vision Control"
    )
    assert (
        single_rule(vision_check([feature("vision_score_per_min", 0.6)])).rule_name
        == "Average Vision Control"
    )
    assert (
        single_rule(vision_check([feature("vision_score_per_min", 0.4)])).rule_name
        == "Poor Vision Control"
    )
    assert (
        single_rule(vision_check([feature("vision_score_per_min", 0.1)])).rule_name
        == "Very Poor Vision Control"
    )


def test_deaths_per_10_min_bands():
    assert (
        single_rule(combat_stat_check([feature("deaths_per_10_min", 1.49)])).rule_name
        == "Few Deaths"
    )
    assert (
        single_rule(combat_stat_check([feature("deaths_per_10_min", 1.5)])).rule_name
        == "Average Deaths"
    )
    assert (
        single_rule(combat_stat_check([feature("deaths_per_10_min", 2.49)])).rule_name
        == "Average Deaths"
    )
    many = single_rule(combat_stat_check([feature("deaths_per_10_min", 2.5)]))
    assert many.rule_name == "Many Deaths"
    assert many.severity == 4
    too_many = single_rule(combat_stat_check([feature("deaths_per_10_min", 3.5)]))
    assert too_many.rule_name == "Too Many Deaths"
    assert too_many.severity == 5


def test_unknown_features_produce_no_rules():
    assert economy_check([feature("something_else", 999)]) == []
    assert combat_stat_check([feature("cs_total", 200)]) == []
    assert vision_check([]) == []
