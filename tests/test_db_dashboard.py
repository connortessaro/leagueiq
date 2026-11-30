import pytest

import storage.db as db


def close_db_if_open():
    if db.connect is not None:
        db.close_connection()


@pytest.fixture
def clean_db(tmp_path):
    close_db_if_open()
    db_path = str(tmp_path / "test.db")
    yield db_path
    close_db_if_open()


def test_live_tip_round_trip(tmp_path):
    db.open_connection(str(tmp_path / "test.db"))
    db.init_db()

    assert db.get_recent_live_tips() == []

    db.insert_live_tip(
        {
            "match_id": "NA1_100",
            "game_time_seconds": 485.0,
            "summary": "Game time: 8 min\nYou: Jinx...",
            "tip": "Farm the next two waves before roaming.",
            "created_at": 123,
        }
    )
    db.insert_live_tip(
        {
            "match_id": "NA1_100",
            "game_time_seconds": 620.0,
            "summary": "Game time: 10 min\nYou: Jinx...",
            "tip": "Darius is roaming; hug tower.",
            "created_at": 124,
        }
    )

    tips = db.get_recent_live_tips()
    assert len(tips) == 2
    assert tips[0]["tip"] == "Darius is roaming; hug tower."
    assert tips[1]["game_time_seconds"] == 485.0

    db.close_connection()


def test_focus_history(tmp_path):
    db.open_connection(str(tmp_path / "test.db"))
    db.init_db()
    db.insert_focus_item(
        {
            "match_id": "NA1_100",
            "rule_name": "Poor Early CS",
            "text": "Farm better",
            "status": "accomplished",
            "created_at": 1,
        }
    )

    history = db.get_focus_history()
    assert len(history) == 1
    assert history[0]["rule_name"] == "Poor Early CS"
    assert history[0]["status"] == "accomplished"

    db.close_connection()


def test_get_table_rows_returns_whitelisted_tables(clean_db):
    db.open_connection(clean_db)
    db.init_db()
    db.insert_focus_item(
        {
            "match_id": "NA1_1",
            "rule_name": "Poor Vision Control",
            "text": "buy wards",
            "status": "open",
            "created_at": 1,
        }
    )
    rows = db.get_table_rows("focus_items")
    assert rows[0]["rule_name"] == "Poor Vision Control"


def test_get_table_rows_rejects_unknown_tables(clean_db):
    db.open_connection(clean_db)
    with pytest.raises(ValueError):
        db.get_table_rows("sqlite_master")


def test_insert_match_accepts_partial_rows_and_migration(clean_db):
    db.open_connection(clean_db)
    db.init_db()
    db.insert_account("local:Me#1103", "Me#1103", "1103")
    db.insert_match(
        {
            "match_id": "NA1_X",
            "puuid": "local:Me#1103",
            "game_duration": 900,
            "champion_name": "Jhin",
            "kills": 5,
            "deaths": 1,
            "assists": 3,
            "cs_at_10": 70,
            "level_at_10": 8,
        }
    )
    row = db.get_match("NA1_X", "local:Me#1103")
    assert row["level_at_10"] == 8
    assert row["vision_score"] is None
    assert row["win"] is None
