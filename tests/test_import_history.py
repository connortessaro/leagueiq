import pytest

import ingest.ingest_pipeline as pipeline
import storage.db as db
from tests.riot_fakes import FakeRiotApi, make_riot_match

PUUID = "riot-puuid-me"
GAME_END_MS = 1_700_000_000_000


@pytest.fixture
def temp_db():
    db.open_connection(":memory:")
    db.init_db()
    yield db
    db.close_connection()


@pytest.fixture
def fake_riot(monkeypatch):
    riot = FakeRiotApi(PUUID)
    riot.install(monkeypatch)
    return riot


def test_import_stores_long_ranked_games_and_skips_short_ones(temp_db, fake_riot):
    fake_riot.publish(make_riot_match("NA1_1", PUUID, "Jhin", GAME_END_MS))
    fake_riot.publish(
        make_riot_match("NA1_2", PUUID, "Jhin", GAME_END_MS + 1, duration_seconds=600)
    )
    fake_riot.publish(make_riot_match("NA1_3", PUUID, "Ezreal", GAME_END_MS + 2))

    results = pipeline.import_history(PUUID, 10)

    assert results == [
        {"match_id": "NA1_3", "stored": True},
        {"match_id": "NA1_2", "stored": False},
        {"match_id": "NA1_1", "stored": True},
    ]
    assert db.has_timeline("NA1_1")
    assert db.has_timeline("NA1_3")


def test_import_asks_riot_for_at_most_the_count(temp_db, fake_riot):
    for index in range(5):
        fake_riot.publish(
            make_riot_match(f"NA1_{index}", PUUID, "Jhin", GAME_END_MS + index)
        )

    results = pipeline.import_history(PUUID, 2)

    assert [r["match_id"] for r in results] == ["NA1_4", "NA1_3"]


def test_a_second_import_skips_games_already_stored(temp_db, fake_riot):
    fake_riot.publish(make_riot_match("NA1_1", PUUID, "Jhin", GAME_END_MS))
    pipeline.import_history(PUUID, 10)

    assert pipeline.import_history(PUUID, 10) == []
