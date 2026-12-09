import pytest

import ingest.ingest_pipeline as pipeline
import storage.db as db
from tests.riot_fakes import make_riot_match


def make_match(match_id, puuid, **overrides):
    match = {
        "match_id": match_id,
        "puuid": puuid,
        "match_date": 0,
        "game_duration": 1800,
        "champion_name": "Jhin",
        "assists": 3,
        "deaths": 1,
        "gold_earned": 12000,
        "kills": 8,
        "vision_score": 20,
        "role": "DUO_CARRY",
        "lane_minions_killed": 200,
        "jungle_minions_killed": 0,
        "kill_participation": 0.7,
        "game_cs_per_minute": 6.5,
        "total_damage_dealt_to_champions": 25000,
        "win": 1,
        "gold_at_10": 4000,
        "cs_at_10": 80,
        "xp_at_10": 9000,
        "gold_diff_at_15": 500,
    }
    match.update(overrides)
    return match


@pytest.fixture
def temp_db(monkeypatch):
    db.open_connection(":memory:")
    db.init_db()
    yield db
    db.close_connection()


def test_ingest_single_match_returns_true_for_already_ingested(temp_db, monkeypatch):
    db.insert_match(make_match("NA1_1", "puuid-1"))

    def fail_if_called(*args):
        raise AssertionError("network fetch must not run for an ingested match")

    monkeypatch.setattr(pipeline, "fetch_match", fail_if_called)
    monkeypatch.setattr(pipeline, "fetch_match_timeline", fail_if_called)

    assert pipeline.ingest_single_match("NA1_1", "puuid-1", ranked_only=False) is True


CAPTURE_STARTED_MS = 1_700_000_000_000
CAPTURE_ENDED_MS = CAPTURE_STARTED_MS + 31 * 60 * 1000
RIOT_PUUID = "riot-puuid-me"


def install_fake_riot(monkeypatch):
    from tests.riot_fakes import FakeRiotApi

    fake_riot = FakeRiotApi(RIOT_PUUID)
    fake_riot.install(monkeypatch)
    return fake_riot


def ended_after_capture_start():
    return CAPTURE_STARTED_MS + 30 * 60 * 1000


def test_find_finished_match_rejects_a_game_that_ended_before_capture(
    temp_db, monkeypatch
):
    from tests.riot_fakes import make_riot_match

    fake_riot = install_fake_riot(monkeypatch)
    fake_riot.publish(
        make_riot_match("NA1_OLD", RIOT_PUUID, "Jhin", CAPTURE_STARTED_MS - 60_000)
    )

    found = pipeline.find_finished_riot_match(
        RIOT_PUUID, "Jhin", CAPTURE_STARTED_MS, CAPTURE_ENDED_MS
    )

    assert found is None
    assert db.get_match("NA1_OLD", RIOT_PUUID) is None


def test_find_finished_match_rejects_a_different_champion(temp_db, monkeypatch):
    from tests.riot_fakes import make_riot_match

    fake_riot = install_fake_riot(monkeypatch)
    fake_riot.publish(
        make_riot_match("NA1_OTHER", RIOT_PUUID, "Caitlyn", ended_after_capture_start())
    )

    found = pipeline.find_finished_riot_match(
        RIOT_PUUID, "Jhin", CAPTURE_STARTED_MS, CAPTURE_ENDED_MS
    )

    assert found is None
    assert db.get_match("NA1_OTHER", RIOT_PUUID) is None


def test_find_finished_match_stores_the_matching_game_with_full_riot_data(
    temp_db, monkeypatch
):
    from tests.riot_fakes import make_riot_match

    fake_riot = install_fake_riot(monkeypatch)
    fake_riot.publish(
        make_riot_match("NA1_OLD", RIOT_PUUID, "Jhin", CAPTURE_STARTED_MS - 60_000)
    )
    fake_riot.publish(
        make_riot_match("NA1_NEW", RIOT_PUUID, "Jhin", ended_after_capture_start())
    )

    found = pipeline.find_finished_riot_match(
        RIOT_PUUID, "Jhin", CAPTURE_STARTED_MS, CAPTURE_ENDED_MS
    )

    assert found == "NA1_NEW"
    stored = db.get_match("NA1_NEW", RIOT_PUUID)
    assert stored is not None
    assert stored["win"] is True
    assert stored["vision_score"] == 25
    assert stored["total_damage_dealt_to_champions"] == 27000
    assert stored["gold_diff_at_15"] == 500


def test_find_finished_match_matches_display_names_to_riot_names(temp_db, monkeypatch):
    from tests.riot_fakes import make_riot_match

    fake_riot = install_fake_riot(monkeypatch)
    fake_riot.publish(
        make_riot_match(
            "NA1_MF", RIOT_PUUID, "MissFortune", ended_after_capture_start()
        )
    )

    found = pipeline.find_finished_riot_match(
        RIOT_PUUID, "Miss Fortune", CAPTURE_STARTED_MS, CAPTURE_ENDED_MS
    )

    assert found == "NA1_MF"


def test_find_finished_match_returns_none_while_riot_has_not_published(
    temp_db, monkeypatch
):
    fake_riot = install_fake_riot(monkeypatch)
    fake_riot.newest_first = ["NA1_NOT_READY"]

    found = pipeline.find_finished_riot_match(
        RIOT_PUUID, "Jhin", CAPTURE_STARTED_MS, CAPTURE_ENDED_MS
    )

    assert found is None


def test_find_finished_match_does_not_refetch_stored_matches(temp_db, monkeypatch):
    from tests.riot_fakes import make_riot_match

    fake_riot = install_fake_riot(monkeypatch)
    fake_riot.publish(
        make_riot_match("NA1_STORED", RIOT_PUUID, "Jhin", ended_after_capture_start())
    )
    db.insert_match(make_match("NA1_STORED", RIOT_PUUID))

    found = pipeline.find_finished_riot_match(
        RIOT_PUUID, "Jhin", CAPTURE_STARTED_MS, CAPTURE_ENDED_MS
    )

    assert found is None
    assert fake_riot.fetched_match_ids == []


def test_ingesting_a_riot_game_removes_the_live_copy_of_it(temp_db, monkeypatch):
    from tests.riot_fakes import make_riot_match

    fake_riot = install_fake_riot(monkeypatch)
    game_end_ms = ended_after_capture_start()
    fake_riot.publish(make_riot_match("NA1_NEW", RIOT_PUUID, "Jhin", game_end_ms))
    db.insert_account(RIOT_PUUID, "me", "1103")
    db.insert_account("local:me#1103", "me", "1103")
    db.insert_match(
        make_match(
            "LIVE_1",
            "local:me#1103",
            match_date=game_end_ms + 30_000,
            champion_name="Jhin",
        )
    )

    pipeline.find_finished_riot_match(
        RIOT_PUUID, "Jhin", CAPTURE_STARTED_MS, CAPTURE_ENDED_MS
    )

    assert db.get_match("LIVE_1", "local:me#1103") is None
    assert db.get_match("NA1_NEW", RIOT_PUUID) is not None
    assert db.get_match_rules("NA1_NEW", RIOT_PUUID)


def test_live_copy_is_merged_only_after_the_riot_events_are_stored(
    temp_db, monkeypatch
):
    from tests.riot_fakes import make_riot_match

    fake_riot = install_fake_riot(monkeypatch)
    fake_riot.publish(
        make_riot_match("NA1_NEW", RIOT_PUUID, "Jhin", ended_after_capture_start())
    )
    monkeypatch.setattr(
        pipeline,
        "format_match_events",
        lambda timeline, participant_id, team_id, puuid: [
            {
                "match_id": "NA1_NEW",
                "puuid": puuid,
                "timestamp": 600_000,
                "event_type": "DRAGON_PARTICIPATION",
                "participant_id": participant_id,
            }
        ],
    )
    events_seen_at_merge = []

    def record_events_then_merge():
        events_seen_at_merge.append(len(db.get_events("NA1_NEW", RIOT_PUUID)))
        return []

    monkeypatch.setattr(pipeline, "merge_live_duplicates", record_events_then_merge)

    pipeline.find_finished_riot_match(
        RIOT_PUUID, "Jhin", CAPTURE_STARTED_MS, CAPTURE_ENDED_MS
    )

    assert events_seen_at_merge == [1]


def test_stored_riot_game_has_its_level_at_10(temp_db, monkeypatch):
    from tests.riot_fakes import make_riot_match

    fake_riot = install_fake_riot(monkeypatch)
    fake_riot.publish(
        make_riot_match("NA1_NEW", RIOT_PUUID, "Jhin", ended_after_capture_start())
    )

    pipeline.find_finished_riot_match(
        RIOT_PUUID, "Jhin", CAPTURE_STARTED_MS, CAPTURE_ENDED_MS
    )
    stored = db.get_match("NA1_NEW", RIOT_PUUID)

    assert stored is not None
    assert stored["level_at_10"] == 8


def give_the_game_dragon_events(monkeypatch, timestamps):
    monkeypatch.setattr(
        pipeline,
        "format_match_events",
        lambda timeline, participant_id, team_id, puuid: [
            {
                "match_id": "NA1_NEW",
                "puuid": puuid,
                "timestamp": timestamp,
                "event_type": "DRAGON_PARTICIPATION",
                "participant_id": participant_id,
            }
            for timestamp in timestamps
        ],
    )


def test_a_game_whose_timeline_fails_to_store_is_ingested_again_later(
    temp_db, monkeypatch
):
    from tests.riot_fakes import make_riot_match

    fake_riot = install_fake_riot(monkeypatch)
    fake_riot.publish(
        make_riot_match("NA1_NEW", RIOT_PUUID, "Jhin", ended_after_capture_start())
    )
    give_the_game_dragon_events(monkeypatch, [600_000])
    real_store_timeline = pipeline.store_timeline

    def fail_to_store_timeline(match, timeline):
        raise RuntimeError("disk full")

    monkeypatch.setattr(pipeline, "store_timeline", fail_to_store_timeline)

    with pytest.raises(RuntimeError):
        pipeline.ingest_single_match("NA1_NEW", RIOT_PUUID, ranked_only=False)

    assert db.get_match("NA1_NEW", RIOT_PUUID) is None

    monkeypatch.setattr(pipeline, "store_timeline", real_store_timeline)

    assert (
        pipeline.ingest_single_match("NA1_NEW", RIOT_PUUID, ranked_only=False) is True
    )
    assert db.get_match("NA1_NEW", RIOT_PUUID) is not None
    assert db.get_events("NA1_NEW", RIOT_PUUID)
    assert db.has_timeline("NA1_NEW")


def test_a_failed_event_insert_leaves_no_row_of_the_game(temp_db, monkeypatch):
    from tests.riot_fakes import make_riot_match

    fake_riot = install_fake_riot(monkeypatch)
    fake_riot.publish(
        make_riot_match("NA1_NEW", RIOT_PUUID, "Jhin", ended_after_capture_start())
    )
    give_the_game_dragon_events(monkeypatch, [600_000, 900_000])
    real_insert_event = db.insert_event
    inserted_events = []

    def fail_on_second_event(event):
        if inserted_events:
            raise RuntimeError("disk full")
        real_insert_event(event)
        inserted_events.append(event)

    monkeypatch.setattr(db, "insert_event", fail_on_second_event)

    with pytest.raises(RuntimeError):
        pipeline.ingest_single_match("NA1_NEW", RIOT_PUUID, ranked_only=False)

    assert inserted_events
    assert db.get_match("NA1_NEW", RIOT_PUUID) is None
    assert db.get_events("NA1_NEW", RIOT_PUUID) == []
    assert db.get_timeline("NA1_NEW")["participants"] == []
    assert not db.has_timeline("NA1_NEW")


def test_a_game_with_no_lane_opponent_is_stored_with_its_ten_minute_numbers(
    temp_db, monkeypatch
):
    fake_riot = install_fake_riot(monkeypatch)
    match = make_riot_match(
        "NA1_NO_LANE", RIOT_PUUID, "Jhin", ended_after_capture_start()
    )
    match["info"]["participants"][0]["teamPosition"] = ""
    fake_riot.publish(match)

    stored = pipeline.ingest_single_match("NA1_NO_LANE", RIOT_PUUID)

    assert stored is True
    row = db.get_match("NA1_NO_LANE", RIOT_PUUID)
    assert row is not None
    assert row["cs_at_10"] == 80
    assert row["gold_at_10"] == 4100
    assert row["gold_diff_at_15"] is None
