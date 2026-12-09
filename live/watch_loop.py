import os
import subprocess
import threading
import time
from dataclasses import dataclass

import requests
from dotenv import load_dotenv

from coach.loop import process_finished_match
from ingest.ingest_pipeline import (
    MIN_GAME_SECONDS,
    find_finished_riot_match,
    ingest_account,
)
from ingest.riot_client import RiotError, RiotKeyRejected
from live import live_client
from live.capture import GameCapture
from live.live_coach import find_me
from live.monitors import GoalMonitor
from live.snapshot import EventTracker, parse_active_player_name, parse_events
from live.watcher import GameWatcher
import storage.db as db

load_dotenv()

POLL_SECONDS = 5
COACH_MIN_SECONDS = 180
COACH_MAX_CALLS = 4
LOCK_PATH = os.path.join(os.path.expanduser("~"), ".leagueiq-watcher.lock")
RIOT_LOOKUP_GIVE_UP_SECONDS = 15 * 60
RIOT_LOOKUP_RETRY_SECONDS = 30
RIOT_ACCOUNT_RETRY_SECONDS = 60
RIOT_KEY_REJECTED_MESSAGE = (
    "Riot API key rejected. Get a new key at https://developer.riotgames.com/"
)


@dataclass
class PendingRiotLookup:
    riot_puuid: str
    live_row: dict
    capture_started_ms: int
    champion_name: str
    coach_lines: list[str]
    give_up_at: float
    next_try_at: float


@dataclass
class UnstoredGame:
    capture_row: dict
    capture_started_ms: int | None
    coach_lines: list[str]


class WatchLoop:
    def __init__(self, db_path: str, riot_id: str, notify=print, now=time.time):
        self.db_path = db_path
        self.riot_id = riot_id
        self.notify = notify
        self.now = now
        self.riot_puuid: str | None = None
        self.retry_riot_account_at: float | None = None
        self.pending_lookups: list[PendingRiotLookup] = []
        self.unstored_games: list[UnstoredGame] = []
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
        self.connect_riot_account()
        self.resume_unreviewed_games()
        self.notify(f"Watching games for {self.riot_id}. Ctrl+C to stop.")
        try:
            while not self.stop_event.is_set():
                try:
                    self.poll(puuid)
                except Exception as error:
                    self.notify(f"Watcher poll failed, trying again: {error}")
                time.sleep(POLL_SECONDS)
        finally:
            db.close_connection()

    def poll(self, puuid: str) -> None:
        game_data = live_client.get_live_game()
        if game_data is not None and self.watcher.state == "in_game":
            self.store_raw_live_poll(game_data)
            self.track_events()
            self.capture_poll(game_data, puuid)
            self.run_goal_monitor()
        finished = self.watcher.on_poll(game_data)
        if self.watcher.state == "in_game":
            return
        self.retry_riot_account_when_due()
        if finished is not None:
            self.finish_game(finished.match_id, puuid)
        self.store_finished_games()
        self.try_riot_lookups()

    def connect_riot_account(self) -> None:
        self.riot_puuid = None
        if not os.getenv("RIOT_API_KEY"):
            return
        game_name, tag_line = self.riot_id.split("#")
        try:
            self.riot_puuid = ingest_account(game_name, tag_line)
            self.retry_riot_account_at = None
        except RiotKeyRejected:
            self.retry_riot_account_at = None
            self.notify(RIOT_KEY_REJECTED_MESSAGE)
        except Exception as error:
            if self.retry_riot_account_at is None:
                self.notify(
                    "Riot API unavailable, reviewing live capture only. "
                    f"Trying again every minute: {error}"
                )
            self.retry_riot_account_at = self.now() + RIOT_ACCOUNT_RETRY_SECONDS

    def retry_riot_account_when_due(self) -> None:
        if self.retry_riot_account_at is None:
            return
        if self.now() < self.retry_riot_account_at:
            return
        self.connect_riot_account()

    def finish_game(self, match_id: str | None, puuid: str) -> None:
        try:
            capture_row = self.capture.finalize(
                match_id, puuid, match_date=int(self.now() * 1000)
            )
        except ValueError as error:
            self.notify(f"Review failed: {error}")
        else:
            if capture_row["game_duration"] < MIN_GAME_SECONDS:
                self.notify("Game shorter than 15 minutes. Not stored or reviewed.")
            else:
                self.unstored_games.append(
                    UnstoredGame(
                        capture_row=capture_row,
                        capture_started_ms=self.capture.session_key,
                        coach_lines=self.interventions,
                    )
                )
        self.capture = GameCapture()
        self.event_tracker = EventTracker()
        self.monitor = None
        self.last_me = None
        self.coach_calls = 0
        self.interventions = []
        self.early_deaths = 0

    def store_finished_games(self) -> None:
        for game in list(self.unstored_games):
            try:
                live_row = store_live_row(game.capture_row)
            except Exception as error:
                self.notify(f"Could not store the finished game, trying again: {error}")
                continue
            self.unstored_games.remove(game)
            self.wait_for_riot_or_review(
                live_row,
                capture_started_ms=game.capture_started_ms,
                coach_lines=game.coach_lines,
                give_up_at=self.now() + RIOT_LOOKUP_GIVE_UP_SECONDS,
            )

    def resume_unreviewed_games(self) -> None:
        for live_row in db.get_unreviewed_live_matches():
            self.wait_for_riot_or_review(
                live_row,
                capture_started_ms=live_row["match_date"]
                - live_row["game_duration"] * 1000,
                coach_lines=[],
                give_up_at=live_row["match_date"] / 1000 + RIOT_LOOKUP_GIVE_UP_SECONDS,
            )

    def wait_for_riot_or_review(
        self,
        live_row: dict,
        capture_started_ms: int | None,
        coach_lines: list[str],
        give_up_at: float,
    ) -> None:
        champion_name = live_row["champion_name"]
        if (
            self.riot_puuid is None
            or capture_started_ms is None
            or champion_name is None
        ):
            self.review_match(live_row, coach_lines)
            return
        self.pending_lookups.append(
            PendingRiotLookup(
                riot_puuid=self.riot_puuid,
                live_row=live_row,
                capture_started_ms=capture_started_ms,
                champion_name=champion_name,
                coach_lines=coach_lines,
                give_up_at=give_up_at,
                next_try_at=self.now(),
            )
        )
        self.notify("Game finished. Waiting for Riot match data...")

    def try_riot_lookups(self) -> None:
        for lookup in list(self.pending_lookups):
            now = self.now()
            if now < lookup.next_try_at:
                continue
            row_to_review = self.row_ready_for_review(lookup, now)
            if row_to_review is None:
                lookup.next_try_at = now + RIOT_LOOKUP_RETRY_SECONDS
                continue
            self.pending_lookups.remove(lookup)
            live_match_id = lookup.live_row["match_id"]
            if row_to_review["match_id"] != live_match_id:
                db.merge_live_match_into(live_match_id, row_to_review["match_id"])
            self.review_match(row_to_review, lookup.coach_lines)

    def row_ready_for_review(
        self, lookup: PendingRiotLookup, now: float
    ) -> dict | None:
        try:
            riot_match_id = find_finished_riot_match(
                lookup.riot_puuid,
                lookup.champion_name,
                lookup.capture_started_ms,
                lookup.live_row["match_date"],
            )
        except RiotKeyRejected:
            self.notify(RIOT_KEY_REJECTED_MESSAGE)
            self.riot_puuid = None
            return lookup.live_row
        except (RiotError, requests.RequestException):
            riot_match_id = None
        except Exception as error:
            self.notify(f"Riot lookup failed, reviewing live capture: {error}")
            return lookup.live_row
        if riot_match_id is not None:
            riot_row = db.get_match(riot_match_id, lookup.riot_puuid)
            if riot_row is not None:
                return riot_row
        if now >= lookup.give_up_at:
            self.notify("Riot match data never arrived. Reviewing the live capture.")
            return lookup.live_row
        return None

    def review_match(self, match_row: dict, coach_lines: list[str]) -> None:
        try:
            result = process_finished_match(
                match_row, notify=self.notify, coach_lines=coach_lines
            )
            if result is not None:
                self.notify(f"Review: {result['review']}")
        except Exception as error:
            self.notify(f"Review failed: {error}")

    def local_account(self, riot_id: str) -> str:
        puuid = f"local:{riot_id}"
        game_name, tag_line = riot_id.split("#")
        if not db.account_exists(puuid):
            db.insert_account(puuid, game_name, tag_line)
        return puuid

    def store_raw_live_poll(self, game_data: dict) -> None:
        session_key = self.capture.start_session()
        try:
            store_raw_live_data(session_key, game_data)
        except Exception as error:
            self.notify(f"Could not save the raw live game data: {error}")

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
            if event.name == "GameEnd":
                self.capture.on_game_end(event.details.get("Result"))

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
        subprocess.run(
            [
                "osascript",
                "-e",
                "on run argv",
                "-e",
                'display notification (item 1 of argv) with title "LeagueIQ Coach"',
                "-e",
                "end run",
                message,
            ],
            capture_output=True,
        )


def store_raw_live_data(session_key: int, game_data: dict) -> None:
    game_time = (game_data.get("gameData") or {}).get("gameTime", 0)
    snapshot = {key: value for key, value in game_data.items() if key != "events"}
    events = (game_data.get("events") or {}).get("Events") or []
    with db.transaction():
        db.insert_raw_live_snapshot(session_key, int(game_time * 1000), snapshot)
        for event in events:
            db.insert_raw_live_event(session_key, event["EventID"], event)


def store_live_row(capture_row: dict) -> dict:
    live_row = dict(capture_row)
    if live_row["match_id"] is None:
        live_row["match_id"] = f"LIVE_{live_row['match_date']}"
    if db.get_match(live_row["match_id"], live_row["puuid"]) is None:
        db.insert_match(live_row)
    return live_row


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
