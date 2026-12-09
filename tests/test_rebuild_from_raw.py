import runpy
from pathlib import Path

import pytest

import ingest.ingest_pipeline as pipeline
import live.watch_loop as watch_loop_module
import storage.db as db
from features.rebuild import rebuild_all_matches
from ingest.rebuild_from_raw import rebuild_from_raw
from live.watch_loop import WatchLoop
from tests.live_fakes import ME, full_live_game, play_live_game
from tests.riot_fakes import FakeRiotApi, make_riot_match

RIOT_PUUID = "riot-puuid-me"
GAME_END_MS = 1_700_000_000_000
SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "rebuild_from_raw.py"


@pytest.fixture
def db_path(tmp_path):
    path = str(tmp_path / "test.db")
    db.open_connection(path)
    db.init_db()
    yield path
    db.close_connection()


@pytest.fixture
def fake_riot(monkeypatch):
    riot = FakeRiotApi(RIOT_PUUID)
    riot.install(monkeypatch)

    def timeline_with_an_early_death(match_id):
        timeline = riot.fetch_match_timeline(match_id)
        timeline["info"]["frames"][0]["events"].append(
            {
                "type": "CHAMPION_KILL",
                "timestamp": 420000,
                "killerId": 2,
                "victimId": 1,
                "position": {"x": 12100, "y": 1600},
            }
        )
        return timeline

    monkeypatch.setattr(pipeline, "fetch_match_timeline", timeline_with_an_early_death)
    return riot


@pytest.fixture
def no_reviews(monkeypatch):
    monkeypatch.setattr(
        watch_loop_module, "process_finished_match", lambda *args, **kwargs: None
    )


def ingest_riot_game(fake_riot, match_id, game_end_ms):
    fake_riot.publish(make_riot_match(match_id, RIOT_PUUID, "Jhin", game_end_ms))
    assert pipeline.ingest_single_match(match_id, RIOT_PUUID, ranked_only=False)


def store_two_riot_games_and_a_live_game(db_path, fake_riot, monkeypatch) -> int:
    ingest_riot_game(fake_riot, "NA1_1", GAME_END_MS)
    ingest_riot_game(fake_riot, "NA1_2", GAME_END_MS + 3_600_000)
    loop = WatchLoop(db_path, ME, notify=lambda message: None)
    session_key = play_live_game(loop, monkeypatch, full_live_game())
    db.save_review({"match_id": "NA1_1", "review": "good game", "created_at": 1})
    rebuild_all_matches()
    fake_riot.error = RuntimeError("the rebuild must not call Riot")
    return session_key


def table_contents() -> dict[str, list[tuple]]:
    assert db.cursor is not None
    tables = [
        row[0]
        for row in db.cursor.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' "
            "AND name != 'sqlite_sequence' ORDER BY name"
        ).fetchall()
    ]
    return {
        table: sorted(db.cursor.execute(f"SELECT * FROM {table}").fetchall(), key=repr)
        for table in tables
    }


def damage_derived_rows(match_id: str, session_key: int) -> None:
    assert db.cursor is not None
    db.cursor.execute(
        "UPDATE matches SET kills = 99, gold_at_10 = NULL WHERE match_id = ?",
        (match_id,),
    )
    db.cursor.execute("DELETE FROM events WHERE match_id = ?", (match_id,))
    db.cursor.execute("DELETE FROM participant_frames WHERE match_id = ?", (match_id,))
    db.cursor.execute("UPDATE champion_kills SET x = 0 WHERE match_id = ?", (match_id,))
    db.cursor.execute("DELETE FROM features")
    db.cursor.execute("DELETE FROM match_rules")
    db.cursor.execute(
        "UPDATE capture_marks SET cs = 0, kills = 42 WHERE session_key = ?",
        (str(session_key),),
    )
    assert db.connect is not None
    db.connect.commit()


def outcomes(results, outcome):
    return [
        (result.step, result.name) for result in results if result.outcome == outcome
    ]


def test_rebuilding_restores_every_derived_table_from_raw_data_alone(
    db_path, fake_riot, monkeypatch, no_reviews
):
    session_key = store_two_riot_games_and_a_live_game(db_path, fake_riot, monkeypatch)
    before = table_contents()
    assert before["events"] != []
    assert before["features"] != []
    damage_derived_rows("NA1_1", session_key)

    results = rebuild_from_raw()

    assert table_contents() == before
    assert outcomes(results, "failed") == []
    assert ("riot game", "NA1_1") in outcomes(results, "rebuilt")
    assert ("riot game", "NA1_2") in outcomes(results, "rebuilt")
    assert ("live game", str(session_key)) in outcomes(results, "rebuilt")


def test_rebuilding_twice_leaves_every_table_the_same(
    db_path, fake_riot, monkeypatch, no_reviews
):
    session_key = store_two_riot_games_and_a_live_game(db_path, fake_riot, monkeypatch)
    damage_derived_rows("NA1_2", session_key)
    rebuild_from_raw()
    after_first_run = table_contents()

    rebuild_from_raw()

    assert table_contents() == after_first_run


def test_a_game_that_fails_keeps_its_old_rows_and_the_others_are_rebuilt(
    db_path, fake_riot, monkeypatch, no_reviews
):
    session_key = store_two_riot_games_and_a_live_game(db_path, fake_riot, monkeypatch)
    before = table_contents()
    db.insert_raw_riot_payload("NA1_2", "match", {"metadata": {"matchId": "NA1_2"}})
    damage_derived_rows("NA1_1", session_key)

    results = rebuild_from_raw()

    after = table_contents()
    for table in (
        "matches",
        "events",
        "participant_frames",
        "champion_kills",
        "features",
    ):
        assert after[table] == before[table]
    assert outcomes(results, "failed") == [("riot game", "NA1_2")]


def test_games_whose_owner_is_unknown_are_skipped_and_do_not_count_as_failures(
    db_path, fake_riot, monkeypatch, no_reviews
):
    session_key = store_two_riot_games_and_a_live_game(db_path, fake_riot, monkeypatch)
    assert db.cursor is not None
    db.cursor.execute("DELETE FROM capture_marks")
    db.cursor.execute("DELETE FROM matches WHERE match_id = 'NA1_2'")
    assert db.connect is not None
    db.connect.commit()
    before = table_contents()

    results = rebuild_from_raw()

    assert table_contents() == before
    assert outcomes(results, "skipped") == [
        ("riot game", "NA1_2"),
        ("live game", str(session_key)),
    ]
    assert all(result.detail for result in results if result.outcome == "skipped")
    assert outcomes(results, "failed") == []


def run_script(path: str) -> int:
    db.close_connection()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("sys.argv", ["rebuild_from_raw.py", path])
        with pytest.raises(SystemExit) as exit_info:
            runpy.run_path(str(SCRIPT_PATH), run_name="__main__")
    db.open_connection(path)
    return int(exit_info.value.code or 0)


def test_the_script_exits_with_one_only_when_a_game_failed(
    db_path, fake_riot, monkeypatch, no_reviews
):
    store_two_riot_games_and_a_live_game(db_path, fake_riot, monkeypatch)

    assert run_script(db_path) == 0

    db.insert_raw_riot_payload("NA1_2", "match", {"metadata": {"matchId": "NA1_2"}})

    assert run_script(db_path) == 1
