import pytest

import rules.rules_engine as rules_engine
import storage.db as db
from features.feature_builder import extract_features
from rules.registry import RULE_GROUPS, group_for_rule
from tests.test_feature_builder import event, match_row
from tests.timeline_fakes import death_alone, store_timeline

EVENT_TYPES = (
    "DRAGON_PARTICIPATION",
    "RIFT_HERALD_PARTICIPATION",
    "BARON_PARTICIPATION",
    "EARLY_DEATH",
    "STRUCTURE_PARTICIPATION",
)

SWEEP_VALUES = (
    [tenth / 10 for tenth in range(-30, 30)]
    + list(range(0, 20))
    + list(range(-2000, 6001, 50))
)


@pytest.fixture
def every_feature_name(tmp_path):
    db.open_connection(str(tmp_path / "groups.db"))
    db.init_db()
    db.insert_match(match_row("NA1_1", "p1", level_at_10=8))
    for event_type in EVENT_TYPES:
        db.insert_event(event("NA1_1", "p1", event_type, 60_000))
    store_timeline("NA1_1", "p1", [death_alone(20)])
    names = {feature["feature_name"] for feature in extract_features("NA1_1", "p1")}
    yield names
    db.close_connection()


def rule_names_emitted_for(feature_name, monkeypatch):
    emitted = set()
    for value in SWEEP_VALUES:
        rows = [{"feature_name": feature_name, "feature_value": value}]
        monkeypatch.setattr(
            rules_engine.db, "get_features", lambda match_id, puuid: rows
        )
        emitted |= {rule.rule_name for rule in rules_engine.evaluate_rules("m", "p")}
    return emitted


def test_rule_groups_list_every_rule_each_feature_can_emit(
    every_feature_name, monkeypatch
):
    assert set(RULE_GROUPS) <= every_feature_name
    for feature_name in sorted(every_feature_name):
        expected = set(RULE_GROUPS.get(feature_name, ()))
        assert rule_names_emitted_for(feature_name, monkeypatch) == expected, (
            feature_name
        )


def test_group_for_rule_ignores_case():
    assert group_for_rule("significant GOLD deficit") == "gold_diff_at_15"
    assert group_for_rule("Early Deaths") == "early_death"
    assert group_for_rule("Tilted") is None
