import time

from ingest.riot_client import (
    fetch_puuid,
    fetch_match_ids,
    fetch_match,
    fetch_match_timeline,
)
from ingest.formatters import (
    format_match,
    extract_timeline_checkpoints,
    get_participant_id,
    format_match_events,
    new_matches,
)
import storage.db as db


def ingest_account(game_name: str, tag_line: str) -> str:
    puuid = fetch_puuid(game_name, tag_line)
    if not db.account_exists(puuid):
        db.insert_account(puuid, game_name, tag_line)
    return puuid


def ingest_single_match(match_id: str, puuid: str, ranked_only: bool = True) -> bool:
    if db.get_match(match_id, puuid) is not None:
        return True

    match = fetch_match(match_id)

    if ranked_only and match["info"]["queueId"] != 420:
        return False

    game_duration_sec = match["info"].get("gameDuration", 0)

    if game_duration_sec < 15 * 60:
        return False

    formatted_match = format_match(match, puuid)

    timeline = fetch_match_timeline(match_id)

    checkpoints = extract_timeline_checkpoints(timeline, match, puuid)
    if checkpoints is not None:
        formatted_match.update(checkpoints)

    db.insert_match(formatted_match)

    participant_id = get_participant_id(match, puuid)
    if participant_id is None:
        return False

    events = format_match_events(timeline, int(participant_id), puuid)

    for event in events:
        db.insert_event(event)

    return True


def resolve_newest_match_id(puuid: str) -> str | None:
    fetched = fetch_match_ids(puuid, 5)
    new_ids = new_matches(fetched, puuid)
    return new_ids[0] if new_ids else None


def wait_for_match_data(
    match_id: str | None, puuid: str, timeout_seconds: int = 600
) -> str | None:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if match_id is None:
            match_id = resolve_newest_match_id(puuid)
            if match_id is None:
                time.sleep(30)
                continue
        try:
            if ingest_single_match(match_id, puuid, ranked_only=False):
                return match_id
            return None
        except Exception:
            # Riot has not published the match yet; keep waiting.
            time.sleep(30)
    return None


def ingest_matches(puuid: str, count: int) -> list[str]:
    fetched_match_ids = fetch_match_ids(puuid, count)

    # Determine which matches are new
    match_ids_to_ingest = new_matches(fetched_match_ids, puuid)

    for match_id in match_ids_to_ingest:
        ingest_single_match(match_id, puuid)

    return match_ids_to_ingest
