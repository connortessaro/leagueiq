import sqlite3

import pytest

import ingest.ingest_pipeline as pipeline
import storage.db as db
from ingest.formatters import (
    format_champion_kills,
    format_item_purchases,
    format_participant_frames,
    format_participants,
    format_towers_destroyed,
    format_ward_events,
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


def test_frames_are_one_row_per_player_per_minute():
    frames = format_participant_frames(make_riot_timeline("NA1_1"))

    assert [
        (row["minute"], row["participant_id"], row["x"], row["y"]) for row in frames
    ] == [
        (10, 1, 12000, 1500),
        (10, 2, 12500, 1800),
        (15, 1, 9000, 4000),
        (15, 2, 9400, 4300),
    ]


def test_frames_keep_gold_level_health_speed_and_jungle_camps():
    first = format_participant_frames(make_riot_timeline("NA1_1"))[0]

    assert {
        key: first[key]
        for key in (
            "current_gold",
            "level",
            "health",
            "health_max",
            "move_speed",
            "jungle_cs",
        )
    } == {
        "current_gold": 410,
        "level": 8,
        "health": 400,
        "health_max": 1000,
        "move_speed": 345,
        "jungle_cs": 0,
    }


def test_ward_events_keep_who_placed_which_ward_and_when():
    assert format_ward_events(make_riot_timeline("NA1_1")) == [
        {
            "match_id": "NA1_1",
            "timestamp": 850000,
            "participant_id": 1,
            "ward_type": "YELLOW_TRINKET",
        }
    ]


def test_item_purchases_keep_who_bought_what_and_when():
    assert format_item_purchases(make_riot_timeline("NA1_1")) == [
        {
            "match_id": "NA1_1",
            "timestamp": 855000,
            "participant_id": 1,
            "item_id": 2055,
        }
    ]


def bought(timestamp, participant_id, item_id):
    return {
        "type": "ITEM_PURCHASED",
        "timestamp": timestamp,
        "participantId": participant_id,
        "itemId": item_id,
    }


def undid(timestamp, participant_id, before_id, after_id, gold_gain):
    return {
        "type": "ITEM_UNDO",
        "timestamp": timestamp,
        "participantId": participant_id,
        "beforeId": before_id,
        "afterId": after_id,
        "goldGain": gold_gain,
    }


def timeline_with_events(*frames_of_events):
    return {
        "metadata": {"matchId": "NA1_1"},
        "info": {
            "frames": [
                {"timestamp": index * 60_000, "participantFrames": {}, "events": events}
                for index, events in enumerate(frames_of_events)
            ]
        },
    }


def purchases_by_player(timeline):
    return [
        (row["participant_id"], row["item_id"], row["timestamp"])
        for row in format_item_purchases(timeline)
    ]


def test_an_undone_purchase_is_not_a_purchase():
    timeline = timeline_with_events(
        [bought(10_000, 1, 1055), bought(20_000, 1, 1001)],
        [undid(61_000, 1, 1001, 0, 300), bought(62_000, 1, 2003)],
    )

    assert purchases_by_player(timeline) == [(1, 1055, 10_000), (1, 2003, 62_000)]


def test_an_undo_removes_only_that_players_latest_purchase_of_the_item():
    timeline = timeline_with_events(
        [
            bought(1_000, 1, 3340),
            bought(5_000, 1, 2003),
            bought(6_000, 1, 2003),
            bought(7_000, 2, 2003),
            undid(8_000, 1, 2003, 0, 50),
        ]
    )

    assert purchases_by_player(timeline) == [
        (1, 3340, 1_000),
        (1, 2003, 5_000),
        (2, 2003, 7_000),
    ]


def test_undoing_a_sale_keeps_every_purchase():
    timeline = timeline_with_events(
        [
            bought(1_000, 1, 1036),
            {
                "type": "ITEM_SOLD",
                "timestamp": 2_000,
                "participantId": 1,
                "itemId": 1036,
            },
            undid(3_000, 1, 0, 1036, -245),
        ]
    )

    assert purchases_by_player(timeline) == [(1, 1036, 1_000)]


def test_towers_destroyed_skip_other_buildings():
    assert format_towers_destroyed(make_riot_timeline("NA1_1")) == [
        {
            "match_id": "NA1_1",
            "timestamp": 870000,
            "team_id": 100,
            "lane": "BOT_LANE",
            "tower_type": "OUTER_TURRET",
            "x": 10504,
            "y": 1029,
        }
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

    assert [
        (row["minute"], row["x"]) for row in format_participant_frames(timeline)
    ] == [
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
    assert len(timeline["frames"]) == 4
    assert [k["assisting_ids"] for k in timeline["kills"]] == [[], [3, 4]]
    assert [w["ward_type"] for w in timeline["wards"]] == ["YELLOW_TRINKET"]
    assert [i["item_id"] for i in timeline["purchases"]] == [2055]
    assert [t["tower_type"] for t in timeline["towers_destroyed"]] == ["OUTER_TURRET"]


def test_storing_a_timeline_twice_keeps_one_copy(temp_db):
    match = make_riot_match("NA1_1", PUUID, "Jhin", GAME_END_MS)
    timeline = make_riot_timeline("NA1_1")

    pipeline.store_timeline(match, timeline)
    pipeline.store_timeline(match, timeline)
    stored = db.get_timeline("NA1_1")

    assert {table: len(rows) for table, rows in stored.items()} == {
        "participants": 2,
        "frames": 4,
        "kills": 2,
        "wards": 1,
        "purchases": 1,
        "towers_destroyed": 1,
    }


def test_backfill_stores_timelines_for_riot_games_that_have_none(temp_db, fake_riot):
    fake_riot.publish(make_riot_match("NA1_1", PUUID, "Jhin", GAME_END_MS))
    db.insert_match({"match_id": "NA1_1", "puuid": PUUID})
    db.insert_match({"match_id": "LIVE_1", "puuid": "local:me#1103"})

    stored = pipeline.backfill_timelines()

    assert stored == [{"match_id": "NA1_1", "frames": 4, "kills": 2}]
    assert db.has_timeline("NA1_1")
    assert not db.has_timeline("LIVE_1")


def test_a_second_backfill_stores_and_fetches_nothing(temp_db, fake_riot):
    fake_riot.publish(make_riot_match("NA1_1", PUUID, "Jhin", GAME_END_MS))
    db.insert_match({"match_id": "NA1_1", "puuid": PUUID})
    pipeline.backfill_timelines()
    fake_riot.fetched_match_ids.clear()

    assert pipeline.backfill_timelines() == []
    assert fake_riot.fetched_match_ids == []


def test_a_failed_timeline_inside_a_transaction_undoes_only_its_own_rows(temp_db):
    match = make_riot_match("NA1_1", PUUID, "Jhin", GAME_END_MS)
    broken_frame = {"match_id": "NA1_1", "minute": 0, "participant_id": None}

    with db.transaction():
        db.insert_match({"match_id": "NA1_1", "puuid": PUUID})
        with pytest.raises(sqlite3.IntegrityError):
            db.replace_timeline(
                "NA1_1",
                {"participants": format_participants(match), "frames": [broken_frame]},
            )

    assert db.get_match("NA1_1", PUUID) is not None
    assert db.get_timeline("NA1_1")["participants"] == []
