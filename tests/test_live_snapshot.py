import time

from live.snapshot import (
    EventTracker,
    GameEvent,
    format_recent_events,
    parse_active_player_name,
    parse_events,
)


def make_event(event_id, name, event_time, **details):
    raw = {"EventID": event_id, "EventName": name, "EventTime": event_time}
    raw.update(details)
    return raw


def test_parse_events_reads_fields():
    events = parse_events(
        {"Events": [make_event(1, "DragonKill", 300.0, KillerName="Me#1103")]}
    )
    assert events[0].event_id == 1
    assert events[0].name == "DragonKill"
    assert events[0].time == 300.0
    assert events[0].details["KillerName"] == "Me#1103"


def test_parse_events_tolerates_missing_and_none():
    assert parse_events(None) == []
    assert parse_events({}) == []
    events = parse_events({"Events": [{"EventID": 2}]})
    assert events[0].name == "Unknown"
    assert events[0].time == 0.0
    assert events[0].details == {}


def test_parse_active_player_name():
    assert parse_active_player_name("Me#1103") == "Me#1103"
    assert parse_active_player_name("") is None
    assert parse_active_player_name(None) is None
    assert parse_active_player_name({"riotId": "Me#1103"}) is None


def test_tracker_dedupes_by_event_id():
    tracker = EventTracker()
    events = [GameEvent(1, "ChampionKill", 10.0), GameEvent(2, "DragonKill", 20.0)]
    assert len(tracker.add_new_events(events)) == 2
    assert tracker.add_new_events(events) == []
    assert len(tracker.add_new_events([GameEvent(3, "BaronKill", 30.0)])) == 1


def test_describe_kill_event():
    event = GameEvent(
        1, "ChampionKill", 10.0, {"KillerName": "Me#1103", "VictimName": "Foe#9"}
    )
    assert event.describe() == "10s: Me#1103 killed Foe#9"


def test_describe_objective_event():
    event = GameEvent(2, "DragonKill", 20.0, {"KillerName": "Me#1103"})
    assert "dragon" in event.describe()


def test_format_recent_events_shows_respawn_timer():
    events = [GameEvent(1, "DragonKill", 60.0)]
    lines = format_recent_events(events, game_time=120.0)
    assert "back in ~4 min" in lines


def test_format_recent_events_drops_old_kills_but_keeps_live_timers():
    now = 1_000_000.0
    old_kill = GameEvent(1, "ChampionKill", now - 600)
    old_dragon = GameEvent(2, "DragonKill", now - 600)
    lines = format_recent_events([old_kill, old_dragon], game_time=now).splitlines()
    assert lines == []
