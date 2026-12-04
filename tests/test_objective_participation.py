import pytest

import ingest.ingest_pipeline as pipeline
import storage.db as db
from features.feature_builder import build_features
from rules.registry import RULE_GROUPS
from rules.rules_engine import evaluate_rules
from tests.riot_fakes import make_riot_match, make_riot_timeline

MATCH_ID = "NA1_7000"
PUUID = "riot-puuid-me"
ME = 1
ENEMY = 2
ALLY = 3
MY_TEAM = 100
ENEMY_TEAM = 200
OBJECTIVE_GROUPS = (
    "dragon_participation",
    "herald_participation",
    "baron_participation",
    "structure_participation",
)


def monster_kill(monster_type, killer_id, killer_team_id, assisting_ids=()):
    event = {
        "type": "ELITE_MONSTER_KILL",
        "timestamp": 1_200_000,
        "killerId": killer_id,
        "killerTeamId": killer_team_id,
        "monsterType": monster_type,
        "position": {"x": 9866, "y": 4414},
        "bounty": 0,
    }
    if monster_type == "DRAGON":
        event["monsterSubType"] = "FIRE_DRAGON"
    if assisting_ids:
        event["assistingParticipantIds"] = list(assisting_ids)
    return event


def tower_destroyed(killer_id, tower_owner_team_id):
    return {
        "type": "BUILDING_KILL",
        "timestamp": 1_250_000,
        "buildingType": "TOWER_BUILDING",
        "killerId": killer_id,
        "teamId": tower_owner_team_id,
        "laneType": "MID_LANE",
        "towerType": "OUTER_TURRET",
        "position": {"x": 8955, "y": 8510},
        "bounty": 0,
    }


@pytest.fixture
def fresh_db():
    db.open_connection(":memory:")
    db.init_db()
    yield
    db.close_connection()


def rules_after_ingesting(monkeypatch, objective_events):
    timeline = make_riot_timeline(MATCH_ID)
    timeline["info"]["frames"][-1]["events"] += objective_events
    match = make_riot_match(MATCH_ID, PUUID, "Jhin", 1_700_000_000_000)
    monkeypatch.setattr(pipeline, "fetch_match", lambda match_id: match)
    monkeypatch.setattr(pipeline, "fetch_match_timeline", lambda match_id: timeline)
    assert pipeline.ingest_single_match(MATCH_ID, PUUID, ranked_only=False)
    build_features(MATCH_ID, PUUID)
    return {rule.rule_name for rule in evaluate_rules(MATCH_ID, PUUID)}


def objective_rules(rule_names):
    objective_rule_names = {
        rule_name for group in OBJECTIVE_GROUPS for rule_name in RULE_GROUPS[group]
    }
    return rule_names & objective_rule_names


def test_taking_the_rift_herald_counts_as_herald_participation(fresh_db, monkeypatch):
    rules = rules_after_ingesting(
        monkeypatch, [monster_kill("RIFTHERALD", ME, MY_TEAM)]
    )

    assert "Herald Participation" in rules


def test_assisting_on_the_rift_herald_counts_as_herald_participation(
    fresh_db, monkeypatch
):
    rules = rules_after_ingesting(
        monkeypatch, [monster_kill("RIFTHERALD", ALLY, MY_TEAM, assisting_ids=[ME])]
    )

    assert "Herald Participation" in rules


@pytest.mark.parametrize(
    ("objective_event", "expected_rule"),
    [
        (monster_kill("DRAGON", ALLY, MY_TEAM), "No Dragon Participation"),
        (monster_kill("RIFTHERALD", ALLY, MY_TEAM), "No Herald Participation"),
        (monster_kill("BARON_NASHOR", ALLY, MY_TEAM), "No Baron Participation"),
        (tower_destroyed(ALLY, ENEMY_TEAM), "No Structure Pressure"),
        (tower_destroyed(0, ENEMY_TEAM), "No Structure Pressure"),
    ],
)
def test_an_objective_the_team_took_without_the_player_is_flagged(
    fresh_db, monkeypatch, objective_event, expected_rule
):
    rules = rules_after_ingesting(monkeypatch, [objective_event])

    assert objective_rules(rules) == {expected_rule}


def test_objectives_only_the_enemy_took_leave_the_game_unmeasured(
    fresh_db, monkeypatch
):
    rules = rules_after_ingesting(
        monkeypatch,
        [
            monster_kill("DRAGON", ENEMY, ENEMY_TEAM),
            monster_kill("RIFTHERALD", ENEMY, ENEMY_TEAM),
            monster_kill("BARON_NASHOR", ENEMY, ENEMY_TEAM),
            tower_destroyed(ENEMY, MY_TEAM),
        ],
    )

    assert objective_rules(rules) == set()


def test_a_dragon_the_enemy_took_still_counts_when_the_player_assisted(
    fresh_db, monkeypatch
):
    rules = rules_after_ingesting(
        monkeypatch,
        [
            monster_kill("DRAGON", ENEMY, ENEMY_TEAM, assisting_ids=[ME]),
            monster_kill("DRAGON", ALLY, MY_TEAM),
        ],
    )

    assert "Low Dragon Participation" in rules


def test_dragons_the_team_took_without_the_player_do_not_lower_the_count(
    fresh_db, monkeypatch
):
    rules = rules_after_ingesting(
        monkeypatch,
        [
            monster_kill("DRAGON", ME, MY_TEAM),
            monster_kill("DRAGON", ALLY, MY_TEAM, assisting_ids=[ME]),
            monster_kill("DRAGON", ALLY, MY_TEAM),
        ],
    )

    assert "Good Dragon Participation" in rules
