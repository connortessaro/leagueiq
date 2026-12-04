import pytest
import requests

from live import live_client


def answer_with_a_page_that_is_not_json(monkeypatch):
    response = requests.Response()
    response.status_code = 200
    response._content = b"<html>Loading screen</html>"
    monkeypatch.setattr(live_client.requests, "get", lambda url, **kwargs: response)


@pytest.mark.parametrize(
    "getter, empty_value",
    [
        (live_client.get_live_game, None),
        (live_client.get_playerlist, []),
        (live_client.get_active_player, None),
        (live_client.get_active_player_name, None),
        (live_client.get_event_data, None),
    ],
)
def test_a_body_that_is_not_json_reads_as_no_data(monkeypatch, getter, empty_value):
    answer_with_a_page_that_is_not_json(monkeypatch)
    assert getter() == empty_value
