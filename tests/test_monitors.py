from live.monitors import GoalMonitor


def make_me(level, cs, items=None):
    return {"level": level, "scores": {"creepScore": cs}, "items": items or []}


def family_key(rule_name):
    family = GoalMonitor(rule_name).family
    assert family is not None
    return family.key


def test_monitor_picks_family_by_exact_rule_name():
    assert family_key("Poor Vision Control") == "vision"
    assert family_key("Poor Early CS") == "cs"
    assert family_key("Early Death") == "deaths"
    assert family_key("Poor Early Levels") == "levels"


def test_unknown_rule_has_no_family_and_stays_silent():
    monitor = GoalMonitor("Poor Kill Participation")
    assert monitor.family is None
    assert monitor.check(600.0, make_me(1, 0), [], 5) is None


def test_level_monitor_stays_silent_on_track():
    monitor = GoalMonitor("Poor Early Levels")
    assert monitor.check(240.0, make_me(4, 20), [], 0) is None
    assert monitor.check(600.0, make_me(7, 55), [], 0) is None


def test_level_monitor_fires_when_behind():
    monitor = GoalMonitor("Poor Early Levels")
    line = monitor.check(600.0, make_me(5, 55), [], 0)
    assert line is not None
    assert "level 5 at 10 min" in line
    assert "Drill check" in line


def test_cs_monitor_fires_under_pace():
    monitor = GoalMonitor("Poor Early CS")
    line = monitor.check(600.0, make_me(7, 35), [], 0)
    assert line is not None
    assert "35 CS at 10 min" in line


def test_cs_monitor_silent_on_track():
    monitor = GoalMonitor("Poor Early CS")
    assert monitor.check(600.0, make_me(7, 65), [], 0) is None


def test_vision_monitor_checks_control_ward_after_8min():
    monitor = GoalMonitor("Poor Vision Control")
    assert monitor.check(400.0, make_me(6, 40), [], 0) is None
    line = monitor.check(500.0, make_me(6, 40), [], 0)
    assert line is not None and "control ward" in line.lower()
    silent = monitor.check(
        500.0, make_me(6, 40, items=[{"itemID": 2055, "count": 1}]), [], 0
    )
    assert silent is None


def test_deaths_monitor_needs_two_early_deaths():
    monitor = GoalMonitor("Early Death")
    assert monitor.check(500.0, make_me(6, 40), [], 1) is None
    line = monitor.check(500.0, make_me(6, 40), [], 2)
    assert line is not None
    assert monitor.check(700.0, make_me(7, 50), [], 2) is None


def make_me_with_deaths(deaths):
    return {"level": 12, "scores": {"creepScore": 100, "deaths": deaths}, "items": []}


def test_total_deaths_monitor_belongs_to_the_total_deaths_family():
    for rule_name in ("Many Deaths", "Too Many Deaths"):
        family = GoalMonitor(rule_name).family
        assert family is not None
        assert family.key == "total_deaths"


def test_total_deaths_monitor_stays_silent_before_10_min():
    monitor = GoalMonitor("Many Deaths")
    assert monitor.check(500.0, make_me_with_deaths(4), [], 4) is None


def test_total_deaths_monitor_stays_silent_when_pace_is_under_the_limit():
    monitor = GoalMonitor("Many Deaths")
    assert monitor.check(1200.0, make_me_with_deaths(4), [], 4) is None


def test_total_deaths_monitor_fires_at_the_limit():
    monitor = GoalMonitor("Many Deaths")
    assert monitor.check(1200.0, make_me_with_deaths(5), [], 5) is not None


def test_total_deaths_monitor_fires_late_in_a_long_game():
    monitor = GoalMonitor("Many Deaths")
    assert monitor.check(2250.0, make_me_with_deaths(11), [], 11) is not None


def test_total_deaths_monitor_reads_missing_scores_as_no_deaths():
    monitor = GoalMonitor("Many Deaths")
    assert monitor.check(1200.0, {"level": 9}, [], 0) is None


def test_cs_monitor_names_the_latest_mark_reached():
    monitor = GoalMonitor("Poor Early CS")
    line = monitor.check(1200.0, make_me(11, 60), [], 0)
    assert line is not None
    assert "under 130 at 20" in line


def test_cs_monitor_names_an_earlier_mark_when_only_that_one_is_reached():
    monitor = GoalMonitor("Poor Early CS")
    line = monitor.check(900.0, make_me(9, 60), [], 0)
    assert line is not None
    assert "under 95 at 15" in line


def test_level_monitor_names_the_latest_target_reached():
    monitor = GoalMonitor("Poor Early Levels")
    line = monitor.check(1200.0, make_me(7, 130), [], 0)
    assert line is not None
    assert "target 11" in line


def test_level_monitor_names_an_earlier_target_when_only_that_one_is_reached():
    monitor = GoalMonitor("Poor Early Levels")
    line = monitor.check(900.0, make_me(7, 95), [], 0)
    assert line is not None
    assert "target 9" in line
