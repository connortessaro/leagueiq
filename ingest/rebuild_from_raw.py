from dataclasses import dataclass
from typing import Literal

import storage.db as db
from features.rebuild import rebuild_all_matches
from ingest.ingest_pipeline import format_match_rows, format_timeline_rows
from live.replay import replay_capture

Outcome = Literal["rebuilt", "skipped", "failed"]


@dataclass
class StepResult:
    step: str
    name: str
    outcome: Outcome
    detail: str


class CannotRebuild(Exception):
    pass


def rebuild_from_raw() -> list[StepResult]:
    results = []
    for match_id in db.get_raw_riot_match_ids():
        results.append(
            run_step("riot game", match_id, lambda: rebuild_riot_game(match_id))
        )
    for session_key in db.get_raw_live_session_keys():
        results.append(
            run_step(
                "live game", str(session_key), lambda: replay_live_game(session_key)
            )
        )
    rebuilt, failed = rebuild_all_matches()
    for match_id, feature_count, rule_count in rebuilt:
        results.append(
            StepResult(
                "features",
                match_id,
                "rebuilt",
                f"{feature_count} features, {rule_count} rules",
            )
        )
    for match_id, error in failed:
        results.append(
            StepResult("features", match_id, "failed", f"kept old features ({error})")
        )
    return results


def run_step(step: str, name: str, rebuild) -> StepResult:
    try:
        detail = rebuild()
    except CannotRebuild as reason:
        return StepResult(step, name, "skipped", str(reason))
    except Exception as error:
        return StepResult(step, name, "failed", f"kept old rows ({error!r})")
    return StepResult(step, name, "rebuilt", detail)


def rebuild_riot_game(match_id: str) -> str:
    match = db.get_raw_riot_payload(match_id, "match")
    timeline = db.get_raw_riot_payload(match_id, "timeline")
    if match is None or timeline is None:
        raise CannotRebuild("the raw match or timeline is missing")
    stored_puuids = [
        player["puuid"]
        for player in match["info"]["participants"]
        if db.get_match(match_id, player["puuid"]) is not None
    ]
    if not stored_puuids:
        raise CannotRebuild("no stored player of this game is in the raw match")
    rows_by_player = [
        rows
        for rows in (
            format_match_rows(match, timeline, puuid) for puuid in stored_puuids
        )
        if rows is not None
    ]
    timeline_rows = format_timeline_rows(match, timeline)
    with db.transaction():
        for formatted_match, events in rows_by_player:
            db.update_match(formatted_match)
            db.replace_events(match_id, formatted_match["puuid"], events)
        db.replace_timeline(match_id, timeline_rows)
    event_count = sum(len(events) for _, events in rows_by_player)
    return f"{event_count} events, {len(timeline_rows['frames'])} timeline frames"


def replay_live_game(session_key: int) -> str:
    puuids = db.get_capture_mark_puuids(session_key)
    if len(puuids) != 1:
        raise CannotRebuild(
            f"expected the capture marks of one player, found {len(puuids)}"
        )
    puuid = puuids[0]
    riot_id = db.get_riot_id(puuid)
    if riot_id is None:
        raise CannotRebuild("no account row names the player")
    replayed = replay_capture(session_key, riot_id)
    with db.transaction():
        for mark in replayed.new_marks:
            db.insert_capture_mark(puuid, session_key, mark.to_record())
    return f"{len(replayed.new_marks)} capture marks"
