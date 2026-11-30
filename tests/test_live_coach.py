from live.live_coach import find_me, format_player, summarize_live_game


def make_player(riot_id, champion, team="ORDER", position="MIDDLE", **overrides):
    player = {
        "riotId": riot_id,
        "riotIdGameName": riot_id.split("#")[0],
        "championName": champion,
        "team": team,
        "position": position,
        "level": 7,
        "isDead": False,
        "scores": {"kills": 2, "deaths": 1, "assists": 3, "creepScore": 55},
        "totalGold": 4200,
    }
    player.update(overrides)
    return player


SAMPLE = {
    "gameData": {"gameTime": 605000},
    "playerlist": [
        make_player("Me#1103", "Jinx", position="BOTTOM"),
        make_player("Ally#1", "Thresh"),
        make_player("Foe#9", "Darius", team="CHAOS", position="TOP"),
    ],
}


def test_find_me_matches_full_riot_id():
    assert find_me(SAMPLE["playerlist"], "Me#1103")["championName"] == "Jinx"


def test_find_me_falls_back_to_game_name():
    player = SAMPLE["playerlist"][0].copy()
    del player["riotId"]
    assert find_me([player], "Me#1103")["championName"] == "Jinx"


def test_find_me_returns_none_when_absent():
    assert find_me(SAMPLE["playerlist"], "Stranger#9999") is None


def test_summarize_includes_my_stats():
    summary = summarize_live_game(SAMPLE, "Me#1103")
    assert summary is not None
    assert "Jinx" in summary
    assert "2/1/3" in summary
    assert "cs 55" in summary
    assert "gold 4200" in summary


def test_summarize_includes_team_and_enemies():
    summary = summarize_live_game(SAMPLE, "Me#1103")
    assert "Thresh" in summary
    assert "Darius" in summary
    assert "Me#1103" not in summary.split("Team:")[1]


def test_summarize_reports_dead_state():
    sample = {
        "gameData": {"gameTime": 60000},
        "playerlist": [make_player("Me#1103", "Jinx", isDead=True)],
    }
    summary = summarize_live_game(sample, "Me#1103")
    assert "DEAD" in summary


def test_summarize_returns_none_without_players():
    assert summarize_live_game({"playerlist": []}, "Me#1103") is None
    assert summarize_live_game({}, "Me#1103") is None


def test_summarize_handles_missing_scores():
    player = make_player("Me#1103", "Jinx")
    del player["scores"]
    summary = summarize_live_game(
        {"gameData": {}, "playerlist": [player]}, "Me#1103"
    )
    assert "cs 0" in summary


def test_format_player_marks_dead():
    player = make_player("Me#1103", "Jinx", isDead=True)
    assert "DEAD" in format_player(player)


def test_review_prompt_includes_coach_lines():
    from types import SimpleNamespace

    from coach.review import build_review_prompt

    player = make_player("Me#1103", "Jinx")
    summary = {**player, "champion_name": "Jinx", "win": True,
               "kills": 2, "deaths": 1, "assists": 3,
               "game_cs_per_minute": 6.5, "vision_score": 10,
               "gold_at_10": 3500, "gold_diff_at_15": 200}
    rules = [SimpleNamespace(rule_name="Poor Vision Control", message="low vision", severity=4)]
    prompt = build_review_prompt(
        summary, rules, None, None,
        coach_lines=["Drill check (vision): no control ward on you."],
    )
    assert "Live drill corrections" in prompt
    assert "no control ward" in prompt
    assert "when the drill was held" in prompt
