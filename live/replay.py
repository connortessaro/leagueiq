from dataclasses import dataclass

from live.capture import CaptureMark, GameCapture
from live.live_coach import find_me
from live.snapshot import parse_active_player_name, parse_events
import storage.db as db


@dataclass
class ReplayedCapture:
    capture: GameCapture
    new_marks: list[CaptureMark]


def replay_capture(session_key: int, riot_id: str) -> ReplayedCapture:
    capture = GameCapture()
    capture.session_key = session_key
    new_marks = []
    for snapshot in db.get_raw_live_snapshots(session_key):
        game_data = snapshot["payload"]
        playerlist = game_data.get("allPlayers") or []
        active_name = parse_active_player_name(
            (game_data.get("activePlayer") or {}).get("riotId")
        )
        me = find_me(playerlist, riot_id, active_name)
        if me is None:
            continue
        game_time = (game_data.get("gameData") or {}).get("gameTime", 0)
        new_mark = capture.on_poll(game_time, me, playerlist)
        if new_mark is not None:
            new_marks.append(new_mark)
    raw_events = {"Events": db.get_raw_live_events(session_key)}
    for event in parse_events(raw_events):
        if event.name == "GameEnd":
            capture.on_game_end(event.details.get("Result"))
    return ReplayedCapture(capture=capture, new_marks=new_marks)
