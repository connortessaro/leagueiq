import json

import pytest

from coach.focus import FocusItem
from coach.review import build_review_prompt, parse_review_response
from rules.types import RuleType


MATCH_SUMMARY = {
    "champion_name": "Jinx",
    "win": False,
    "kills": 5,
    "deaths": 9,
    "assists": 3,
    "game_cs_per_minute": 6.1,
    "vision_score": 18,
    "gold_at_10": 3800,
    "gold_diff_at_15": -700,
}


def make_rules():
    return [
        RuleType(rule_name="Poor Early CS", message="cs low", severity=4),
        RuleType(rule_name="Good Early CS", message="cs good", severity=1),
        RuleType(rule_name="Poor Vision Control", message="no wards", severity=4),
    ]


def test_prompt_contains_findings_and_rule_catalog():
    prompt = build_review_prompt(MATCH_SUMMARY, make_rules(), None, None)
    assert "Jinx" in prompt
    assert "Defeat" in prompt
    assert "Poor Early CS" in prompt
    assert "Poor Vision Control" in prompt
    assert "Good Early CS" not in prompt


def test_prompt_contains_previous_focus():
    previous = FocusItem(
        id=1,
        match_id="NA1_1",
        rule_name="Poor Early CS",
        text="Farm better before 10 minutes",
        status="open",
    )
    prompt = build_review_prompt(MATCH_SUMMARY, make_rules(), previous, "accomplished")
    assert "Farm better before 10 minutes" in prompt
    assert "accomplished" in prompt


def test_clean_game_response_has_no_drill():
    parsed = parse_review_response(json.dumps({"review": "Clean game."}), [])
    assert parsed == {"review": "Clean game.", "focus": None}


def test_drill_outside_the_negative_rules_is_rejected():
    content = json.dumps(
        {"review": "r", "focus": {"rule_name": "Poor Early Levels", "text": "t"}}
    )
    with pytest.raises(ValueError):
        parse_review_response(content, make_rules())


def test_parses_plain_json():
    content = json.dumps(
        {
            "review": "You died a lot early.",
            "focus": {"rule_name": "Poor Early CS", "text": "Farm safer."},
        }
    )
    parsed = parse_review_response(content, make_rules())
    assert parsed["review"] == "You died a lot early."
    assert parsed["focus"]["rule_name"] == "Poor Early CS"


def test_parses_fenced_json():
    content = (
        "```json\n"
        + json.dumps(
            {
                "review": "Short review.",
                "focus": {"rule_name": "Poor Vision Control", "text": "Ward more."},
            }
        )
        + "\n```"
    )
    parsed = parse_review_response(content, make_rules())
    assert parsed["focus"]["rule_name"] == "Poor Vision Control"


def test_parses_json_with_surrounding_text():
    content = "Here is my review: " + json.dumps(
        {
            "review": "Short review.",
            "focus": {"rule_name": "Poor Early CS", "text": "Farm safer."},
        }
    )
    parsed = parse_review_response(content, make_rules())
    assert parsed["focus"]["text"] == "Farm safer."
