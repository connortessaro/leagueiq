"""The watch loop as a plain process, no UI attached.

Polls the live client, persists capture marks and events, coaches on
drift, and runs the review pipeline when a game ends. The loop is the
product; anything that renders it is a viewer.
"""

import os
import subprocess
import threading
import time

from dotenv import load_dotenv

load_dotenv()

from coach.loop import process_finished_match
from live import live_client
from live.capture import GameCapture
from live.live_coach import find_me
from live.monitors import GoalMonitor
from live.snapshot import EventTracker, parse_active_player_name, parse_events
from live.watcher import GameWatcher
import storage.db as db

POLL_SECONDS = 5
COACH_MIN_SECONDS = 180
COACH_MAX_CALLS = 4
LOCK_PATH = os.path.join(os.path.expanduser("~"), ".leagueiq-watcher.lock")


class WatchLoop:
    def __init__(self, db_path: str, riot_id: str, notify=print):
        self.db_path = db_path
        self.riot_id = riot_id
        self.notify = notify
        self.watcher = GameWatcher()
        self.event_tracker = EventTracker()
        self.capture = GameCapture()
        self.monitor = None
        self.last_me: dict | None = None
        self.last_coach_time = 0.0
        self.coach_calls = 0
        self.interventions: list[str] = []
        self.early_deaths = 0
        self.stop_event = threading.Event()

    def run(self) -> None:
        db.open_connection(self.db_path)
        db.init_db()
        puuid = self.local_account(self.riot_id)
        self.notify(f"Watching games for {self.riot_id}. Ctrl+C to stop.")
        try:
            while not self.stop_event.is_set():
                self.poll(puuid)
                time.sleep(POLL_SECONDS)
        finally:
            db.close_connection()

    def poll(self, puuid: str) -> None:
        game_data = live_client.get_live_game()
        in_game = game_data is not None and self.watcher.state == "in_game"
        if in_game:
            self.track_events()
            self.capture_poll(game_data, puuid)
            self.run_goal_monitor()
        finished = self.watcher.on_poll(game_data)
        if finished is not None:
            self.finish_game(finished.match_id, puuid)

    def finish_game(self, match_id: str | None, puuid: str) -> None:
        try:
            match_row = self.capture.finalize(
                match_id, puuid, match_date=int(time.time() * 1000)
            )
            result = process_finished_match(
                match_row, notify=self.notify, coach_lines=self.interventions
            )
            if result is not None:
                self.notify(f"Review: {result['review']}")
        except Exception as error:
            self.notify(f"Review failed: {error}")
        self.capture = GameCapture()
        self.event_tracker = EventTracker()
        self.monitor = None
        self.last_me = None
        self.coach_calls = 0
        self.interventions = []
        self.early_deaths = 0

    def local_account(self, riot_id: str) -> str:
        puuid = f"local:{riot_id}"
        game_name, tag_line = riot_id.split("#")
        if not db.account_exists(puuid):
            db.insert_account(puuid, game_name, tag_line)
        return puuid

    def capture_poll(self, game_data: dict | None, puuid: str) -> None:
        if game_data is None:
            return
        playerlist = live_client.get_playerlist()
        if not playerlist:
            return
        active_name = parse_active_player_name(live_client.get_active_player_name())
        me = find_me(playerlist, self.riot_id, active_name)
        if me is None:
            return
        game_time = (game_data.get("gameData") or {}).get("gameTime", 0)
        new_mark = self.capture.on_poll(game_time, me, playerlist)
        if new_mark is not None:
            session_key = self.capture.session_key
            if session_key is not None:
                db.insert_capture_mark(puuid, session_key, new_mark.to_record())
        self.last_me = me
        self.early_deaths = int((me.get("scores") or {}).get("deaths") or 0)

    def track_events(self) -> None:
        new_events = self.event_tracker.add_new_events(
            parse_events(live_client.get_event_data())
        )
        for event in new_events:
            self.notify(event.describe())

    def run_goal_monitor(self) -> None:
        open_item = db.get_open_focus_item()
        rule_name = open_item["rule_name"] if open_item is not None else None
        if self.monitor is None or self.monitor.rule_name != (rule_name or ""):
            self.monitor = GoalMonitor(rule_name or "") if rule_name else None
        if self.monitor is None or self.capture.last is None:
            return
        mark = self.capture.last
        line = self.monitor.check(
            mark.game_time, self.last_me or {}, self.capture.marks, self.early_deaths
        )
        if line is None:
            return
        now = time.time()
        if (
            now - self.last_coach_time < COACH_MIN_SECONDS
            or self.coach_calls >= COACH_MAX_CALLS
        ):
            return
        self.last_coach_time = now
        self.coach_calls += 1
        self.interventions.append(line)
        self.send_coach_notification(line)

    def send_coach_notification(self, message: str) -> None:
        self.notify(f"COACH: {message}")
        script = (
            f'display notification "{message}" with title "LeagueIQ Coach"'
        )
        subprocess.run(["osascript", "-e", script], capture_output=True)


_lock_handle = None


def acquire_lock() -> int | None:
    import fcntl

    global _lock_handle

    handle = open(LOCK_PATH, "w")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        handle.write(str(os.getpid()))
        handle.flush()
        _lock_handle = handle
        return handle.fileno()
    except OSError:
        handle.close()
        return None


def run_headless() -> None:
    if acquire_lock() is None:
        print("Another watcher is already running.")
        return
    riot_id = os.getenv("RIOT_ID", "")
    if "#" not in riot_id:
        print("Set RIOT_ID in .env (format Name#Tagline).")
        return
    db_path = os.path.join(os.path.dirname(__file__), "..", "match_autopsy.db")
    WatchLoop(db_path, riot_id).run()
