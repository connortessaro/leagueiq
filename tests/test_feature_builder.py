import pytest

import storage.db as db
from analysis.death_patterns import PATTERN_FEATURES
from features.feature_builder import build_features
from rules.rules_engine import evaluate_rules
from tests.timeline_fakes import (
    ALLY,
    ME,
    death_alone,
    death_outnumbered,
    purchase,
    store_timeline,
)


def match_row(match_id="NA1_1", puuid="p1", **overrides):
    row = {
        "match_id": match_id,
        "puuid": puuid,
        "match_date": 1_796_055_394_000,
        "game_duration": 1500,
        "champion_name": "Jhin",
        "assists": 6,
        "deaths": 4,
        "gold_earned": 12000,
        "kills": 17,
        "vision_score": 30,
        "role": "CARRY",
        "lane_minions_killed": 200,
        "jungle_minions_killed": 10,
        "kill_participation": 0.6,
        "game_cs_per_minute": 6.9,
        "total_damage_dealt_to_champions": 12500,
        "win": 1,
        "gold_at_10": 4500,
        "cs_at_10": 75,
        "xp_at_10": 4200,
        "gold_diff_at_15": 800,
    }
    row.update(overrides)
    return row


def event(match_id, puuid, event_type, timestamp, participant_id=1):
    return {
        "match_id": match_id,
        "puuid": puuid,
        "timestamp": timestamp,
        "event_type": event_type,
        "participant_id": participant_id,
    }


def seed_match(tmp_path, match_id="NA1_1", puuid="p1"):
    db.open_connection(str(tmp_path / "test.db"))
    db.init_db()
    db.insert_match(match_row(match_id, puuid))


def feature_values(match_id, puuid):
    return {
        row["feature_name"]: row["feature_value"]
        for row in db.get_features(match_id, puuid)
    }


def test_build_features_computes_per_minute_values(tmp_path):
    seed_match(tmp_path)
    count = build_features("NA1_1", "p1")
    values = feature_values("NA1_1", "p1")
    db.close_connection()

    assert count > 0
    assert values["gold_per_min"] == 480.0
    assert values["vision_score_per_min"] == 1.2
    assert values["damage_per_min"] == 500.0
    assert values["cs_total"] == 210


def test_deaths_become_deaths_per_10_min(tmp_path):
    seed_match(tmp_path)
    build_features("NA1_1", "p1")
    values = feature_values("NA1_1", "p1")
    db.close_connection()

    assert values["deaths_per_10_min"] == 1.6


def test_missing_deaths_make_no_deaths_feature(tmp_path):
    db.open_connection(str(tmp_path / "test.db"))
    db.init_db()
    db.insert_match(match_row("NA1_1", "p1", deaths=None))
    build_features("NA1_1", "p1")
    values = feature_values("NA1_1", "p1")
    db.close_connection()

    assert "deaths_per_10_min" not in values


def test_eleven_deaths_in_a_long_game_are_flagged_end_to_end(tmp_path):
    db.open_connection(str(tmp_path / "test.db"))
    db.init_db()
    db.insert_match(match_row("NA1_1", "p1", deaths=11, game_duration=2275))
    build_features("NA1_1", "p1")
    rules = evaluate_rules("NA1_1", "p1")
    db.close_connection()

    flagged = {rule.rule_name: rule.severity for rule in rules}
    assert flagged["Many Deaths"] == 4


def test_build_features_is_idempotent(tmp_path):
    seed_match(tmp_path)
    build_features("NA1_1", "p1")
    second_count = build_features("NA1_1", "p1")
    db.close_connection()

    assert second_count == 0


def test_objective_events_become_features(tmp_path):
    seed_match(tmp_path)
    db.insert_event(event("NA1_1", "p1", "DRAGON_PARTICIPATION", 600_000))
    db.insert_event(event("NA1_1", "p1", "DRAGON_PARTICIPATION", 900_000))
    db.insert_event(event("NA1_1", "p1", "BARON_PARTICIPATION", 1_200_000))
    build_features("NA1_1", "p1")

    dragon_features = [
        row["feature_value"]
        for row in db.get_features("NA1_1", "p1")
        if row["feature_name"] == "dragon_participation"
    ]
    values = feature_values("NA1_1", "p1")
    db.close_connection()

    assert values["baron_participation"] == 1
    assert dragon_features == [1, 1]


def test_rules_cover_kill_participation_end_to_end(tmp_path):
    seed_match(tmp_path)
    build_features("NA1_1", "p1")
    rules = evaluate_rules("NA1_1", "p1")
    db.close_connection()

    names = [rule.rule_name for rule in rules]
    assert "Good Kill Participation" in names


def test_rules_cover_all_match_stats_end_to_end(tmp_path):
    seed_match(tmp_path)
    db.insert_event(event("NA1_1", "p1", "EARLY_DEATH", 120_000))
    db.insert_event(event("NA1_1", "p1", "EARLY_DEATH", 300_000))
    build_features("NA1_1", "p1")
    rules = evaluate_rules("NA1_1", "p1")
    db.close_connection()

    names = [rule.rule_name for rule in rules]
    assert "Excellent Gold Income" in names
    assert "Good Early CS" in names
    assert "Good Early XP" in names
    assert "Strong Gold Lead" in names
    assert "Average Damage Output" in names
    assert "Good Vision Control" in names
    assert names.count("Early Deaths") == 1


def test_deaths_in_a_stored_timeline_become_pattern_counts(tmp_path):
    seed_match(tmp_path)
    store_timeline(
        "NA1_1",
        "p1",
        [death_alone(5), death_alone(16), death_outnumbered(17), death_outnumbered(18)],
        last_minute=20,
        ally_near_minutes={14, 15, 16},
    )
    build_features("NA1_1", "p1")
    values = feature_values("NA1_1", "p1")
    db.close_connection()

    assert {name: values[name] for name in PATTERN_FEATURES.values()} == {
        "lane_deaths": 1,
        "caught_alone_deaths": 0,
        "outnumbered_deaths": 2,
        "teamfight_deaths": 0,
        "even_fight_deaths": 1,
    }
    assert values["teammate_near_share"] == pytest.approx(3 / 7)


def test_deaths_before_14_minutes_are_counted(tmp_path):
    seed_match(tmp_path)
    store_timeline(
        "NA1_1",
        "p1",
        [death_alone(5), death_outnumbered(13), death_alone(14), death_alone(16)],
    )
    build_features("NA1_1", "p1")
    values = feature_values("NA1_1", "p1")
    db.close_connection()

    assert values["deaths_before_14_min"] == 2


def test_a_game_with_no_early_deaths_counts_zero_deaths_before_14_minutes(tmp_path):
    seed_match(tmp_path)
    store_timeline("NA1_1", "p1", [death_alone(16)])
    build_features("NA1_1", "p1")
    values = feature_values("NA1_1", "p1")
    db.close_connection()

    assert values["deaths_before_14_min"] == 0


def catalog_item(item_id, name, total_gold, tags, builds_into_count, depth):
    return {
        "item_id": item_id,
        "name": name,
        "total_gold": total_gold,
        "tags": tags,
        "builds_into_count": builds_into_count,
        "depth": depth,
        "version": "16.23.1",
    }


ITEM_CATALOG_16_23 = [
    catalog_item(3340, "Stealth Ward", 0, '["Trinket", "Vision"]', 0, None),
    catalog_item(2003, "Health Potion", 50, '["Consumable"]', 0, None),
    catalog_item(1055, "Doran's Blade", 450, '["Damage", "Lane"]', 0, None),
    catalog_item(3877, "Bloodsong", 400, '["GoldPer", "Lane"]', 0, 2),
    catalog_item(1038, "B. F. Sword", 1300, '["Damage"]', 3, None),
    catalog_item(3006, "Berserker's Greaves", 1100, '["AttackSpeed", "Boots"]', 1, 2),
    catalog_item(3172, "Gunmetal Greaves", 1100, '["AttackSpeed", "LifeSteal"]', 0, 3),
    catalog_item(3041, "Mejai's Soulstealer", 1500, '["SpellDamage"]', 0, 2),
    catalog_item(
        3032, "Yun Tal Wildarrows", 3000, '["CriticalStrike", "Damage"]', 0, 3
    ),
    catalog_item(6676, "The Collector", 3000, '["CriticalStrike", "Damage"]', 0, 3),
    catalog_item(3031, "Infinity Edge", 3500, '["CriticalStrike", "Damage"]', 0, 2),
    catalog_item(3036, "Lord Dominik's Regards", 3300, '["CriticalStrike"]', 0, 3),
]

ITEM_MINUTE_FEATURES = ("first_item_minute", "second_item_minute", "third_item_minute")


def test_a_completed_item_builds_into_nothing_has_depth_two_or_more_and_costs_2000_gold(
    tmp_path,
):
    seed_match(tmp_path)
    db.replace_item_catalog(ITEM_CATALOG_16_23)
    store_timeline(
        "NA1_1",
        "p1",
        [],
        purchases=[
            purchase(ME, 0, 3340),
            purchase(ME, 60, 1055),
            purchase(ME, 60, 2003),
            purchase(ME, 360, 1038),
            purchase(ALLY, 480, 6676),
            purchase(ME, 540, 3006),
            purchase(ME, 540, 3877),
            purchase(ME, 690, 3032),
            purchase(ME, 900, 3172),
            purchase(ME, 960, 3041),
            purchase(ME, 1080, 6676),
            purchase(ME, 1485, 3031),
            purchase(ME, 1800, 3036),
        ],
    )
    build_features("NA1_1", "p1")
    values = feature_values("NA1_1", "p1")
    db.close_connection()

    assert {name: values[name] for name in ITEM_MINUTE_FEATURES} == {
        "first_item_minute": 11.5,
        "second_item_minute": 18.0,
        "third_item_minute": 24.75,
    }


def test_only_the_items_the_player_completed_become_features(tmp_path):
    seed_match(tmp_path)
    db.replace_item_catalog(ITEM_CATALOG_16_23)
    store_timeline(
        "NA1_1",
        "p1",
        [],
        purchases=[purchase(ME, 600, 999_999), purchase(ME, 720, 6676)],
    )
    build_features("NA1_1", "p1")
    values = feature_values("NA1_1", "p1")
    db.close_connection()

    assert values["first_item_minute"] == 12.0
    assert "second_item_minute" not in values
    assert "third_item_minute" not in values


def test_without_an_item_catalog_a_game_has_no_item_timing(tmp_path):
    seed_match(tmp_path)
    store_timeline("NA1_1", "p1", [death_alone(5)], purchases=[purchase(ME, 720, 6676)])
    build_features("NA1_1", "p1")
    values = feature_values("NA1_1", "p1")
    db.close_connection()

    assert set(values).isdisjoint(ITEM_MINUTE_FEATURES)
    assert values["deaths_before_14_min"] == 1


def test_pattern_deaths_are_flagged_end_to_end(tmp_path):
    seed_match(tmp_path)
    store_timeline(
        "NA1_1", "p1", [death_alone(20), death_outnumbered(17), death_outnumbered(18)]
    )
    build_features("NA1_1", "p1")
    rules = {rule.rule_name: rule.severity for rule in evaluate_rules("NA1_1", "p1")}
    db.close_connection()

    assert rules["Outnumbered: 2+ deaths"] == 4
    assert rules["Caught alone: 1 death"] == 2
    assert rules["Lane death: no deaths"] == 1
    assert rules["Often away from your team"] == 4


def test_game_without_a_timeline_has_no_pattern_features(tmp_path):
    seed_match(tmp_path)
    build_features("NA1_1", "p1")
    values = feature_values("NA1_1", "p1")
    db.close_connection()

    assert set(values).isdisjoint({*PATTERN_FEATURES.values(), "teammate_near_share"})


def test_game_that_ended_before_14_minutes_has_no_teammate_share(tmp_path):
    seed_match(tmp_path)
    store_timeline("NA1_1", "p1", [death_alone(10)], last_minute=13)
    build_features("NA1_1", "p1")
    values = feature_values("NA1_1", "p1")
    db.close_connection()

    assert values["lane_deaths"] == 1
    assert "teammate_near_share" not in values


def test_a_failed_feature_insert_leaves_no_features_so_the_game_is_built_again(
    tmp_path, monkeypatch
):
    seed_match(tmp_path)
    real_insert_feature = db.insert_feature
    inserted_features = []

    def fail_on_third_feature(feature):
        if len(inserted_features) == 2:
            raise RuntimeError("disk full")
        real_insert_feature(feature)
        inserted_features.append(feature)

    monkeypatch.setattr(db, "insert_feature", fail_on_third_feature)

    with pytest.raises(RuntimeError):
        build_features("NA1_1", "p1")
    remaining = db.get_features("NA1_1", "p1")
    exists = db.features_exist("NA1_1", "p1")
    db.close_connection()

    assert remaining == []
    assert exists is False
