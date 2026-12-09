from tests.live_fakes import ME, full_live_game

GROWING_SCORES = ("kills", "deaths", "assists", "creepScore")


def player_by_riot_id(payload, riot_id):
    return next(
        player for player in payload["allPlayers"] if player["riotId"] == riot_id
    )


def test_the_mock_game_runs_about_thirty_minutes_in_five_second_steps():
    game_times = [payload["gameData"]["gameTime"] for payload in full_live_game()]

    assert game_times[0] == 0.0
    assert game_times[-1] == 1800.0
    assert {later - earlier for earlier, later in zip(game_times, game_times[1:])} == {
        5.0
    }


def test_the_mock_game_is_consistent_from_poll_to_poll():
    payloads = full_live_game()
    final_events = payloads[-1]["events"]["Events"]
    event_ids = [event["EventID"] for event in final_events]

    assert event_ids == sorted(set(event_ids))
    for earlier, later in zip(payloads, payloads[1:]):
        assert later["gameData"]["gameTime"] > earlier["gameData"]["gameTime"]
        earlier_events = earlier["events"]["Events"]
        assert later["events"]["Events"][: len(earlier_events)] == earlier_events
        for before in earlier["allPlayers"]:
            after = player_by_riot_id(later, before["riotId"])
            assert after["level"] >= before["level"]
            for score in GROWING_SCORES:
                assert after["scores"][score] >= before["scores"][score]


def test_each_player_has_one_kill_per_champion_kill_event_they_made():
    final = full_live_game()[-1]
    kill_events = [
        event
        for event in final["events"]["Events"]
        if event["EventName"] == "ChampionKill"
    ]

    for player in final["allPlayers"]:
        name = player["riotIdGameName"]
        assert player["scores"]["kills"] == sum(
            event["KillerName"] == name for event in kill_events
        )
        assert player["scores"]["deaths"] == sum(
            event["VictimName"] == name for event in kill_events
        )
        assert player["scores"]["assists"] == sum(
            name in event["Assisters"] for event in kill_events
        )


def test_my_numbers_grow_over_the_game_and_it_ends_with_the_result():
    payloads = full_live_game(result="Lose")
    first_me = player_by_riot_id(payloads[0], ME)
    last_me = player_by_riot_id(payloads[-1], ME)

    assert payloads[-1]["activePlayer"]["riotId"] == ME
    assert last_me["level"] > first_me["level"]
    for score in GROWING_SCORES:
        assert last_me["scores"][score] > first_me["scores"][score]
    assert payloads[-1]["events"]["Events"][-1] == {
        "EventID": len(payloads[-1]["events"]["Events"]) - 1,
        "EventName": "GameEnd",
        "EventTime": 1800.0,
        "Result": "Lose",
    }
    assert all(
        event["EventName"] != "GameEnd" for event in payloads[-2]["events"]["Events"]
    )
