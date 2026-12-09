import pytest

from ingest.formatters import extract_timeline_checkpoints, format_match
from tests.riot_fakes import make_riot_match, make_riot_timeline

GAME_END_MS = 1_700_000_000_000


def test_formatting_a_match_without_the_player_raises_value_error():
    match = make_riot_match("NA1_1", "riot-puuid-me", "Jhin", GAME_END_MS)
    with pytest.raises(ValueError):
        format_match(match, "riot-puuid-stranger")


def test_formatting_a_match_without_the_player_team_raises_value_error():
    match = make_riot_match("NA1_1", "riot-puuid-me", "Jhin", GAME_END_MS)
    match["info"]["teams"] = [{"teamId": 200, "win": False}]
    with pytest.raises(ValueError):
        format_match(match, "riot-puuid-me")


def test_a_timeline_without_a_fifteen_minute_frame_has_no_checkpoints():
    match = make_riot_match("NA1_1", "riot-puuid-me", "Jhin", GAME_END_MS)
    timeline = make_riot_timeline("NA1_1")
    ten_minute_frame = timeline["info"]["frames"][0]
    timeline["info"]["frames"] = [ten_minute_frame]
    assert extract_timeline_checkpoints(timeline, match, "riot-puuid-me") is None


def test_gold_difference_at_fifteen_comes_from_the_fifteen_minute_frame():
    match = make_riot_match("NA1_1", "riot-puuid-me", "Jhin", GAME_END_MS)
    timeline = make_riot_timeline("NA1_1")
    checkpoints = extract_timeline_checkpoints(timeline, match, "riot-puuid-me")
    assert checkpoints is not None
    assert checkpoints["gold_diff_at_15"] == 500
