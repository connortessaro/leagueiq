import pytest

import storage.db as db

PUUID = "riot-puuid-me"


@pytest.fixture
def temp_db():
    db.open_connection(":memory:")
    db.init_db()
    yield db
    db.close_connection()


def store_game(match_id: str, match_date: int, lane: str, role: str = "CARRY"):
    db.insert_match(
        {"match_id": match_id, "puuid": PUUID, "match_date": match_date, "role": role}
    )
    db.replace_timeline(
        match_id,
        {
            "participants": [
                {
                    "match_id": match_id,
                    "participant_id": 1,
                    "puuid": PUUID,
                    "team_id": 100,
                    "champion_name": "Jhin",
                    "team_position": lane,
                },
                {
                    "match_id": match_id,
                    "participant_id": 2,
                    "puuid": "someone-else",
                    "team_id": 200,
                    "champion_name": "Ezreal",
                    "team_position": "TOP",
                },
            ]
        },
    )


def test_recent_lanes_come_from_the_lane_riot_assigned_you_newest_first(temp_db):
    store_game("NA1_1", 1000, "BOTTOM", role="DUO")
    store_game("NA1_2", 2000, "UTILITY", role="SUPPORT")
    store_game("NA1_3", 3000, "BOTTOM", role="CARRY")

    assert db.get_recent_lanes(PUUID, 2) == ["BOTTOM", "UTILITY"]


def test_lane_for_a_game_is_your_assigned_lane(temp_db):
    store_game("NA1_1", 1000, "BOTTOM", role="DUO")

    assert db.get_lane("NA1_1", PUUID) == "BOTTOM"
    assert db.get_lane("NA1_MISSING", PUUID) is None
