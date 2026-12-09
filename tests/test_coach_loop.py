import json

import pytest

import coach.loop
import coach.review
import storage.db as db
from analysis.death_patterns import PATTERNS
from coach.loop import process_finished_match
from features.feature_builder import build_features
from tests.timeline_fakes import death_alone, death_outnumbered, store_timeline

PUUID = "local:Me#1103"


@pytest.fixture
def fresh_db(tmp_path):
    db.open_connection(str(tmp_path / "coach.db"))
    db.init_db()
    db.insert_account(PUUID, "Me", "1103")
    yield
    db.close_connection()


def open_drill(rule_name, text="the drill"):
    return db.insert_focus_item(
        {
            "match_id": None,
            "rule_name": rule_name,
            "text": text,
            "status": "open",
            "created_at": 1,
        }
    )


def finished_game(**overrides):
    row = {
        "match_id": None,
        "puuid": PUUID,
        "match_date": 1_700_000_000_000,
        "game_duration": 1800,
        "champion_name": "Jhin",
        "kills": 8,
        "deaths": 1,
        "assists": 9,
        "gold_earned": None,
        "vision_score": None,
        "role": "BOTTOM",
        "lane_minions_killed": 240,
        "jungle_minions_killed": 0,
        "kill_participation": 0.65,
        "game_cs_per_minute": 8.0,
        "total_damage_dealt_to_champions": None,
        "win": None,
        "gold_at_10": None,
        "cs_at_10": 80,
        "xp_at_10": None,
        "gold_diff_at_15": None,
        "level_at_10": 9,
    }
    row.update(overrides)
    return row


def model_replies(reply):
    def fake_ask_model(prompt):
        return json.dumps(reply)

    return fake_ask_model


def model_fails(prompt):
    raise RuntimeError("gateway down")


def open_drill_rule_name():
    row = db.get_open_focus_item()
    return None if row is None else row["rule_name"]


def oldest_drill_status():
    return db.get_focus_history()[-1]["status"]


def test_clean_game_closes_drill_saves_review_and_opens_no_drill(fresh_db, monkeypatch):
    open_drill("Poor Early CS")
    monkeypatch.setattr(
        coach.review, "ask_model", model_replies({"review": "Clean farming, keep it."})
    )

    result = process_finished_match(finished_game(), notify=lambda message: None)

    assert oldest_drill_status() == "accomplished"
    assert db.get_open_focus_item() is None
    reviews = db.get_recent_reviews()
    assert [review["review"] for review in reviews] == ["Clean farming, keep it."]
    assert reviews[0]["focus_rule"] is None
    assert result is not None
    assert result["focus"] is None


def test_clean_game_keeps_watching_a_drill_it_could_not_check(fresh_db, monkeypatch):
    open_drill("Significant Gold Deficit", text="trade less")
    monkeypatch.setattr(
        coach.review, "ask_model", model_replies({"review": "Good game."})
    )

    process_finished_match(finished_game(), notify=lambda message: None)

    assert oldest_drill_status() == "unknown"
    open_row = db.get_open_focus_item()
    assert open_row is not None
    assert (open_row["rule_name"], open_row["text"]) == (
        "Significant Gold Deficit",
        "trade less",
    )


def test_model_failure_saves_outcome_keeps_drill_and_raises(fresh_db, monkeypatch):
    open_drill("Poor Early CS", text="farm")
    monkeypatch.setattr(coach.review, "ask_model", model_fails)

    with pytest.raises(RuntimeError):
        process_finished_match(finished_game(cs_at_10=30), notify=lambda message: None)

    assert oldest_drill_status() == "not_accomplished"
    assert open_drill_rule_name() == "Poor Early CS"
    assert db.get_recent_reviews() == []


def crashes(*args):
    raise RuntimeError("bug")


def test_main_problem_crash_keeps_drill_and_raises(fresh_db, monkeypatch):
    open_drill("Poor Early CS", text="farm")
    monkeypatch.setattr(coach.loop, "main_problem", crashes)
    monkeypatch.setattr(
        coach.review, "ask_model", model_replies({"review": "Farm more."})
    )

    with pytest.raises(RuntimeError):
        process_finished_match(finished_game(cs_at_10=30), notify=lambda message: None)

    assert oldest_drill_status() == "not_accomplished"
    assert open_drill_rule_name() == "Poor Early CS"
    assert db.get_recent_reviews() == []


def test_main_problem_drill_crash_keeps_drill_and_raises(fresh_db, monkeypatch):
    open_drill("Poor Early CS", text="farm")
    monkeypatch.setattr(coach.loop, "main_problem_drill", crashes)
    monkeypatch.setattr(
        coach.review, "ask_model", model_replies({"review": "Farm more."})
    )

    with pytest.raises(RuntimeError):
        process_finished_match(finished_game(cs_at_10=30), notify=lambda message: None)

    assert oldest_drill_status() == "not_accomplished"
    assert open_drill_rule_name() == "Poor Early CS"
    assert db.get_recent_reviews() == []


def test_model_failure_after_accomplished_drill_opens_main_problem_drill(
    fresh_db, monkeypatch
):
    earlier_riot_game("NA1_1", 1_000, [death_outnumbered(20), death_alone(25)])
    store_timeline("NA1_2", PUUID, [death_outnumbered(17), death_outnumbered(22)])
    open_drill("Poor Early CS", text="farm")
    monkeypatch.setattr(coach.review, "ask_model", model_fails)

    with pytest.raises(RuntimeError):
        process_finished_match(
            finished_game(match_id="NA1_2", match_date=2_000),
            notify=lambda message: None,
        )

    assert oldest_drill_status() == "accomplished"
    open_row = db.get_open_focus_item()
    assert open_row is not None
    assert (open_row["rule_name"], open_row["text"]) == (
        "Outnumbered: 2+ deaths",
        PATTERNS["outnumbered"].rule,
    )
    assert db.get_recent_reviews() == []


def test_model_failure_after_missed_drill_opens_main_problem_drill(
    fresh_db, monkeypatch
):
    earlier_riot_game("NA1_1", 1_000, [death_outnumbered(20), death_alone(25)])
    store_timeline("NA1_2", PUUID, [death_outnumbered(17), death_outnumbered(22)])
    open_drill("Poor Early CS", text="farm")
    monkeypatch.setattr(coach.review, "ask_model", model_fails)

    with pytest.raises(RuntimeError):
        process_finished_match(
            finished_game(match_id="NA1_2", match_date=2_000, cs_at_10=30),
            notify=lambda message: None,
        )

    assert oldest_drill_status() == "not_accomplished"
    assert open_drill_rule_name() == "Outnumbered: 2+ deaths"
    assert db.get_recent_reviews() == []


def test_model_picking_a_rule_that_did_not_fire_is_a_failed_review(
    fresh_db, monkeypatch
):
    open_drill("Poor Early CS")
    monkeypatch.setattr(
        coach.review,
        "ask_model",
        model_replies(
            {
                "review": "Ward more.",
                "focus": {"rule_name": "Poor Vision Control", "text": "ward"},
            }
        ),
    )

    with pytest.raises(ValueError):
        process_finished_match(finished_game(cs_at_10=30), notify=lambda message: None)

    assert oldest_drill_status() == "not_accomplished"
    assert open_drill_rule_name() == "Poor Early CS"
    assert db.get_recent_reviews() == []


def test_new_drill_is_stored_with_the_engine_rule_name(fresh_db, monkeypatch):
    monkeypatch.setattr(
        coach.review,
        "ask_model",
        model_replies(
            {
                "review": "Farm more.",
                "focus": {"rule_name": "poor early cs", "text": "last-hit"},
            }
        ),
    )

    process_finished_match(finished_game(cs_at_10=30), notify=lambda message: None)

    assert open_drill_rule_name() == "Poor Early CS"
    assert db.get_recent_reviews()[0]["focus_rule"] == "Poor Early CS"


def test_riot_game_without_early_deaths_accomplishes_early_death_drill(
    fresh_db, monkeypatch
):
    open_drill("Early Death")
    monkeypatch.setattr(
        coach.review, "ask_model", model_replies({"review": "Safe laning."})
    )

    process_finished_match(
        finished_game(match_id="NA1_5000"), notify=lambda message: None
    )

    assert oldest_drill_status() == "accomplished"


def test_live_game_cannot_check_an_early_death_drill(fresh_db, monkeypatch):
    open_drill("Early Death")
    monkeypatch.setattr(
        coach.review, "ask_model", model_replies({"review": "Safe laning."})
    )

    process_finished_match(finished_game(), notify=lambda message: None)

    assert oldest_drill_status() == "unknown"


def test_riot_game_without_dragon_rows_cannot_check_a_dragon_drill(
    fresh_db, monkeypatch
):
    open_drill("Low Dragon Participation")
    monkeypatch.setattr(
        coach.review, "ask_model", model_replies({"review": "Good game."})
    )

    process_finished_match(
        finished_game(match_id="NA1_5001"), notify=lambda message: None
    )

    assert oldest_drill_status() == "unknown"


def earlier_riot_game(match_id, match_date, my_deaths, role="BOTTOM"):
    db.insert_match(finished_game(match_id=match_id, match_date=match_date, role=role))
    store_timeline(match_id, PUUID, my_deaths)
    build_features(match_id, PUUID)


def test_main_problem_becomes_the_drill_when_it_happened_again(fresh_db, monkeypatch):
    earlier_riot_game("NA1_1", 1_000, [death_outnumbered(20), death_alone(25)])
    store_timeline("NA1_2", PUUID, [death_outnumbered(17), death_outnumbered(22)])
    monkeypatch.setattr(
        coach.review, "ask_model", model_replies({"review": "You got collapsed on."})
    )

    result = process_finished_match(
        finished_game(match_id="NA1_2", match_date=2_000), notify=lambda message: None
    )

    open_row = db.get_open_focus_item()
    assert open_row is not None
    assert (open_row["rule_name"], open_row["text"]) == (
        "Outnumbered: 2+ deaths",
        PATTERNS["outnumbered"].rule,
    )
    assert db.get_recent_reviews()[0]["focus_rule"] == "Outnumbered: 2+ deaths"
    assert result is not None
    assert result["focus"]["rule_name"] == "Outnumbered: 2+ deaths"


def test_model_picks_the_drill_when_the_main_problem_did_not_happen(
    fresh_db, monkeypatch
):
    earlier_riot_game(
        "NA1_1",
        1_000,
        [death_outnumbered(17), death_outnumbered(20), death_outnumbered(25)],
    )
    store_timeline("NA1_2", PUUID, [death_alone(20)])
    monkeypatch.setattr(
        coach.review,
        "ask_model",
        model_replies(
            {
                "review": "Farm more.",
                "focus": {"rule_name": "Poor Early CS", "text": "last-hit"},
            }
        ),
    )

    process_finished_match(
        finished_game(match_id="NA1_2", match_date=2_000, cs_at_10=30),
        notify=lambda message: None,
    )

    assert open_drill_rule_name() == "Poor Early CS"


def test_review_prompt_names_the_main_problem(fresh_db, monkeypatch):
    earlier_riot_game("NA1_1", 1_000, [death_outnumbered(20), death_outnumbered(25)])
    prompts = []

    def remember_prompt(prompt):
        prompts.append(prompt)
        return json.dumps({"review": "Good game."})

    monkeypatch.setattr(coach.review, "ask_model", remember_prompt)

    process_finished_match(
        finished_game(match_id="NA1_2", match_date=2_000), notify=lambda message: None
    )

    assert PATTERNS["outnumbered"].name in prompts[0]
    assert PATTERNS["outnumbered"].rule in prompts[0]


def assign_lane(match_id, lane):
    db.replace_timeline(
        match_id,
        {
            "participants": [
                {
                    "match_id": match_id,
                    "participant_id": 1,
                    "puuid": finished_game()["puuid"],
                    "team_id": 100,
                    "champion_name": "Jhin",
                    "team_position": lane,
                }
            ]
        },
    )


def test_off_role_game_leaves_the_drill_ungraded(fresh_db, monkeypatch):
    for index in range(3):
        db.insert_match(
            finished_game(match_id=f"NA1_{index}", match_date=1_000 + index, role="DUO")
        )
        assign_lane(f"NA1_{index}", "BOTTOM")
    assign_lane("NA1_9", "TOP")
    open_drill("Poor Early CS", text="farm")
    monkeypatch.setattr(
        coach.review,
        "ask_model",
        model_replies(
            {
                "review": "Rough game.",
                "focus": {"rule_name": "Poor Early CS", "text": "farm"},
            }
        ),
    )

    process_finished_match(
        finished_game(match_id="NA1_9", match_date=9_000, role="CARRY", cs_at_10=30),
        notify=lambda message: None,
    )

    assert oldest_drill_status() == "unknown"
    assert open_drill_rule_name() == "Poor Early CS"


def test_game_in_the_usual_role_grades_the_drill(fresh_db, monkeypatch):
    for index in range(3):
        db.insert_match(
            finished_game(match_id=f"NA1_{index}", match_date=1_000 + index, role="DUO")
        )
        assign_lane(f"NA1_{index}", "BOTTOM")
    assign_lane("NA1_9", "BOTTOM")
    open_drill("Poor Early CS", text="farm")
    monkeypatch.setattr(
        coach.review,
        "ask_model",
        model_replies(
            {
                "review": "Farm more.",
                "focus": {"rule_name": "Poor Early CS", "text": "farm"},
            }
        ),
    )

    process_finished_match(
        finished_game(match_id="NA1_9", match_date=9_000, role="CARRY", cs_at_10=30),
        notify=lambda message: None,
    )

    assert oldest_drill_status() == "not_accomplished"
