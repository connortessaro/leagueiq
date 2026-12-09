import pytest

import storage.db as db
from analysis.death_patterns import PATTERN_FEATURES, PATTERNS
from coach.main_problem import MainProblem, main_problem, main_problem_drill
from rules.types import RuleType
from tests.test_feature_builder import match_row

PUUID = "riot-puuid"


@pytest.fixture
def fresh_db():
    db.open_connection(":memory:")
    db.init_db()
    yield
    db.close_connection()


def store_game(match_id, match_date, puuid=PUUID, **pattern_counts):
    db.insert_match(match_row(match_id, puuid, match_date=match_date))
    for pattern, feature_name in PATTERN_FEATURES.items():
        db.insert_feature(
            {
                "match_id": match_id,
                "puuid": puuid,
                "feature_name": feature_name,
                "feature_value": pattern_counts.get(pattern, 0),
            }
        )


def test_main_problem_is_the_pattern_with_the_most_deaths_in_the_last_10_games(
    fresh_db,
):
    store_game("NA1_3", 3000, outnumbered=2, alone=1)
    store_game("NA1_2", 2000, even=1)
    store_game("NA1_1", 1000, outnumbered=1, lane=1)

    assert main_problem(PUUID) == MainProblem(
        pattern="outnumbered", deaths=3, total_deaths=6, games=3
    )


def test_main_problem_only_counts_the_last_10_riot_games(fresh_db):
    store_game("NA1_OLD", 1, lane=9)
    for index in range(10):
        store_game(f"NA1_{index}", 1000 + index, alone=1)
    store_game("LIVE_1", 9999, puuid=PUUID, teamfight=20)

    problem = main_problem(PUUID)

    assert problem == MainProblem(pattern="alone", deaths=10, total_deaths=10, games=10)


def test_main_problem_ignores_games_without_pattern_counts(fresh_db):
    store_game("NA1_1", 1000, even=1)
    db.insert_match(match_row("NA1_2", PUUID, match_date=2000))

    assert main_problem(PUUID) == MainProblem(
        pattern="even", deaths=1, total_deaths=1, games=1
    )


def test_main_problem_breaks_a_tie_in_the_dashboard_order(fresh_db):
    store_game("NA1_1", 1000, even=1, alone=1, outnumbered=1)

    problem = main_problem(PUUID)

    assert problem is not None
    assert problem.pattern == "alone"


def test_no_main_problem_without_deaths(fresh_db):
    assert main_problem(PUUID) is None
    store_game("NA1_1", 1000)
    assert main_problem(PUUID) is None


def test_main_problem_becomes_the_drill_when_its_rule_fired_this_game():
    problem = MainProblem(pattern="outnumbered", deaths=17, total_deaths=45, games=10)
    rules = [
        RuleType("Outnumbered: 2+ deaths", "died outnumbered", 4),
        RuleType("Poor Early CS", "cs low", 4),
    ]

    assert main_problem_drill(problem, rules) == {
        "rule_name": "Outnumbered: 2+ deaths",
        "text": PATTERNS["outnumbered"].rule,
    }


def test_main_problem_is_not_the_drill_when_its_rule_did_not_fire():
    problem = MainProblem(pattern="outnumbered", deaths=17, total_deaths=45, games=10)
    rules = [
        RuleType("Outnumbered: 1 death", "died outnumbered once", 2),
        RuleType("Caught alone: 2+ deaths", "died alone", 4),
    ]

    assert main_problem_drill(problem, rules) is None
    assert main_problem_drill(None, rules) is None
