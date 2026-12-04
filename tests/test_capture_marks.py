import pytest

import storage.db as db
from live.capture import CaptureMark


def make_mark(bucket, cs, opponent_gold=None):
    return CaptureMark(
        bucket=bucket,
        game_time=bucket * 30.0 + 5,
        level=6,
        cs=cs,
        gold=2500.0,
        kills=1,
        deaths=0,
        assists=2,
        opponent_gold=opponent_gold,
    ).to_record()


@pytest.fixture
def db_path(tmp_path):
    if db.connect is not None:
        db.close_connection()
    path = str(tmp_path / "test.db")
    db.open_connection(path)
    db.init_db()
    yield path
    db.close_connection()


def test_marks_read_back_ordered_by_bucket(db_path):
    db.insert_capture_mark("local:Me#1", 1000, make_mark(5, 50))
    db.insert_capture_mark("local:Me#1", 1000, make_mark(4, 40, opponent_gold=2400.0))
    db.insert_capture_mark("local:Me#1", 2000, make_mark(1, 10))

    rows = db.get_capture_marks(1000)

    assert [row["bucket"] for row in rows] == [4, 5]
    assert [row["cs"] for row in rows] == [40, 50]
    assert rows[0]["opponent_gold"] == 2400.0
    assert rows[1]["opponent_gold"] is None
    assert rows[0]["puuid"] == "local:Me#1"


def test_same_bucket_is_overwritten(db_path):
    db.insert_capture_mark("local:Me#1", 1000, make_mark(4, 40))
    db.insert_capture_mark("local:Me#1", 1000, make_mark(4, 44))

    rows = db.get_capture_marks(1000)

    assert len(rows) == 1
    assert rows[0]["cs"] == 44


def test_marks_survive_reconnect(db_path):
    db.insert_capture_mark("local:Me#1", 1000, make_mark(4, 40))
    db.insert_capture_mark("local:Me#1", 1000, make_mark(5, 50))
    db.close_connection()

    db.open_connection(db_path)
    db.init_db()
    rows = db.get_capture_marks(1000)

    assert [row["cs"] for row in rows] == [40, 50]
