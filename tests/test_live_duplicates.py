import storage.db as db
from ingest.live_duplicates import merge_live_duplicates
from rules.types import RuleType
from tests.test_feature_builder import event, match_row

RIOT_PUUID = "riot-puuid"
LOCAL_PUUID = "local:me#1103"
RIOT_START_MS = 1_796_158_656_996
RIOT_DURATION_SECONDS = 2275
LIVE_FINISHED_MS = RIOT_START_MS + RIOT_DURATION_SECONDS * 1000 + 30_000


def open_database(tmp_path):
    db.open_connection(str(tmp_path / "duplicates.db"))
    db.init_db()
    db.insert_account(RIOT_PUUID, "me", "1103")
    db.insert_account(LOCAL_PUUID, "Me", "1103")


def insert_riot_game(match_id="NA1_9", **overrides):
    fields = {
        "match_date": RIOT_START_MS,
        "game_duration": RIOT_DURATION_SECONDS,
        "champion_name": "Jhin",
    }
    fields.update(overrides)
    db.insert_match(match_row(match_id, RIOT_PUUID, **fields))


def insert_live_game(match_id="LIVE_1", **overrides):
    fields = {
        "match_date": LIVE_FINISHED_MS,
        "game_duration": RIOT_DURATION_SECONDS + 2,
        "champion_name": "Jhin",
    }
    fields.update(overrides)
    db.insert_match(match_row(match_id, LOCAL_PUUID, **fields))


def stored_match_ids():
    return {row["match_id"] for row in db.get_table_rows("matches")}


def test_live_copy_of_a_riot_game_is_removed(tmp_path):
    open_database(tmp_path)
    insert_riot_game()
    insert_live_game()

    merged = merge_live_duplicates()
    remaining = stored_match_ids()
    db.close_connection()

    assert merged == [("LIVE_1", "NA1_9")]
    assert remaining == {"NA1_9"}


def test_live_rows_features_and_rules_go_with_the_live_match(tmp_path):
    open_database(tmp_path)
    insert_riot_game()
    insert_live_game()
    db.insert_feature(
        {
            "match_id": "LIVE_1",
            "puuid": LOCAL_PUUID,
            "feature_name": "cs_total",
            "feature_value": 1,
        }
    )
    db.replace_match_rules("LIVE_1", LOCAL_PUUID, [])

    merge_live_duplicates()
    leftover_features = db.get_features("LIVE_1", LOCAL_PUUID)
    db.close_connection()

    assert leftover_features == []


def test_review_and_drills_follow_the_game_to_the_riot_row(tmp_path):
    open_database(tmp_path)
    insert_riot_game()
    insert_live_game()
    db.save_review(
        {
            "match_id": "LIVE_1",
            "review": "live review",
            "focus_rule": "Many Deaths",
            "focus_text": "stay alive",
            "coach_lines": "",
            "created_at": 1,
        }
    )
    drill_id = db.insert_focus_item(
        {
            "match_id": "LIVE_1",
            "rule_name": "Many Deaths",
            "text": "stay alive",
            "status": "open",
            "created_at": 1,
        }
    )
    db.update_focus_item_status(drill_id, "accomplished", "LIVE_1")

    merge_live_duplicates()
    reviews = db.get_recent_reviews()
    drills = db.get_table_rows("focus_items")
    db.close_connection()

    assert [review["match_id"] for review in reviews] == ["NA1_9"]
    assert drills[0]["match_id"] == "NA1_9"
    assert drills[0]["checked_match_id"] == "NA1_9"


def test_riot_review_wins_when_both_games_have_one(tmp_path):
    open_database(tmp_path)
    insert_riot_game()
    insert_live_game()
    for match_id, text in (("NA1_9", "riot review"), ("LIVE_1", "live review")):
        db.save_review(
            {
                "match_id": match_id,
                "review": text,
                "focus_rule": None,
                "focus_text": None,
                "coach_lines": "",
                "created_at": 1,
            }
        )

    merge_live_duplicates()
    reviews = db.get_recent_reviews()
    db.close_connection()

    assert [(r["match_id"], r["review"]) for r in reviews] == [("NA1_9", "riot review")]


def test_capture_marks_are_kept(tmp_path):
    open_database(tmp_path)
    insert_riot_game()
    insert_live_game()
    db.insert_capture_mark(
        LOCAL_PUUID,
        1234,
        {
            "bucket": 1,
            "game_time": 35.0,
            "level": 1,
            "cs": 0,
            "gold": None,
            "kills": 0,
            "deaths": 0,
            "assists": 0,
            "opponent_gold": None,
        },
    )

    merge_live_duplicates()
    marks = db.get_capture_marks(1234)
    db.close_connection()

    assert len(marks) == 1


def test_a_different_champion_is_not_a_duplicate(tmp_path):
    open_database(tmp_path)
    insert_riot_game()
    insert_live_game(champion_name="Caitlyn")

    merged = merge_live_duplicates()
    remaining = stored_match_ids()
    db.close_connection()

    assert merged == []
    assert remaining == {"NA1_9", "LIVE_1"}


def test_a_game_that_ended_much_later_is_not_a_duplicate(tmp_path):
    open_database(tmp_path)
    insert_riot_game()
    insert_live_game(match_date=LIVE_FINISHED_MS + 20 * 60 * 1000)

    merged = merge_live_duplicates()
    db.close_connection()

    assert merged == []


def test_live_champion_name_matches_riot_internal_name(tmp_path):
    open_database(tmp_path)
    db.insert_match(
        match_row(
            "NA1_9",
            RIOT_PUUID,
            match_date=RIOT_START_MS,
            game_duration=RIOT_DURATION_SECONDS,
            champion_name="MonkeyKing",
        )
    )
    insert_live_game(champion_name="Wukong")

    merged = merge_live_duplicates()
    db.close_connection()

    assert merged == [("LIVE_1", "NA1_9")]


def test_a_live_only_game_is_kept(tmp_path):
    open_database(tmp_path)
    insert_live_game()

    merged = merge_live_duplicates()
    remaining = stored_match_ids()
    db.close_connection()

    assert merged == []
    assert remaining == {"LIVE_1"}


def test_riot_row_gets_its_own_features_and_rules_after_the_merge(tmp_path):
    open_database(tmp_path)
    insert_riot_game(deaths=11, game_duration=RIOT_DURATION_SECONDS)
    insert_live_game(deaths=11)
    db.replace_match_rules("LIVE_1", LOCAL_PUUID, [RuleType("Many Deaths", "m", 4)])

    merge_live_duplicates()
    rule_names = {row["rule_name"] for row in db.get_match_rules("NA1_9", RIOT_PUUID)}
    feature_names = {
        row["feature_name"] for row in db.get_features("NA1_9", RIOT_PUUID)
    }
    db.close_connection()

    assert "Many Deaths" in rule_names
    assert "deaths_per_10_min" in feature_names


def test_rebuilt_features_include_the_riot_games_events(tmp_path):
    open_database(tmp_path)
    insert_riot_game()
    insert_live_game()
    db.insert_event(event("NA1_9", RIOT_PUUID, "DRAGON_PARTICIPATION", 600_000))

    merge_live_duplicates()
    feature_names = {
        row["feature_name"] for row in db.get_features("NA1_9", RIOT_PUUID)
    }
    db.close_connection()

    assert "dragon_participation" in feature_names


def test_another_players_riot_game_is_not_a_duplicate(tmp_path):
    open_database(tmp_path)
    db.insert_account("friend-puuid", "friend", "9999")
    db.insert_match(
        match_row(
            "NA1_FRIEND",
            "friend-puuid",
            match_date=RIOT_START_MS,
            game_duration=RIOT_DURATION_SECONDS,
            champion_name="Jhin",
        )
    )
    insert_riot_game()
    insert_live_game()

    merged = merge_live_duplicates()
    remaining = stored_match_ids()
    db.close_connection()

    assert merged == [("LIVE_1", "NA1_9")]
    assert remaining == {"NA1_FRIEND", "NA1_9"}


def test_rows_with_missing_times_are_skipped_without_error(tmp_path):
    open_database(tmp_path)
    insert_riot_game(game_duration=None)
    insert_live_game("LIVE_NO_DATE", match_date=None)
    insert_live_game("LIVE_1")

    merged = merge_live_duplicates()
    remaining = stored_match_ids()
    db.close_connection()

    assert merged == []
    assert remaining == {"NA1_9", "LIVE_NO_DATE", "LIVE_1"}
