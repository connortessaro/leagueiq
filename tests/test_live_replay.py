import pytest

import live.watch_loop as watch_loop_module
import storage.db as db
from live.replay import replay_capture
from live.watch_loop import WatchLoop
from tests.live_fakes import ME, full_live_game, play_live_game


@pytest.fixture
def clean_db(tmp_path):
    db_path = str(tmp_path / "test.db")
    db.open_connection(db_path)
    db.init_db()
    yield db_path
    db.close_connection()


@pytest.fixture
def reviewed_rows(monkeypatch):
    rows = []

    def record_review(match_row, notify=None, coach_lines=None):
        rows.append(match_row)
        return None

    monkeypatch.setattr(watch_loop_module, "process_finished_match", record_review)
    return rows


def stored_mark_values(session_key):
    return [
        {field: row[field] for field in db.CAPTURE_MARK_FIELDS}
        for row in db.get_capture_marks(session_key)
    ]


@pytest.mark.parametrize("result", ["Win", "Lose"])
def test_replaying_the_raw_live_data_gives_the_marks_and_row_the_live_run_stored(
    clean_db, monkeypatch, reviewed_rows, result
):
    loop = WatchLoop(clean_db, ME, notify=lambda message: None)
    session_key = play_live_game(loop, monkeypatch, full_live_game(result=result))
    [live_row] = reviewed_rows
    stored_row = db.get_match(live_row["match_id"], live_row["puuid"])
    assert stored_row is not None
    assert stored_row["win"] is (result == "Win")
    assert len(stored_mark_values(session_key)) > 50

    replayed = replay_capture(session_key, ME)

    assert [mark.to_record() for mark in replayed.new_marks] == stored_mark_values(
        session_key
    )
    assert (
        replayed.capture.finalize(
            stored_row["match_id"], stored_row["puuid"], stored_row["match_date"]
        )
        == stored_row
    )


def test_replay_finds_the_player_by_riot_id_when_the_snapshot_has_no_active_player(
    clean_db, monkeypatch, reviewed_rows
):
    payloads = full_live_game()
    for payload in payloads:
        del payload["activePlayer"]
    loop = WatchLoop(clean_db, ME, notify=lambda message: None)
    session_key = play_live_game(loop, monkeypatch, payloads)

    replayed = replay_capture(session_key, ME)

    assert [mark.to_record() for mark in replayed.new_marks] == stored_mark_values(
        session_key
    )


def test_replaying_a_session_with_no_raw_data_gives_no_marks(clean_db):
    replayed = replay_capture(123, ME)

    assert replayed.new_marks == []
    assert replayed.capture.last is None
