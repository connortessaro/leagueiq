import pytest

from live.capture import GameCapture


def make_player(riot_id, champion, team, position, level, cs, gold, k=0, d=0, a=0):
    return {
        "riotId": riot_id,
        "championName": champion,
        "team": team,
        "position": position,
        "level": level,
        "totalGold": gold,
        "scores": {"kills": k, "deaths": d, "assists": a, "creepScore": cs},
    }


def feed_me(capture, game_time, level, cs, gold, k=0, d=0, a=0, opponent_gold=0):
    me = make_player(
        "Me#1103", "Jhin", "ORDER", "BOTTOM", level, cs, gold, k=k, d=d, a=a
    )
    playerlist = [
        me,
        make_player(
            "Foe#1", "Caitlyn", "CHAOS", "BOTTOM", level + 1, cs + 5, opponent_gold
        ),
        make_player("Ally#1", "Thresh", "ORDER", "SUPPORT", 5, 20, 3000, k=2),
    ]
    return capture.on_poll(game_time, me, playerlist)


def test_marks_are_kept_per_30s_bucket():
    capture = GameCapture()
    feed_me(capture, 100.0, 4, 30, 2000)
    feed_me(capture, 110.0, 4, 35, 2100)
    feed_me(capture, 131.0, 5, 40, 2300)
    assert len(capture.marks) == 2
    assert capture.marks[0].cs == 35
    assert capture.marks[1].cs == 40


def test_mark_near_picks_closest_bucket():
    capture = GameCapture()
    feed_me(capture, 590.0, 7, 60, 3400)
    feed_me(capture, 615.0, 8, 65, 3600)
    mark = capture.mark_near(600.0)
    assert mark is not None
    assert mark.cs == 60
    assert capture.mark_near(100.0) is None


def test_finalize_builds_full_row():
    capture = GameCapture()
    feed_me(capture, 595.0, 7, 60, 3400, opponent_gold=3200)
    feed_me(capture, 890.0, 9, 90, 5200, opponent_gold=4200)
    feed_me(capture, 1200.0, 11, 130, 7000, k=5, d=1, a=3, opponent_gold=6000)
    row = capture.finalize("NA1_X", "local:Me#1103", match_date=1000)

    assert row["match_id"] == "NA1_X"
    assert row["champion_name"] == "Jhin"
    assert row["level_at_10"] == 7
    assert row["cs_at_10"] == 60
    assert row["gold_at_10"] == 3400
    assert row["gold_diff_at_15"] == 1000
    assert row["kills"] == 5 and row["deaths"] == 1 and row["assists"] == 3
    assert row["cs_total_placeholder"] if False else row["lane_minions_killed"] == 130
    assert row["game_cs_per_minute"] == pytest.approx(130 / 20)
    assert row["win"] is None
    assert row["vision_score"] is None
    assert row["xp_at_10"] is None
    assert row["kill_participation"] == pytest.approx((5 + 3) / 7)


def test_gold_diff_none_without_lane_opponent():
    capture = GameCapture()
    me = make_player("Me#1103", "Jhin", "ORDER", "INVALID", 7, 60, 3400)
    capture.on_poll(900.0, me, [me])
    row = capture.finalize("NA1_X", "local:Me#1103", match_date=1000)
    assert row["gold_diff_at_15"] is None


def test_finalize_without_data_raises():
    with pytest.raises(ValueError):
        GameCapture().finalize("NA1_X", "local:Me#1103", match_date=1000)


def test_on_poll_returns_mark_only_for_new_bucket():
    capture = GameCapture()
    assert capture.session_key is None
    first = feed_me(capture, 100.0, 4, 30, 2000)
    session_key = capture.session_key
    assert first is not None
    assert first.bucket == 3
    assert first.cs == 30
    assert session_key is not None
    assert feed_me(capture, 110.0, 4, 35, 2100) is None
    assert capture.marks[-1].cs == 35
    second = feed_me(capture, 131.0, 5, 40, 2300)
    assert second is not None
    assert second.bucket == 4
    assert capture.session_key == session_key


def test_live_capture_without_gold_stores_gold_as_missing_not_zero():
    capture = GameCapture()
    feed_me(capture, 595.0, 7, 60, 0)
    feed_me(capture, 890.0, 9, 90, 0, opponent_gold=0)
    feed_me(capture, 1200.0, 11, 130, 0)
    row = capture.finalize("NA1_X", "local:Me#1103", match_date=1000)

    assert all(mark.gold is None for mark in capture.marks)
    assert row["gold_earned"] is None
    assert row["gold_at_10"] is None
    assert row["gold_diff_at_15"] is None


def test_live_row_without_gold_raises_no_gold_rules(tmp_path):
    import storage.db as db
    from features.feature_builder import build_features
    from rules.rules_engine import evaluate_rules

    capture = GameCapture()
    feed_me(capture, 595.0, 7, 60, 0)
    feed_me(capture, 1200.0, 11, 130, 0)
    row = capture.finalize(None, "local:Me#1103", match_date=1000)
    row["match_id"] = "LIVE_1000"
    db.open_connection(str(tmp_path / "live.db"))
    db.init_db()
    db.insert_match(row)
    build_features("LIVE_1000", "local:Me#1103")
    feature_names = {
        f["feature_name"] for f in db.get_features("LIVE_1000", "local:Me#1103")
    }
    rule_names = {r.rule_name for r in evaluate_rules("LIVE_1000", "local:Me#1103")}
    db.close_connection()

    assert (
        not {"gold_per_min", "gold_total", "gold_at_10", "gold_diff_at_15"}
        & feature_names
    )
    assert not any("Gold" in name for name in rule_names)
