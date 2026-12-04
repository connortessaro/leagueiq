import sqlite3

import pytest

import storage.db as db
from features.feature_builder import build_features
from features.rebuild import rebuild_all_matches, rebuild_match
from rules.types import RuleType
from tests.test_feature_builder import event, feature_values, match_row


def open_database(tmp_path):
    db.open_connection(str(tmp_path / "rebuild.db"))
    db.init_db()


def feature_rows(match_id, puuid):
    return sorted(
        (row["feature_name"], row["feature_value"])
        for row in db.get_features(match_id, puuid)
    )


def test_rebuild_replaces_stale_features_with_current_ones(tmp_path):
    open_database(tmp_path)
    db.insert_match(match_row("NA1_1", "p1", deaths=11, game_duration=2275))
    db.insert_feature(
        {
            "match_id": "NA1_1",
            "puuid": "p1",
            "feature_name": "cs_total",
            "feature_value": 1,
        }
    )

    rebuild_match("NA1_1", "p1")
    values = feature_values("NA1_1", "p1")
    db.close_connection()

    assert values["cs_total"] == 210
    assert round(values["deaths_per_10_min"], 2) == 2.9


def test_rebuild_twice_gives_the_same_features_and_keeps_both_dragons(tmp_path):
    open_database(tmp_path)
    db.insert_match(match_row("NA1_1", "p1"))
    db.insert_event(event("NA1_1", "p1", "DRAGON_PARTICIPATION", 600_000))
    db.insert_event(event("NA1_1", "p1", "DRAGON_PARTICIPATION", 900_000))
    build_features("NA1_1", "p1")
    first = feature_rows("NA1_1", "p1")

    rebuild_match("NA1_1", "p1")
    rebuild_match("NA1_1", "p1")
    second = feature_rows("NA1_1", "p1")
    db.close_connection()

    assert second == first
    assert second.count(("dragon_participation", 1)) == 2


def test_rebuild_replaces_stored_rules(tmp_path):
    open_database(tmp_path)
    db.insert_match(match_row("NA1_1", "p1", deaths=11, game_duration=2275))
    db.replace_match_rules("NA1_1", "p1", [RuleType("Stale Rule", "old", 5)])

    rebuild_match("NA1_1", "p1")
    stored = {row["rule_name"] for row in db.get_match_rules("NA1_1", "p1")}
    db.close_connection()

    assert "Stale Rule" not in stored
    assert "Many Deaths" in stored


def test_rebuild_one_match_leaves_other_matches_alone(tmp_path):
    open_database(tmp_path)
    db.insert_match(match_row("NA1_1", "p1"))
    db.insert_match(match_row("NA1_2", "p1"))
    build_features("NA1_2", "p1")
    before = feature_rows("NA1_2", "p1")

    rebuild_match("NA1_1", "p1")
    after = feature_rows("NA1_2", "p1")
    db.close_connection()

    assert after == before


def test_rebuild_all_matches_covers_every_match_and_account(tmp_path):
    open_database(tmp_path)
    db.insert_match(match_row("NA1_1", "p1"))
    db.insert_match(match_row("LIVE_5", "local:me#1"))

    results, failures = rebuild_all_matches()
    rebuilt_ids = {match_id for match_id, _, _ in results}
    live_features = feature_rows("LIVE_5", "local:me#1")
    db.close_connection()

    assert rebuilt_ids == {"NA1_1", "LIVE_5"}
    assert failures == []
    assert live_features



def test_one_failing_match_does_not_stop_the_rest_or_lose_its_features(tmp_path):
    open_database(tmp_path)
    db.insert_match(match_row("NA1_OLDER", "p1", match_date=1_000))
    db.insert_match(
        match_row("LIVE_BAD", "p1", match_date=2_000, lane_minions_killed=None)
    )
    db.insert_match(match_row("NA1_NEWER", "p1", match_date=3_000))
    db.insert_feature(
        {
            "match_id": "LIVE_BAD",
            "puuid": "p1",
            "feature_name": "cs_total",
            "feature_value": 7,
        }
    )

    results, failures = rebuild_all_matches()
    kept = feature_rows("LIVE_BAD", "p1")
    older = feature_rows("NA1_OLDER", "p1")
    db.close_connection()

    assert [match_id for match_id, _ in failures] == ["LIVE_BAD"]
    assert {match_id for match_id, _, _ in results} == {"NA1_OLDER", "NA1_NEWER"}
    assert kept == [("cs_total", 7)]
    assert older


def stale_feature(match_id):
    return {
        "match_id": match_id,
        "puuid": "p1",
        "feature_name": "cs_total",
        "feature_value": 7,
    }


def test_a_failed_insert_keeps_the_old_features(tmp_path, monkeypatch):
    open_database(tmp_path)
    db.insert_match(match_row("NA1_1", "p1"))
    db.insert_feature(stale_feature("NA1_1"))
    db.replace_match_rules("NA1_1", "p1", [RuleType("Stale Rule", "old", 5)])
    real_execute = db._cur().execute
    calls = {"inserts": 0}

    def fail_on_second_insert(sql, *args):
        if sql.startswith("INSERT INTO features"):
            calls["inserts"] += 1
            if calls["inserts"] == 2:
                raise sqlite3.OperationalError("database is locked")
        return real_execute(sql, *args)

    monkeypatch.setattr(db, "_cur", lambda: FakeCursor(fail_on_second_insert))

    rebuilt, failed = rebuild_all_matches()
    monkeypatch.undo()
    kept = feature_rows("NA1_1", "p1")
    rules = {row["rule_name"] for row in db.get_match_rules("NA1_1", "p1")}
    db.close_connection()

    assert [match_id for match_id, _ in failed] == ["NA1_1"]
    assert kept == [("cs_total", 7)]
    assert rules == {"Stale Rule"}


def test_failing_rules_keep_the_old_features(tmp_path, monkeypatch):
    import features.rebuild as rebuild

    open_database(tmp_path)
    db.insert_match(match_row("NA1_1", "p1"))
    db.insert_feature(stale_feature("NA1_1"))

    def rules_crash(features):
        raise RuntimeError("rules crashed")

    monkeypatch.setattr(rebuild, "rules_for_features", rules_crash)
    rebuilt, failed = rebuild_all_matches()
    kept = feature_rows("NA1_1", "p1")
    db.close_connection()

    assert [match_id for match_id, _ in failed] == ["NA1_1"]
    assert kept == [("cs_total", 7)]


def test_a_failed_feature_replace_keeps_the_events_stored_before_it(tmp_path):
    open_database(tmp_path)
    db.insert_match(match_row("NA1_1", "p1"))
    db.insert_event(event("NA1_1", "p1", "DRAGON_PARTICIPATION", 600_000))
    broken_feature = {"feature_name": "cs_total", "feature_value": None}

    with pytest.raises(sqlite3.IntegrityError):
        db.replace_features_and_rules("NA1_1", "p1", [broken_feature], [])
    events = db.get_events("NA1_1", "p1")
    db.close_connection()

    assert [stored["timestamp"] for stored in events] == [600_000]


class FakeCursor:
    def __init__(self, execute):
        self.execute = execute
        self.real = db.cursor

    def __getattr__(self, name):
        return getattr(self.real, name)
