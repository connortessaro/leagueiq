import pytest

import storage.db as db
import storage.peer_store as peer_store
from ingest.peer_crawl import CrawlPlan, call_budget, crawl_peers
from ingest.rebuild_from_raw import rebuild_from_raw
from ingest.request_pacing import RequestPacer
from ingest.riot_client import RiotKeyRejected, RiotRateLimited
from tests.peer_fakes import FakePeerRiotApi
from tests.riot_fakes import OPPONENT_PUUID


class FakeClock:
    def __init__(self):
        self.seconds = 0.0

    def now(self) -> float:
        return self.seconds

    def sleep(self, seconds: float) -> None:
        self.seconds += seconds


@pytest.fixture
def peer_db(tmp_path):
    db.open_connection(str(tmp_path / "peers.db"))
    peer_store.init_peer_db()
    yield
    db.close_connection()


@pytest.fixture
def riot(monkeypatch):
    fake = FakePeerRiotApi()
    fake.install(monkeypatch)
    return fake


@pytest.fixture
def clock():
    return FakeClock()


def crawl(clock, **plan_fields):
    pacer = RequestPacer(now=clock.now, sleep=clock.sleep)
    return crawl_peers(CrawlPlan(**plan_fields), pacer)


def two_players_with_three_games(riot):
    riot.list_players("III", [["silver-a", "silver-b"]])
    riot.publish("NA1_1", "silver-a")
    riot.publish("NA1_2", "silver-a")
    riot.publish("NA1_3", "silver-b")


def test_crawl_stores_every_player_of_each_game_with_features(peer_db, riot, clock):
    two_players_with_three_games(riot)
    result = crawl(clock)
    assert result.stored == 3
    for match_id, player in [("NA1_1", "silver-a"), ("NA1_3", "silver-b")]:
        for puuid in (player, OPPONENT_PUUID):
            assert db.get_match(match_id, puuid) is not None
            assert db.features_exist(match_id, puuid)
        assert db.get_raw_riot_payload(match_id, "match") is not None
        assert db.get_raw_riot_payload(match_id, "timeline") is not None
        assert db.has_timeline(match_id)
    assert peer_store.match_statuses()["NA1_2"] == ("stored", None)


def test_rerun_fetches_nothing_it_already_has(peer_db, riot, clock):
    two_players_with_three_games(riot)
    crawl(clock)
    riot.requests.clear()
    result = crawl(clock)
    assert riot.requests == []
    assert result.stored == 0


def test_short_games_and_other_queues_are_skipped_without_a_timeline(
    peer_db, riot, clock
):
    riot.list_players("III", [["silver-a"]])
    riot.publish("NA1_1", "silver-a", duration_seconds=14 * 60)
    riot.publish("NA1_2", "silver-a", queue_id=440)
    result = crawl(clock)
    assert result.skipped == 2
    assert ("timeline", "NA1_1") not in riot.requests
    assert ("timeline", "NA1_2") not in riot.requests
    assert db.get_match("NA1_1", "silver-a") is None
    assert peer_store.match_statuses()["NA1_1"][0] == "skipped"
    assert peer_store.match_statuses()["NA1_2"][0] == "skipped"


def test_a_game_riot_cannot_return_is_recorded_and_not_asked_for_again(
    peer_db, riot, clock
):
    riot.list_players("III", [["silver-a"]])
    riot.publish("NA1_1", "silver-a")
    riot.match_ids_by_player["silver-a"].append("NA1_GONE")
    riot.publish("NA1_3", "silver-a")
    result = crawl(clock)
    assert (result.stored, result.failed) == (2, 1)
    assert peer_store.match_statuses()["NA1_GONE"][0] == "failed"
    riot.requests.clear()
    crawl(clock)
    assert riot.requests == []


@pytest.mark.parametrize(
    "error", [RiotKeyRejected("rejected"), RiotRateLimited("wait 600 seconds")]
)
def test_a_rejected_key_or_long_rate_limit_stops_the_crawl_and_a_rerun_continues(
    peer_db, riot, clock, error
):
    two_players_with_three_games(riot)
    crawl(clock, game_limit=1)
    riot.error = error
    riot.requests.clear()
    stopped = crawl(clock)
    assert stopped.stop_reason is not None
    assert len(riot.requests) == 1
    riot.error = None
    riot.requests.clear()
    resumed = crawl(clock)
    assert resumed.stored == 2
    assert ("league", "SILVER", "III", 1) not in riot.requests
    assert ("match", "NA1_1") not in riot.requests


def test_game_limit_caps_games_stored_in_one_run(peer_db, riot, clock):
    two_players_with_three_games(riot)
    first = crawl(clock, game_limit=2)
    assert first.stored == 2
    assert ("match ids", "silver-b", 5) not in riot.requests
    second = crawl(clock, game_limit=2)
    assert second.stored == 1


def test_player_count_and_division_choose_who_is_crawled(peer_db, riot, clock):
    riot.list_players("II", [["silver-x", "silver-y"], ["silver-z"]])
    riot.publish("NA1_1", "silver-x")
    riot.publish("NA1_2", "silver-z")
    result = crawl(clock, division="II", player_count=3, match_ids_per_player=1)
    assert result.stored == 2
    assert ("league", "SILVER", "II", 2) in riot.requests
    assert ("match ids", "silver-z", 1) in riot.requests


def test_crawl_waits_its_turn_on_the_shared_key(peer_db, riot, clock):
    riot.list_players("III", [["silver-a"]])
    for number in range(8):
        riot.publish(f"NA1_{number}", "silver-a")
    result = crawl(clock, player_count=1, match_ids_per_player=8)
    assert result.requests == 18 == len(riot.requests)
    assert clock.seconds >= 1.0


def test_dry_run_budget_counts_listing_match_ids_and_two_calls_per_game():
    budget = call_budget(
        CrawlPlan(player_count=400, match_ids_per_player=5, game_limit=1500)
    )
    assert budget.requests == 2 + 300 + 3000
    assert budget.seconds == 3302 * 2


def test_dry_run_budget_is_capped_by_the_games_the_players_can_give():
    budget = call_budget(
        CrawlPlan(player_count=8, match_ids_per_player=5, game_limit=1500)
    )
    assert budget.requests == 1 + 8 + 80


def test_opening_the_peer_file_again_keeps_its_games(peer_db, riot, clock):
    two_players_with_three_games(riot)
    crawl(clock)
    peer_store.init_peer_db()
    assert db.get_match("NA1_1", OPPONENT_PUUID) is not None
    assert len(db.get_all_match_ids()) == 6


def test_a_player_without_a_lane_opponent_is_left_out_and_the_game_kept(
    peer_db, riot, clock
):
    riot.list_players("III", [["silver-a"]])
    match = riot.publish("NA1_1", "silver-a")
    riot.publish("NA1_2", "silver-a")
    no_position = {
        **match["info"]["participants"][1],
        "participantId": 3,
        "puuid": "silver-no-position",
        "teamPosition": "",
    }
    match["info"]["participants"].append(no_position)
    result = crawl(clock)
    assert result.stored == 2
    assert db.get_match("NA1_1", "silver-a") is not None
    assert db.get_match("NA1_1", OPPONENT_PUUID) is not None
    assert db.get_match("NA1_1", "silver-no-position") is None


def test_rebuild_from_raw_restores_every_player_of_a_peer_game(peer_db, riot, clock):
    two_players_with_three_games(riot)
    crawl(clock)
    players = ("silver-a", OPPONENT_PUUID)
    stored = {puuid: db.get_match("NA1_1", puuid) for puuid in players}
    stored_events = {puuid: db.get_events("NA1_1", puuid) for puuid in players}
    with db.transaction():
        db._cur().execute("UPDATE matches SET cs_at_10 = NULL, kills = NULL")
        db._cur().execute("DELETE FROM events")
    results = rebuild_from_raw()
    assert [result for result in results if result.outcome != "rebuilt"] == []
    for puuid in players:
        assert db.get_match("NA1_1", puuid) == stored[puuid]
        assert db.get_events("NA1_1", puuid) == stored_events[puuid]
