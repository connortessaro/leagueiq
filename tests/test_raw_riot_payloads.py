import pytest

import ingest.ingest_pipeline as pipeline
import storage.db as db
from ingest.riot_client import RiotKeyRejected
from tests.riot_fakes import FakeRiotApi, make_riot_match, make_riot_timeline

PUUID = "riot-puuid-me"
GAME_END_MS = 1_700_000_000_000


@pytest.fixture
def temp_db(tmp_path):
    db.open_connection(str(tmp_path / "test.db"))
    db.init_db()
    yield db
    db.close_connection()


@pytest.fixture
def fake_riot(monkeypatch):
    riot = FakeRiotApi(PUUID)
    riot.install(monkeypatch)
    return riot


def publish(fake_riot, match_id):
    match = make_riot_match(match_id, PUUID, "Jhin", GAME_END_MS)
    fake_riot.publish(match)
    return match


def test_ingesting_a_riot_game_keeps_its_match_and_timeline_as_riot_sent_them(
    temp_db, fake_riot
):
    match = publish(fake_riot, "NA1_1")

    pipeline.ingest_single_match("NA1_1", PUUID, ranked_only=False)

    assert db.get_raw_riot_payload("NA1_1", "match") == match
    assert db.get_raw_riot_payload("NA1_1", "timeline") == make_riot_timeline("NA1_1")


def test_backfilling_timelines_also_keeps_the_raw_riot_data(temp_db, fake_riot):
    match = publish(fake_riot, "NA1_1")
    db.insert_match({"match_id": "NA1_1", "puuid": PUUID})

    pipeline.backfill_timelines()

    assert db.get_raw_riot_payload("NA1_1", "match") == match
    assert db.get_raw_riot_payload("NA1_1", "timeline") == make_riot_timeline("NA1_1")


def test_a_game_without_raw_data_has_none(temp_db):
    assert db.get_raw_riot_payload("NA1_1", "match") is None


def test_raw_backfill_fills_older_games_and_skips_games_that_have_it(
    temp_db, fake_riot
):
    old_match = publish(fake_riot, "NA1_OLD")
    db.insert_match({"match_id": "NA1_OLD", "puuid": PUUID})
    publish(fake_riot, "NA1_NEW")
    pipeline.ingest_single_match("NA1_NEW", PUUID, ranked_only=False)
    db.insert_match({"match_id": "LIVE_1", "puuid": "local:Me#1103"})
    fake_riot.fetched_match_ids.clear()

    results = pipeline.backfill_raw_riot_payloads()

    assert results == [{"match_id": "NA1_OLD", "stored": True, "reason": None}]
    assert fake_riot.fetched_match_ids == ["NA1_OLD"]
    assert db.get_raw_riot_payload("NA1_OLD", "match") == old_match
    assert db.get_raw_riot_payload("NA1_OLD", "timeline") == make_riot_timeline(
        "NA1_OLD"
    )
    assert db.get_riot_match_ids_without_raw_payloads() == []


def test_a_game_missing_only_its_timeline_is_backfilled(temp_db, fake_riot):
    match = publish(fake_riot, "NA1_1")
    db.insert_match({"match_id": "NA1_1", "puuid": PUUID})
    db.insert_raw_riot_payload("NA1_1", "match", match)

    assert db.get_riot_match_ids_without_raw_payloads() == ["NA1_1"]


def test_running_the_raw_backfill_again_fetches_and_stores_nothing(temp_db, fake_riot):
    publish(fake_riot, "NA1_1")
    db.insert_match({"match_id": "NA1_1", "puuid": PUUID})
    pipeline.backfill_raw_riot_payloads()
    fake_riot.fetched_match_ids.clear()

    assert pipeline.backfill_raw_riot_payloads() == []
    assert fake_riot.fetched_match_ids == []


def test_a_game_riot_cannot_find_is_skipped_and_the_others_are_stored(
    temp_db, fake_riot
):
    db.insert_match({"match_id": "NA1_GONE", "puuid": PUUID, "match_date": 2})
    publish(fake_riot, "NA1_1")
    db.insert_match({"match_id": "NA1_1", "puuid": PUUID, "match_date": 1})

    results = pipeline.backfill_raw_riot_payloads()

    assert [(row["match_id"], row["stored"]) for row in results] == [
        ("NA1_GONE", False),
        ("NA1_1", True),
    ]
    assert "NA1_GONE" in results[0]["reason"]
    assert db.get_raw_riot_payload("NA1_GONE", "match") is None
    assert db.get_raw_riot_payload("NA1_1", "timeline") is not None


def test_a_rejected_key_stops_the_raw_backfill(temp_db, fake_riot):
    publish(fake_riot, "NA1_1")
    db.insert_match({"match_id": "NA1_1", "puuid": PUUID})
    fake_riot.error = RiotKeyRejected("401")

    with pytest.raises(RiotKeyRejected):
        pipeline.backfill_raw_riot_payloads()

    assert db.get_riot_match_ids_without_raw_payloads() == ["NA1_1"]
