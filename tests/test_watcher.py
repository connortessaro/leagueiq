from live.watcher import DEAD_POLL_LIMIT, GameFinished, GameWatcher, IDLE, IN_GAME


def sample(game_mode="CLASSIC", match_id=None):
    game_data = {"gameData": {"gameMode": game_mode}}
    if match_id:
        game_data["matchId"] = match_id
    return game_data


def test_stays_idle_when_endpoint_unreachable():
    watcher = GameWatcher()
    assert watcher.on_poll(None) is None
    assert watcher.state == IDLE


def test_enters_in_game_without_match_id():
    watcher = GameWatcher()
    assert watcher.on_poll(sample()) is None
    assert watcher.state == IN_GAME


def test_captures_match_id_when_it_appears_later():
    watcher = GameWatcher()
    watcher.on_poll(sample())
    watcher.on_poll(sample(match_id="NA1_100"))
    assert watcher.current_match_id == "NA1_100"


def test_survives_one_dead_poll_mid_game():
    watcher = GameWatcher()
    watcher.on_poll(sample(match_id="NA1_100"))
    assert watcher.on_poll(None) is None
    assert watcher.state == IN_GAME


def test_survives_five_dead_polls_mid_game():
    watcher = GameWatcher()
    watcher.on_poll(sample(match_id="NA1_100"))
    for _ in range(5):
        assert watcher.on_poll(None) is None
    assert watcher.state == IN_GAME


def test_emits_match_id_when_game_ends():
    watcher = GameWatcher()
    watcher.on_poll(sample(match_id="NA1_100"))
    for _ in range(DEAD_POLL_LIMIT - 1):
        assert watcher.on_poll(None) is None
    finished = watcher.on_poll(None)
    assert isinstance(finished, GameFinished)
    assert finished.match_id == "NA1_100"
    assert watcher.state == IDLE
    assert watcher.current_match_id is None


def test_emits_none_match_id_when_it_never_appeared():
    watcher = GameWatcher()
    watcher.on_poll(sample())
    for _ in range(DEAD_POLL_LIMIT - 1):
        watcher.on_poll(None)
    finished = watcher.on_poll(None)
    assert isinstance(finished, GameFinished)
    assert finished.match_id is None


def test_stays_in_game_across_multiple_polls():
    watcher = GameWatcher()
    watcher.on_poll(sample())
    assert watcher.on_poll(sample()) is None
    assert watcher.on_poll(sample(match_id="NA1_100")) is None


def test_does_not_reemit_after_end():
    watcher = GameWatcher()
    watcher.on_poll(sample(match_id="NA1_100"))
    for _ in range(DEAD_POLL_LIMIT):
        watcher.on_poll(None)
    assert watcher.on_poll(None) is None
    assert watcher.on_poll(None) is None


def test_can_watch_a_second_game():
    watcher = GameWatcher()
    watcher.on_poll(sample(match_id="NA1_100"))
    for _ in range(DEAD_POLL_LIMIT):
        watcher.on_poll(None)
    watcher.on_poll(sample(match_id="NA1_101"))
    assert watcher.current_match_id == "NA1_101"
    for _ in range(DEAD_POLL_LIMIT - 1):
        watcher.on_poll(None)
    finished = watcher.on_poll(None)
    assert finished is not None
    assert finished.match_id == "NA1_101"


def test_live_poll_recovers_when_client_returns_mid_game():
    watcher = GameWatcher()
    watcher.on_poll(sample(match_id="NA1_100"))
    watcher.on_poll(None)
    watcher.on_poll(sample(match_id="NA1_100"))
    assert watcher.state == IN_GAME
    for _ in range(DEAD_POLL_LIMIT - 1):
        assert watcher.on_poll(None) is None
    finished = watcher.on_poll(None)
    assert isinstance(finished, GameFinished)
