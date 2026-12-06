import pytest

import ingest.riot_client as riot_client
from ingest.riot_client import (
    RiotError,
    RiotKeyRejected,
    RiotNotFound,
    RiotRateLimited,
)


class FakeResponse:
    def __init__(self, status_code, body=None, headers=None):
        self.status_code = status_code
        self.body = body or {}
        self.text = str(self.body)
        self.headers = headers or {}

    def json(self):
        return self.body


def answer_every_request_with(monkeypatch, response):
    requests_seen = []

    def fake_get(url, headers=None, timeout=None):
        requests_seen.append({"url": url, "timeout": timeout})
        return response

    monkeypatch.setattr(riot_client.requests, "get", fake_get)
    return requests_seen


@pytest.mark.parametrize("status_code", [401, 403])
def test_rejected_key_raises_key_rejected(monkeypatch, status_code):
    answer_every_request_with(monkeypatch, FakeResponse(status_code))
    with pytest.raises(RiotKeyRejected):
        riot_client.fetch_match("NA1_1")


def test_missing_match_raises_not_found(monkeypatch):
    answer_every_request_with(monkeypatch, FakeResponse(404))
    with pytest.raises(RiotNotFound):
        riot_client.fetch_match_timeline("NA1_1")


def test_server_error_raises_riot_error(monkeypatch):
    answer_every_request_with(monkeypatch, FakeResponse(500))
    with pytest.raises(RiotError) as raised:
        riot_client.fetch_match_ids("puuid-1", 3)
    assert not isinstance(raised.value, (RiotKeyRejected, RiotNotFound))


def test_ok_response_returns_body_and_sets_a_timeout(monkeypatch):
    requests_seen = answer_every_request_with(
        monkeypatch, FakeResponse(200, {"puuid": "riot-puuid"})
    )
    assert riot_client.fetch_puuid("Me", "1103") == "riot-puuid"
    assert requests_seen[0]["timeout"] == 10


def answer_requests_in_order(monkeypatch, responses):
    remaining = list(responses)
    slept = []

    def fake_get(url, headers=None, timeout=None):
        return remaining.pop(0) if len(remaining) > 1 else remaining[0]

    monkeypatch.setattr(riot_client.requests, "get", fake_get)
    monkeypatch.setattr(riot_client.time, "sleep", slept.append)
    return slept


def test_rate_limit_waits_as_long_as_riot_says_then_retries(monkeypatch):
    slept = answer_requests_in_order(
        monkeypatch,
        [
            FakeResponse(429, headers={"Retry-After": "7"}),
            FakeResponse(200, {"puuid": "riot-puuid"}),
        ],
    )
    assert riot_client.fetch_puuid("Me", "1103") == "riot-puuid"
    assert slept == [7]


def test_rate_limit_without_a_wait_time_waits_the_default(monkeypatch):
    slept = answer_requests_in_order(
        monkeypatch,
        [FakeResponse(429), FakeResponse(200, {"puuid": "riot-puuid"})],
    )
    riot_client.fetch_puuid("Me", "1103")
    assert slept == [riot_client.DEFAULT_RETRY_SECONDS]


def test_rate_limit_that_never_clears_gives_up(monkeypatch):
    slept = answer_requests_in_order(
        monkeypatch, [FakeResponse(429, headers={"Retry-After": "1"})]
    )
    with pytest.raises(RiotRateLimited):
        riot_client.fetch_match("NA1_1")
    assert len(slept) == riot_client.RATE_LIMIT_RETRIES


def test_rate_limit_waits_up_to_two_minutes(monkeypatch):
    slept = answer_requests_in_order(
        monkeypatch,
        [
            FakeResponse(429, headers={"Retry-After": "120"}),
            FakeResponse(200, {"puuid": "riot-puuid"}),
        ],
    )
    assert riot_client.fetch_puuid("Me", "1103") == "riot-puuid"
    assert slept == [120]


def test_rate_limit_longer_than_two_minutes_gives_up_without_waiting(monkeypatch):
    slept = answer_requests_in_order(
        monkeypatch,
        [
            FakeResponse(429, headers={"Retry-After": "121"}),
            FakeResponse(200, {"puuid": "riot-puuid"}),
        ],
    )
    with pytest.raises(RiotRateLimited):
        riot_client.fetch_match("NA1_1")
    assert slept == []


def test_league_entries_come_from_the_na_platform_host(monkeypatch):
    entries = [{"puuid": "silver-1", "tier": "SILVER", "rank": "III"}]
    requests_seen = answer_every_request_with(monkeypatch, FakeResponse(200, entries))
    assert riot_client.fetch_league_entries("SILVER", "III", page=2) == entries
    assert requests_seen[0]["url"] == (
        "https://na1.api.riotgames.com/lol/league/v4/entries/RANKED_SOLO_5x5/SILVER/III?page=2"
    )


def test_league_entries_wait_out_a_rate_limit(monkeypatch):
    slept = answer_requests_in_order(
        monkeypatch,
        [
            FakeResponse(429, headers={"Retry-After": "3"}),
            FakeResponse(200, [{"puuid": "silver-4"}]),
        ],
    )
    assert riot_client.fetch_league_entries("SILVER", "IV") == [{"puuid": "silver-4"}]
    assert slept == [3]


def test_league_entries_with_a_rejected_key_raise_key_rejected(monkeypatch):
    answer_every_request_with(monkeypatch, FakeResponse(403))
    with pytest.raises(RiotKeyRejected):
        riot_client.fetch_league_entries("SILVER", "III")


def test_ranked_solo_match_ids_ask_only_for_queue_420(monkeypatch):
    requests_seen = answer_every_request_with(monkeypatch, FakeResponse(200, ["NA1_9"]))
    assert riot_client.fetch_ranked_solo_match_ids("silver-1", 5) == ["NA1_9"]
    assert requests_seen[0]["url"] == (
        "https://americas.api.riotgames.com/lol/match/v5/matches/by-puuid/silver-1/ids?queue=420&count=5"
    )
