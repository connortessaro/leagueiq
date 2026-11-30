import threading

import pytest

import live.watch_loop as watch_loop_module
from live.watch_loop import WatchLoop


class FakeClient:
    def __init__(self, sequence):
        self.sequence = sequence
        self.calls = 0

    def get_live_game(self):
        game = self.sequence[min(self.calls, len(self.sequence) - 1)]
        self.calls += 1
        return game


def make_player(riot_id, champion, team="ORDER", position="BOTTOM", level=7, cs=60):
    return {
        "riotId": riot_id,
        "riotIdGameName": riot_id.split("#")[0],
        "championName": champion,
        "team": team,
        "position": position,
        "level": level,
        "isDead": False,
        "totalGold": 4200,
        "items": [],
        "scores": {"kills": 2, "deaths": 1, "assists": 3, "creepScore": cs},
    }


@pytest.fixture
def clean_db(tmp_path, monkeypatch):
    db_path = str(tmp_path / "test.db")
    watch_loop_module.db.open_connection(db_path)
    watch_loop_module.db.init_db()
    yield db_path
    watch_loop_module.db.close_connection()


def test_watch_loop_runs_a_full_game_headless(clean_db, monkeypatch):
    db = watch_loop_module.db
    loop = WatchLoop(clean_db, "Me#1103", notify=lambda m: None)
    puuid = loop.local_account("Me#1103")

    in_game = {"gameData": {"gameMode": "CLASSIC", "gameTime": 600.0}}
    game_sequence = [in_game, in_game] + [None] * 7
    call_count = {"n": 0}

    def fake_live_game():
        game = game_sequence[min(call_count["n"], len(game_sequence) - 1)]
        call_count["n"] += 1
        return game

    monkeypatch.setattr(
        watch_loop_module.live_client, "get_live_game", fake_live_game
    )
    monkeypatch.setattr(
        watch_loop_module.live_client, "get_playerlist",
        lambda: [make_player("Me#1103", "Jhin")],
    )
    monkeypatch.setattr(
        watch_loop_module.live_client, "get_active_player_name",
        lambda: "Me#1103",
    )
    monkeypatch.setattr(watch_loop_module.live_client, "get_event_data", lambda: None)

    saved = {}

    def fake_process(match_row, notify=None, coach_lines=None):
        saved["match_id"] = match_row["match_id"]
        saved["review"] = "good game"
        saved["session_key"] = loop.capture.session_key
        return {"review": "good game"}

    monkeypatch.setattr(watch_loop_module, "process_finished_match", fake_process)

    loop.poll(puuid)
    assert loop.watcher.state == "in_game"
    loop.poll(puuid)
    assert len(loop.capture.marks) == 1
    for _ in range(7):
        loop.poll(puuid)
    assert loop.watcher.state == "idle"
    assert saved["review"] == "good game"

    assert saved["session_key"] is not None
    rows = db.get_capture_marks(saved["session_key"])
    assert len(rows) == 1
    assert rows[0]["cs"] == 60


def test_local_account_is_keyless(clean_db):
    loop = WatchLoop(clean_db, "Me#1103", notify=lambda m: None)
    assert loop.local_account("Me#1103") == "local:Me#1103"
    assert watch_loop_module.db.account_exists("local:Me#1103")


def test_monitor_silent_without_focus_item(clean_db):
    loop = WatchLoop(clean_db, "Me#1103", notify=lambda m: None)
    assert loop.run_goal_monitor() is None
