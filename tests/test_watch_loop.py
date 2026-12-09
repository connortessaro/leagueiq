import sqlite3
from types import SimpleNamespace

import pytest

import live.capture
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

    in_game = {"gameData": {"gameMode": "CLASSIC", "gameTime": 1800.0}}
    game_sequence = [in_game, in_game] + [None] * 7
    call_count = {"n": 0}

    def fake_live_game():
        game = game_sequence[min(call_count["n"], len(game_sequence) - 1)]
        call_count["n"] += 1
        return game

    monkeypatch.setattr(watch_loop_module.live_client, "get_live_game", fake_live_game)
    monkeypatch.setattr(
        watch_loop_module.live_client,
        "get_playerlist",
        lambda: [make_player("Me#1103", "Jhin")],
    )
    monkeypatch.setattr(
        watch_loop_module.live_client,
        "get_active_player_name",
        lambda: "Me#1103",
    )
    monkeypatch.setattr(watch_loop_module.live_client, "get_event_data", lambda: None)

    saved = {}

    def fake_process(match_row, notify=None, coach_lines=None):
        saved["match_id"] = match_row["match_id"]
        saved["review"] = "good game"
        return {"review": "good game"}

    monkeypatch.setattr(watch_loop_module, "process_finished_match", fake_process)

    loop.poll(puuid)
    assert loop.watcher.state == "in_game"
    loop.poll(puuid)
    assert len(loop.capture.marks) == 1
    session_key = loop.capture.session_key
    for _ in range(7):
        loop.poll(puuid)
    assert loop.watcher.state == "idle"
    assert saved["review"] == "good game"

    assert session_key is not None
    rows = db.get_capture_marks(session_key)
    assert len(rows) == 1
    assert rows[0]["cs"] == 60


def test_local_account_is_keyless(clean_db):
    loop = WatchLoop(clean_db, "Me#1103", notify=lambda m: None)
    assert loop.local_account("Me#1103") == "local:Me#1103"
    assert watch_loop_module.db.account_exists("local:Me#1103")


def test_monitor_silent_without_focus_item(clean_db):
    loop = WatchLoop(clean_db, "Me#1103", notify=lambda m: None)
    assert loop.run_goal_monitor() is None


RIOT_PUUID = "riot-puuid-me"
KEY_LINK = "https://developer.riotgames.com/"


class FakeClock:
    def __init__(self):
        self.seconds = 1_000_000.0

    def now(self):
        return self.seconds

    def advance(self, seconds):
        self.seconds += seconds


class ReviewRecorder:
    def __init__(self):
        self.match_summaries: list[dict] = []

    def generate_review(
        self,
        match_summary,
        rules,
        previous_focus,
        previous_outcome,
        coach_lines=None,
        main_problem=None,
        next_drill=None,
    ):
        self.match_summaries.append(match_summary)
        return {
            "review": "good game",
            "focus": {"rule_name": "Poor Vision Control", "text": "ward more"},
        }


def reviewed_match_ids():
    return [row["match_id"] for row in watch_loop_module.db.get_recent_reviews()]


@pytest.fixture
def riot_setup(clean_db, monkeypatch):
    import coach.loop
    from tests.riot_fakes import FakeRiotApi

    fake_riot = FakeRiotApi(RIOT_PUUID)
    fake_riot.install(monkeypatch)
    recorder = ReviewRecorder()
    monkeypatch.setattr(coach.loop, "generate_review", recorder.generate_review)
    monkeypatch.setenv("RIOT_API_KEY", "test-key")
    clock = FakeClock()
    monkeypatch.setattr(live.capture, "time", SimpleNamespace(time=clock.now))
    messages: list[str] = []
    loop = WatchLoop(clean_db, "Me#1103", notify=messages.append, now=clock.now)
    return loop, fake_riot, recorder, clock, messages


def play_one_game(loop, monkeypatch, champion="Jhin", game_time=1800.0, events=None):
    in_game = {"gameData": {"gameMode": "CLASSIC", "gameTime": game_time}}
    game_sequence = [in_game, in_game] + [None] * 7
    calls = {"n": 0}

    def fake_live_game():
        game = game_sequence[min(calls["n"], len(game_sequence) - 1)]
        calls["n"] += 1
        return game

    monkeypatch.setattr(watch_loop_module.live_client, "get_live_game", fake_live_game)
    monkeypatch.setattr(
        watch_loop_module.live_client,
        "get_playerlist",
        lambda: [make_player("Me#1103", champion)],
    )
    monkeypatch.setattr(
        watch_loop_module.live_client, "get_active_player_name", lambda: "Me#1103"
    )
    monkeypatch.setattr(watch_loop_module.live_client, "get_event_data", lambda: events)

    local_puuid = loop.local_account("Me#1103")
    for _ in range(len(game_sequence)):
        loop.poll(local_puuid)
    assert loop.watcher.state == "idle"
    return local_puuid


def publish_the_game_just_played(fake_riot, clock, champion="Jhin"):
    from tests.riot_fakes import make_riot_match

    game_end_ms = int(clock.now() * 1000)
    fake_riot.publish(make_riot_match("NA1_REAL", RIOT_PUUID, champion, game_end_ms))


def test_review_waits_for_riot_match_and_uses_its_data(riot_setup, monkeypatch):
    loop, fake_riot, recorder, clock, messages = riot_setup
    loop.connect_riot_account()

    local_puuid = play_one_game(loop, monkeypatch)
    assert reviewed_match_ids() == []

    clock.advance(30)
    loop.poll(local_puuid)
    assert reviewed_match_ids() == []

    publish_the_game_just_played(fake_riot, clock)
    clock.advance(30)
    loop.poll(local_puuid)

    assert reviewed_match_ids() == ["NA1_REAL"]
    stored = watch_loop_module.db.get_match("NA1_REAL", RIOT_PUUID)
    assert stored is not None
    assert stored["win"] is True
    assert stored["vision_score"] == 25
    assert recorder.match_summaries[0]["vision_score"] == 25


def test_capture_row_is_reviewed_when_riot_data_never_arrives(riot_setup, monkeypatch):
    loop, fake_riot, recorder, clock, messages = riot_setup
    loop.connect_riot_account()

    local_puuid = play_one_game(loop, monkeypatch)
    clock.advance(14 * 60)
    loop.poll(local_puuid)
    assert reviewed_match_ids() == []

    clock.advance(60)
    loop.poll(local_puuid)

    reviewed = reviewed_match_ids()
    assert len(reviewed) == 1
    assert reviewed[0].startswith("LIVE_")
    assert recorder.match_summaries[0]["win"] is None


def test_key_rejected_at_startup_points_to_portal_and_reviews_capture(
    riot_setup, monkeypatch
):
    from ingest.riot_client import RiotKeyRejected

    loop, fake_riot, recorder, clock, messages = riot_setup
    fake_riot.error = RiotKeyRejected("401")
    loop.connect_riot_account()
    assert any(KEY_LINK in message for message in messages)

    play_one_game(loop, monkeypatch)

    reviewed = reviewed_match_ids()
    assert len(reviewed) == 1
    assert reviewed[0].startswith("LIVE_")


def test_key_rejected_during_lookup_points_to_portal_and_reviews_capture(
    riot_setup, monkeypatch
):
    from ingest.riot_client import RiotKeyRejected

    loop, fake_riot, recorder, clock, messages = riot_setup
    loop.connect_riot_account()
    fake_riot.error = RiotKeyRejected("403")

    play_one_game(loop, monkeypatch)

    assert any(KEY_LINK in message for message in messages)
    reviewed = reviewed_match_ids()
    assert len(reviewed) == 1
    assert reviewed[0].startswith("LIVE_")


def test_riot_server_errors_are_retried_later(riot_setup, monkeypatch):
    from ingest.riot_client import RiotError

    loop, fake_riot, recorder, clock, messages = riot_setup
    loop.connect_riot_account()
    fake_riot.error = RiotError("503")

    local_puuid = play_one_game(loop, monkeypatch)
    assert reviewed_match_ids() == []

    fake_riot.error = None
    publish_the_game_just_played(fake_riot, clock)
    clock.advance(30)
    loop.poll(local_puuid)

    assert reviewed_match_ids() == ["NA1_REAL"]


def test_without_a_key_the_capture_row_is_reviewed_right_away(riot_setup, monkeypatch):
    loop, fake_riot, recorder, clock, messages = riot_setup
    monkeypatch.delenv("RIOT_API_KEY")
    fake_riot.error = AssertionError("Riot API must not be called without a key")
    loop.connect_riot_account()

    play_one_game(loop, monkeypatch)

    reviewed = reviewed_match_ids()
    assert len(reviewed) == 1
    assert reviewed[0].startswith("LIVE_")


def stored_live_champions():
    return sorted(
        row["champion_name"] for row in watch_loop_module.db.get_live_matches()
    )


def test_game_is_stored_as_soon_as_it_ends(riot_setup, monkeypatch):
    loop, fake_riot, recorder, clock, messages = riot_setup
    loop.connect_riot_account()

    play_one_game(loop, monkeypatch)

    assert stored_live_champions() == ["Jhin"]
    assert reviewed_match_ids() == []


def test_riot_row_replaces_the_stored_live_row(riot_setup, monkeypatch):
    loop, fake_riot, recorder, clock, messages = riot_setup
    loop.connect_riot_account()

    local_puuid = play_one_game(loop, monkeypatch)
    publish_the_game_just_played(fake_riot, clock)
    clock.advance(30)
    loop.poll(local_puuid)

    assert reviewed_match_ids() == ["NA1_REAL"]
    assert stored_live_champions() == []


def test_a_second_game_does_not_drop_the_first_games_review(riot_setup, monkeypatch):
    from ingest.riot_client import RiotError

    loop, fake_riot, recorder, clock, messages = riot_setup
    loop.connect_riot_account()
    fake_riot.error = RiotError("503")

    play_one_game(loop, monkeypatch, champion="Jhin")
    clock.advance(5 * 60)
    local_puuid = play_one_game(loop, monkeypatch, champion="Ahri")
    clock.advance(20 * 60)
    loop.poll(local_puuid)

    assert len(reviewed_match_ids()) == 2
    assert stored_live_champions() == ["Ahri", "Jhin"]


def test_a_waiting_lookup_does_not_take_the_next_game_on_the_same_champion(
    riot_setup, monkeypatch
):
    from ingest.riot_client import RiotError
    from tests.riot_fakes import make_riot_match

    loop, fake_riot, recorder, clock, messages = riot_setup
    loop.connect_riot_account()
    fake_riot.error = RiotError("503")

    play_one_game(loop, monkeypatch, champion="Jhin")
    first_game_end_ms = int(clock.now() * 1000)
    clock.advance(12 * 60)
    local_puuid = play_one_game(loop, monkeypatch, champion="Jhin")
    second_game_end_ms = int(clock.now() * 1000)

    fake_riot.error = None
    fake_riot.publish(
        make_riot_match("NA1_FIRST", RIOT_PUUID, "Jhin", first_game_end_ms)
    )
    fake_riot.publish(
        make_riot_match("NA1_SECOND", RIOT_PUUID, "Jhin", second_game_end_ms)
    )
    clock.advance(30)
    loop.poll(local_puuid)

    assert sorted(reviewed_match_ids()) == ["NA1_FIRST", "NA1_SECOND"]


def test_a_restarted_watcher_reviews_the_game_left_waiting(
    riot_setup, monkeypatch, clean_db
):
    loop, fake_riot, recorder, clock, messages = riot_setup
    loop.connect_riot_account()
    play_one_game(loop, monkeypatch)

    restarted = WatchLoop(clean_db, "Me#1103", notify=messages.append, now=clock.now)
    restarted.connect_riot_account()
    local_puuid = restarted.local_account("Me#1103")
    restarted.resume_unreviewed_games()
    clock.advance(20 * 60)
    restarted.poll(local_puuid)

    reviewed = reviewed_match_ids()
    assert len(reviewed) == 1
    assert reviewed[0].startswith("LIVE_")


def test_restart_does_not_regrade_games_already_reviewed(
    riot_setup, monkeypatch, clean_db
):
    monkeypatch.delenv("RIOT_API_KEY")
    loop, fake_riot, recorder, clock, messages = riot_setup
    loop.connect_riot_account()
    play_one_game(loop, monkeypatch)
    assert len(reviewed_match_ids()) == 1

    restarted = WatchLoop(clean_db, "Me#1103", notify=messages.append, now=clock.now)
    restarted.connect_riot_account()
    local_puuid = restarted.local_account("Me#1103")
    restarted.resume_unreviewed_games()
    clock.advance(20 * 60)
    restarted.poll(local_puuid)

    assert len(reviewed_match_ids()) == 1


def test_a_game_under_15_minutes_is_not_stored_or_graded(riot_setup, monkeypatch):
    loop, fake_riot, recorder, clock, messages = riot_setup
    loop.connect_riot_account()
    drill_id = watch_loop_module.db.insert_focus_item(
        {
            "match_id": None,
            "rule_name": "Many Deaths",
            "text": "stay alive",
            "status": "open",
            "created_at": 1,
        }
    )

    local_puuid = play_one_game(loop, monkeypatch, game_time=200.0)
    clock.advance(20 * 60)
    loop.poll(local_puuid)

    assert reviewed_match_ids() == []
    assert stored_live_champions() == []
    assert fake_riot.fetched_match_ids == []
    open_drill = watch_loop_module.db.get_open_focus_item()
    assert open_drill is not None and open_drill["id"] == drill_id


def test_riot_is_not_asked_while_a_game_is_running(riot_setup, monkeypatch):
    from ingest.riot_client import RiotError

    loop, fake_riot, recorder, clock, messages = riot_setup
    loop.connect_riot_account()
    fake_riot.error = RiotError("503")
    play_one_game(loop, monkeypatch)
    fake_riot.error = None
    publish_the_game_just_played(fake_riot, clock)

    in_game = {"gameData": {"gameMode": "CLASSIC", "gameTime": 300.0}}
    monkeypatch.setattr(watch_loop_module.live_client, "get_live_game", lambda: in_game)
    local_puuid = loop.local_account("Me#1103")
    for _ in range(3):
        clock.advance(30)
        loop.poll(local_puuid)

    assert loop.watcher.state == "in_game"
    assert fake_riot.fetched_match_ids == []
    assert reviewed_match_ids() == []


def poll_while_idle(loop, monkeypatch):
    monkeypatch.setattr(watch_loop_module.live_client, "get_live_game", lambda: None)
    loop.poll(loop.local_account("Me#1103"))


def test_riot_account_connects_on_a_later_poll_after_a_failed_start(
    riot_setup, monkeypatch
):
    import requests

    loop, fake_riot, recorder, clock, messages = riot_setup
    fake_riot.error = requests.ConnectionError("network down")
    loop.connect_riot_account()
    fake_riot.error = None
    clock.advance(60)
    poll_while_idle(loop, monkeypatch)

    local_puuid = play_one_game(loop, monkeypatch)
    publish_the_game_just_played(fake_riot, clock)
    clock.advance(30)
    loop.poll(local_puuid)

    assert reviewed_match_ids() == ["NA1_REAL"]


def test_riot_account_is_retried_once_a_minute_and_reported_once(
    riot_setup, monkeypatch
):
    import requests

    loop, fake_riot, recorder, clock, messages = riot_setup
    fake_riot.error = requests.ConnectionError("network down")
    loop.connect_riot_account()
    for _ in range(4):
        clock.advance(30)
        poll_while_idle(loop, monkeypatch)

    assert fake_riot.account_requests == 3
    assert len(messages) == 1


def test_a_rejected_key_is_not_retried(riot_setup, monkeypatch):
    from ingest.riot_client import RiotKeyRejected

    loop, fake_riot, recorder, clock, messages = riot_setup
    fake_riot.error = RiotKeyRejected("401")
    loop.connect_riot_account()
    fake_riot.error = None
    for _ in range(3):
        clock.advance(60)
        poll_while_idle(loop, monkeypatch)

    assert fake_riot.account_requests == 1


def test_riot_account_is_not_retried_while_a_game_is_running(riot_setup, monkeypatch):
    import requests

    loop, fake_riot, recorder, clock, messages = riot_setup
    fake_riot.error = requests.ConnectionError("network down")
    loop.connect_riot_account()
    fake_riot.error = None

    in_game = {"gameData": {"gameMode": "CLASSIC", "gameTime": 300.0}}
    monkeypatch.setattr(watch_loop_module.live_client, "get_live_game", lambda: in_game)
    monkeypatch.setattr(
        watch_loop_module.live_client,
        "get_playerlist",
        lambda: [make_player("Me#1103", "Jhin")],
    )
    monkeypatch.setattr(
        watch_loop_module.live_client, "get_active_player_name", lambda: "Me#1103"
    )
    monkeypatch.setattr(watch_loop_module.live_client, "get_event_data", lambda: None)
    local_puuid = loop.local_account("Me#1103")
    for _ in range(3):
        clock.advance(60)
        loop.poll(local_puuid)

    assert loop.watcher.state == "in_game"
    assert fake_riot.account_requests == 1


def game_end_events(result):
    return {
        "Events": [
            {"EventID": 0, "EventName": "GameStart", "EventTime": 0.0},
            {
                "EventID": 1,
                "EventName": "GameEnd",
                "EventTime": 1800.0,
                "Result": result,
            },
        ]
    }


@pytest.mark.parametrize("result, win", [("Win", True), ("Lose", False)])
def test_a_game_seen_only_live_keeps_its_result(riot_setup, monkeypatch, result, win):
    loop, fake_riot, recorder, clock, messages = riot_setup
    monkeypatch.delenv("RIOT_API_KEY")
    loop.connect_riot_account()

    play_one_game(loop, monkeypatch, events=game_end_events(result))

    assert recorder.match_summaries[0]["win"] is win


def test_a_game_with_no_game_end_event_has_no_result(riot_setup, monkeypatch):
    loop, fake_riot, recorder, clock, messages = riot_setup
    monkeypatch.delenv("RIOT_API_KEY")
    loop.connect_riot_account()

    play_one_game(loop, monkeypatch, events=None)

    assert recorder.match_summaries[0]["win"] is None


def test_a_poll_that_raises_does_not_stop_the_watcher(clean_db, monkeypatch):
    monkeypatch.delenv("RIOT_API_KEY", raising=False)
    messages: list[str] = []
    loop = WatchLoop(clean_db, "Me#1103", notify=messages.append)
    polls = {"n": 0}

    def live_game_that_breaks_once_then_is_interrupted():
        polls["n"] += 1
        if polls["n"] == 1:
            raise RuntimeError("live client broke")
        if polls["n"] == 3:
            raise KeyboardInterrupt
        return None

    waits: list[float] = []
    monkeypatch.setattr(
        watch_loop_module.live_client,
        "get_live_game",
        live_game_that_breaks_once_then_is_interrupted,
    )
    monkeypatch.setattr(watch_loop_module.time, "sleep", waits.append)

    with pytest.raises(KeyboardInterrupt):
        loop.run()

    assert polls["n"] == 3
    assert waits == [watch_loop_module.POLL_SECONDS] * 2
    assert any("live client broke" in message for message in messages)


def test_a_game_that_fails_to_store_is_stored_and_reviewed_once_later(
    riot_setup, monkeypatch
):
    loop, fake_riot, recorder, clock, messages = riot_setup
    monkeypatch.delenv("RIOT_API_KEY")
    loop.connect_riot_account()
    database = {"locked": True}
    real_insert_match = watch_loop_module.db.insert_match

    def insert_match_unless_locked(match):
        if database["locked"]:
            raise sqlite3.OperationalError("database is locked")
        return real_insert_match(match)

    monkeypatch.setattr(
        watch_loop_module.db, "insert_match", insert_match_unless_locked
    )

    local_puuid = play_one_game(loop, monkeypatch)

    assert stored_live_champions() == []
    assert reviewed_match_ids() == []
    assert any("database is locked" in message for message in messages)

    database["locked"] = False
    for _ in range(3):
        clock.advance(watch_loop_module.POLL_SECONDS)
        loop.poll(local_puuid)

    assert stored_live_champions() == ["Jhin"]
    assert len(reviewed_match_ids()) == 1
    assert len(recorder.match_summaries) == 1


def live_game_payload(game_time=300.0):
    return {
        "activePlayer": {"riotId": "Me#1103", "level": 7, "currentGold": 450.5},
        "allPlayers": [
            make_player("Me#1103", "Jhin"),
            make_player("Foe#1", "Ezreal", team="CHAOS"),
        ],
        "events": {
            "Events": [
                {"EventID": 0, "EventName": "GameStart", "EventTime": 0.03},
                {"EventID": 1, "EventName": "MinionsSpawning", "EventTime": 65.0},
            ]
        },
        "gameData": {
            "gameMode": "CLASSIC",
            "gameTime": game_time,
            "mapName": "Map11",
            "mapNumber": 11,
            "mapTerrain": "Default",
        },
    }


def install_live_game(monkeypatch, game, playerlist):
    monkeypatch.setattr(watch_loop_module.live_client, "get_live_game", lambda: game)
    monkeypatch.setattr(
        watch_loop_module.live_client, "get_playerlist", lambda: playerlist
    )
    monkeypatch.setattr(
        watch_loop_module.live_client, "get_active_player_name", lambda: "Me#1103"
    )
    monkeypatch.setattr(watch_loop_module.live_client, "get_event_data", lambda: None)


def poll_in_game(loop, times):
    puuid = loop.local_account("Me#1103")
    for _ in range(times):
        loop.poll(puuid)


def test_every_in_game_poll_keeps_the_raw_snapshot_and_events(clean_db, monkeypatch):
    db = watch_loop_module.db
    loop = WatchLoop(clean_db, "Me#1103", notify=lambda m: None)
    game = live_game_payload(game_time=300.25)
    install_live_game(monkeypatch, game, [make_player("Me#1103", "Jhin")])

    poll_in_game(loop, 2)

    session_key = loop.capture.session_key
    assert session_key is not None
    snapshots = db.get_raw_live_snapshots(session_key)
    assert [row["game_time_ms"] for row in snapshots] == [300250]
    game_without_events = {key: value for key, value in game.items() if key != "events"}
    assert snapshots[0]["payload"] == game_without_events
    assert db.get_raw_live_events(session_key) == game["events"]["Events"]
    assert db.get_capture_marks(session_key) != []


def test_the_same_poll_twice_keeps_one_snapshot_and_one_copy_of_each_event(
    clean_db, monkeypatch
):
    db = watch_loop_module.db
    loop = WatchLoop(clean_db, "Me#1103", notify=lambda m: None)
    install_live_game(
        monkeypatch, live_game_payload(), [make_player("Me#1103", "Jhin")]
    )

    poll_in_game(loop, 3)

    session_key = loop.capture.session_key
    assert session_key is not None
    assert len(db.get_raw_live_snapshots(session_key)) == 1
    assert [event["EventID"] for event in db.get_raw_live_events(session_key)] == [0, 1]


@pytest.mark.parametrize(
    "playerlist", [[], [make_player("Someone#9", "Ahri")]], ids=["empty", "not-me"]
)
def test_raw_data_is_kept_when_the_player_is_not_found(
    clean_db, monkeypatch, playerlist
):
    db = watch_loop_module.db
    loop = WatchLoop(clean_db, "Me#1103", notify=lambda m: None)
    install_live_game(monkeypatch, live_game_payload(), playerlist)

    poll_in_game(loop, 2)

    session_key = loop.capture.session_key
    assert session_key is not None
    assert len(db.get_raw_live_snapshots(session_key)) == 1
    assert len(db.get_raw_live_events(session_key)) == 2


def test_a_poll_without_events_still_keeps_the_snapshot(clean_db, monkeypatch):
    db = watch_loop_module.db
    messages: list[str] = []
    loop = WatchLoop(clean_db, "Me#1103", notify=messages.append)
    game = {"gameData": {"gameMode": "CLASSIC", "gameTime": 12.0}}
    install_live_game(monkeypatch, game, [make_player("Me#1103", "Jhin")])

    poll_in_game(loop, 2)

    session_key = loop.capture.session_key
    assert session_key is not None
    assert [row["payload"] for row in db.get_raw_live_snapshots(session_key)] == [game]
    assert db.get_raw_live_events(session_key) == []
    assert messages == []


def test_a_poll_without_game_data_during_a_game_is_kept_at_time_zero(
    clean_db, monkeypatch
):
    db = watch_loop_module.db
    messages: list[str] = []
    loop = WatchLoop(clean_db, "Me#1103", notify=messages.append)
    install_live_game(
        monkeypatch, live_game_payload(), [make_player("Me#1103", "Jhin")]
    )
    poll_in_game(loop, 2)
    partial = {"activePlayer": {"riotId": "Me#1103"}}
    install_live_game(monkeypatch, partial, [make_player("Me#1103", "Jhin")])

    poll_in_game(loop, 1)

    session_key = loop.capture.session_key
    assert session_key is not None
    snapshots = db.get_raw_live_snapshots(session_key)
    assert [row["game_time_ms"] for row in snapshots] == [0, 300000]
    assert snapshots[0]["payload"] == partial
    assert messages == []


def test_a_failed_raw_write_is_reported_and_capture_marks_are_still_saved(
    clean_db, monkeypatch
):
    db = watch_loop_module.db
    messages: list[str] = []
    loop = WatchLoop(clean_db, "Me#1103", notify=messages.append)
    install_live_game(
        monkeypatch, live_game_payload(), [make_player("Me#1103", "Jhin")]
    )

    def disk_full(*args):
        raise sqlite3.OperationalError("database or disk is full")

    monkeypatch.setattr(db, "insert_raw_live_snapshot", disk_full)

    poll_in_game(loop, 2)

    session_key = loop.capture.session_key
    assert session_key is not None
    assert any("database or disk is full" in message for message in messages)
    assert len(db.get_capture_marks(session_key)) == 1
    assert db.get_raw_live_events(session_key) == []


def test_a_coach_message_with_quotes_reaches_the_notification_unchanged(
    clean_db, monkeypatch
):
    commands = []
    monkeypatch.setattr(
        watch_loop_module.subprocess,
        "run",
        lambda command, **options: commands.append(command),
    )
    loop = WatchLoop(clean_db, "Me#1103", notify=lambda m: None)
    message = 'Ward the "river" bush \\ now'
    loop.send_coach_notification(message)
    command = commands[-1]
    assert command[0] == "osascript"
    assert command[-1] == message
    assert all(message not in part for part in command[:-1])
