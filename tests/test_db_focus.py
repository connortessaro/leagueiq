import storage.db as db


def make_match_row(match_id):
    return {
        "match_id": match_id,
        "puuid": "puuid-1",
        "match_date": 1,
        "game_duration": 1800,
        "champion_name": "Jinx",
        "assists": 3,
        "deaths": 9,
        "gold_earned": 12000,
        "kills": 5,
        "vision_score": 18,
        "role": "BOT",
        "lane_minions_killed": 150,
        "jungle_minions_killed": 0,
        "kill_participation": 0.5,
        "game_cs_per_minute": 5.0,
        "total_damage_dealt_to_champions": 20000,
        "win": False,
        "gold_at_10": 3800,
        "cs_at_10": 70,
        "xp_at_10": 4500,
        "gold_diff_at_15": -700,
    }


def test_focus_item_round_trip(tmp_path):
    db.open_connection(str(tmp_path / "test.db"))
    db.init_db()
    db.insert_match(make_match_row("NA1_100"))

    assert db.get_open_focus_item() is None

    focus_id = db.insert_focus_item(
        {
            "match_id": "NA1_100",
            "rule_name": "Poor Early CS",
            "text": "Farm better",
            "status": "open",
            "created_at": 123,
        }
    )

    open_item = db.get_open_focus_item()
    assert open_item is not None
    assert open_item["id"] == focus_id
    assert open_item["rule_name"] == "Poor Early CS"

    db.update_focus_item_status(focus_id, "accomplished", "NA1_101")
    assert db.get_open_focus_item() is None

    db.close_connection()
