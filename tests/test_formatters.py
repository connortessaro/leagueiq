import pytest

from ingest.formatters import format_match
from tests.riot_fakes import make_riot_match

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
