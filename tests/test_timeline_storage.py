import pytest

import ingest.ingest_pipeline as pipeline
import storage.db as db
from ingest.formatters import (
    format_champion_kills,
    format_participants,
    format_positions,
)
from tests.riot_fakes import FakeRiotApi, make_riot_match, make_riot_timeline

PUUID = "riot-puuid-me"
GAME_END_MS = 1_700_000_000_000


@pytest.fixture
def temp_db():
    db.open_connection(":memory:")
    db.init_db()
    yield db
    db.close_connection()


@pytest.fixture
def fake_riot(monkeypatch):
    riot = FakeRiotApi(PUUID)
    riot.install(monkeypatch)
    return riot


def test_participants_keep_team_champion_and_position():
    match = make_riot_match("NA1_1", PUUID, "Jhin", GAME_END_MS)

    assert format_participants(match) == [
        {
            "match_id": "NA1_1",
            "participant_id": 1,
            "puuid": PUUID,
            "team_id": 100,
            "champion_name": "Jhin",
            "team_position": "BOTTOM",
        },
        {
            "match_id": "NA1_1",
            "participant_id": 2,
            "puuid": "riot-puuid-opponent",
            "team_id": 200,
            "champion_name": "Ezreal",
            "team_position": "BOTTOM",
        },
    ]


def test_positions_are_one_row_per_player_per_minute():
    positions = format_positions(make_riot_timeline("NA1_1"))

    assert positions == [
        {"match_id": "NA1_1", "minute": 10, "participant_id": 1, "x": 12000, "y": 1500},
        {"match_id": "NA1_1", "minute": 10, "participant_id": 2, "x": 12500, "y": 1800},
        {"match_id": "NA1_1", "minute": 15, "participant_id": 1, "x": 9000, "y": 4000},
        {"match_id": "NA1_1", "minute": 15, "participant_id": 2, "x": 9400, "y": 4300},
    ]


def test_a_game_end_frame_that_rounds_to_a_stored_minute_is_dropped():
    def frame(timestamp, x):
        return {
            "timestamp": timestamp,
            "participantFrames": {"1": {"position": {"x": x, "y": 0}}},
            "events": [],
        }

    timeline = {
        "metadata": {"matchId": "NA1_1"},
        "info": {
            "frames": [
                frame(0, 100),
                frame(60010, 200),
                frame(80000, 300),
                frame(100000, 400),
            ]
        },
    }

    assert [(row["minute"], row["x"]) for row in format_positions(timeline)] == [
        (0, 100),
        (1, 200),
        (2, 400),
    ]


def test_every_champion_kill_is_kept_with_its_assisters():
    kills = format_champion_kills(make_riot_timeline("NA1_1"))

    assert kills == [
        {
            "match_id": "NA1_1",
            "timestamp": 845000,
            "killer_id": 2,
            "victim_id": 1,
            "assisting_ids": [],
            "x": 9100,
            "y": 4100,
        },
        {
            "match_id": "NA1_1",
            "timestamp": 880000,
            "killer_id": 1,
            "victim_id": 2,
            "assisting_ids": [3, 4],
            "x": 9300,
            "y": 4200,
        },
    ]


def test_ingesting_a_riot_game_stores_its_timeline(temp_db, fake_riot):
    fake_riot.publish(make_riot_match("NA1_1", PUUID, "Jhin", GAME_END_MS))

    pipeline.ingest_single_match("NA1_1", PUUID, ranked_only=False)
    timeline = db.get_timeline("NA1_1")

    assert [p["champion_name"] for p in timeline["participants"]] == ["Jhin", "Ezreal"]
    assert len(timeline["positions"]) == 4
    assert [k["assisting_ids"] for k in timeline["kills"]] == [[], [3, 4]]


def test_storing_a_timeline_twice_keeps_one_copy(temp_db):
    match = make_riot_match("NA1_1", PUUID, "Jhin", GAME_END_MS)
    timeline = make_riot_timeline("NA1_1")

    pipeline.store_timeline(match, timeline)
    pipeline.store_timeline(match, timeline)
    stored = db.get_timeline("NA1_1")

    assert (
        len(stored["participants"]),
        len(stored["positions"]),
        len(stored["kills"]),
    ) == (2, 4, 2)


def test_backfill_stores_timelines_for_riot_games_that_have_none(temp_db, fake_riot):
    fake_riot.publish(make_riot_match("NA1_1", PUUID, "Jhin", GAME_END_MS))
    db.insert_match({"match_id": "NA1_1", "puuid": PUUID})
    db.insert_match({"match_id": "LIVE_1", "puuid": "local:me#1103"})

    stored = pipeline.backfill_timelines()

    assert stored == [{"match_id": "NA1_1", "positions": 4, "kills": 2}]
    assert db.has_timeline("NA1_1")
    assert not db.has_timeline("LIVE_1")


def test_a_second_backfill_stores_and_fetches_nothing(temp_db, fake_riot):
    fake_riot.publish(make_riot_match("NA1_1", PUUID, "Jhin", GAME_END_MS))
    db.insert_match({"match_id": "NA1_1", "puuid": PUUID})
    pipeline.backfill_timelines()
    fake_riot.fetched_match_ids.clear()

    assert pipeline.backfill_timelines() == []
    assert fake_riot.fetched_match_ids == []
