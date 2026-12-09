import json
from pathlib import Path

import pytest

from analysis.death_patterns import (
    PATTERN_FEATURES,
    PATTERN_ORDER,
    PATTERNS,
    Kill,
    Participant,
    Point,
    diagnose_death,
    habit_share,
    positions_at,
)
from rules.registry import RULE_GROUPS

SHARED = json.loads(
    (Path(__file__).parent / "fixtures" / "death_patterns.json").read_text()
)


def frames_from(raw_frames):
    return [
        {int(pid): Point(spot["x"], spot["y"]) for pid, spot in frame.items()}
        for frame in raw_frames
    ]


def participants_from(raw_participants):
    return [
        Participant(participant_id=p["participantId"], team_id=p["teamId"])
        for p in raw_participants
    ]


def kill_from(raw_kill):
    return Kill(
        timestamp=raw_kill["timestamp"],
        killer_id=raw_kill["killerId"],
        victim_id=raw_kill["victimId"],
        assisting_ids=raw_kill["assistingIds"],
        position=Point(raw_kill["position"]["x"], raw_kill["position"]["y"]),
    )


@pytest.mark.parametrize(
    "death_case", SHARED["deathCases"], ids=[c["name"] for c in SHARED["deathCases"]]
)
def test_death_diagnosis_matches_the_dashboard(death_case):
    kill = kill_from(death_case["kill"])
    moment = positions_at(frames_from(death_case["frames"]), kill.timestamp)

    diagnosis = diagnose_death(
        kill, moment, participants_from(death_case["participants"])
    )

    assert {"pattern": diagnosis.pattern, "region": diagnosis.region} == death_case[
        "expected"
    ]


@pytest.mark.parametrize(
    "habit_case", SHARED["habitCases"], ids=[c["name"] for c in SHARED["habitCases"]]
)
def test_teammate_habit_matches_the_dashboard(habit_case):
    share = habit_share(
        frames_from(habit_case["frames"]),
        habit_case["me"],
        habit_case["team"],
        habit_case["fromMinute"],
    )

    if habit_case["expected"] is None:
        assert share is None
    else:
        assert share == pytest.approx(habit_case["expected"])


def test_pattern_order_names_rules_and_features_match_the_dashboard():
    assert list(PATTERN_ORDER) == SHARED["patterns"]["order"]
    assert PATTERN_FEATURES == SHARED["patterns"]["features"]
    assert {p: PATTERNS[p].name for p in PATTERN_ORDER} == SHARED["patterns"]["names"]
    assert {p: PATTERNS[p].rule for p in PATTERN_ORDER} == SHARED["patterns"]["rules"]


def test_rule_groups_match_the_dashboard():
    for feature_name, rule_names in SHARED["ruleGroups"].items():
        assert list(RULE_GROUPS[feature_name]) == rule_names
