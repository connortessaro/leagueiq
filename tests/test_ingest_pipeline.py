import pytest

import ingest.ingest_pipeline as pipeline
import storage.db as db


def make_match(match_id, puuid, **overrides):
    match = {
        "match_id": match_id,
        "puuid": puuid,
        "match_date": 0,
        "game_duration": 1800,
        "champion_name": "Jhin",
        "assists": 3,
        "deaths": 1,
        "gold_earned": 12000,
        "kills": 8,
        "vision_score": 20,
        "role": "DUO_CARRY",
        "lane_minions_killed": 200,
        "jungle_minions_killed": 0,
        "kill_participation": 0.7,
        "game_cs_per_minute": 6.5,
        "total_damage_dealt_to_champions": 25000,
        "win": 1,
        "gold_at_10": 4000,
        "cs_at_10": 80,
        "xp_at_10": 9000,
        "gold_diff_at_15": 500,
    }
    match.update(overrides)
    return match


@pytest.fixture
def temp_db(monkeypatch):
    db.open_connection(":memory:")
    db.init_db()
    yield db
    db.close_db_if_open() if hasattr(db, "close_db_if_open") else None


def test_ingest_single_match_returns_true_for_already_ingested(temp_db, monkeypatch):
    db.insert_match(make_match("NA1_1", "puuid-1"))

    def fail_if_called(*args):
        raise AssertionError("network fetch must not run for an ingested match")

    monkeypatch.setattr(pipeline, "fetch_match", fail_if_called)
    monkeypatch.setattr(pipeline, "fetch_match_timeline", fail_if_called)

    assert pipeline.ingest_single_match("NA1_1", "puuid-1", ranked_only=False) is True
