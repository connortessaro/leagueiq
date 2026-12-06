import pytest

import storage.db as db
from analysis.death_patterns import PATTERN_FEATURES
from features.feature_builder import build_features
from rules.rules_engine import evaluate_rules
from tests.timeline_fakes import death_alone, death_outnumbered, store_timeline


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
