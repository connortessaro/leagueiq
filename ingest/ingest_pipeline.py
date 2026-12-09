from ingest.riot_client import (
    RiotError,
    RiotKeyRejected,
    RiotNotFound,
    fetch_puuid,
    fetch_match_ids,
    fetch_match,
    fetch_match_timeline,
)
from ingest.formatters import (
    format_match,
    extract_timeline_checkpoints,
    get_participant_id,
    get_team_id,
    format_match_events,
    format_champion_kills,
    format_item_purchases,
    format_participant_frames,
    format_towers_destroyed,
    format_ward_events,
    format_participants,
    new_matches,
)
from ingest.champion_names import riot_champion_key
from ingest.live_duplicates import merge_live_duplicates
import storage.db as db

MIN_GAME_SECONDS = 15 * 60
RIOT_GAME_END_SLACK_MS = 10 * 60 * 1000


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

    if game_duration_sec < MIN_GAME_SECONDS:
        return False

    timeline = fetch_match_timeline(match_id)

    match_rows = format_match_rows(match, timeline, puuid)
    if match_rows is None:
        return False
    formatted_match, events = match_rows

    with db.transaction():
        db.insert_match(formatted_match)
        store_timeline(match, timeline)
        for event in events:
            db.insert_event(event)

    merge_live_duplicates()
    return True


def format_match_rows(
    match: dict, timeline: dict, puuid: str
) -> tuple[dict, list[dict]] | None:
    formatted_match = format_match(match, puuid)

    checkpoints = extract_timeline_checkpoints(timeline, match, puuid)
    if checkpoints is not None:
        formatted_match.update(checkpoints)

    participant_id = get_participant_id(match, puuid)
    team_id = get_team_id(match, puuid)
    if participant_id is None or team_id is None:
        return None

    events = format_match_events(timeline, int(participant_id), team_id, puuid)
    return formatted_match, events


def store_raw_riot_payloads(match_id: str, match: dict, timeline: dict) -> None:
    with db.transaction():
        db.insert_raw_riot_payload(match_id, "match", match)
        db.insert_raw_riot_payload(match_id, "timeline", timeline)


def format_timeline_rows(match: dict, timeline: dict) -> dict[str, list[dict]]:
    return {
        "participants": format_participants(match),
        "frames": format_participant_frames(timeline),
        "kills": format_champion_kills(timeline),
        "wards": format_ward_events(timeline),
        "purchases": format_item_purchases(timeline),
        "towers_destroyed": format_towers_destroyed(timeline),
    }


def store_timeline(match: dict, timeline: dict) -> dict:
    match_id = match["metadata"]["matchId"]
    timeline_rows = format_timeline_rows(match, timeline)
    with db.transaction():
        store_raw_riot_payloads(match_id, match, timeline)
        db.replace_timeline(match_id, timeline_rows)
    return {
        "frames": len(timeline_rows["frames"]),
        "kills": len(timeline_rows["kills"]),
    }


def backfill_timelines() -> list[dict]:
    stored = []
    for row in db.get_riot_matches():
        match_id = row["match_id"]
        if db.has_timeline(match_id):
            continue
        counts = store_timeline(fetch_match(match_id), fetch_match_timeline(match_id))
        stored.append({"match_id": match_id, **counts})
    return stored


def backfill_raw_riot_payloads() -> list[dict]:
    results = []
    for match_id in db.get_riot_match_ids_without_raw_payloads():
        try:
            match = fetch_match(match_id)
            timeline = fetch_match_timeline(match_id)
        except RiotKeyRejected:
            raise
        except RiotError as error:
            results.append(
                {"match_id": match_id, "stored": False, "reason": str(error)}
            )
            continue
        store_raw_riot_payloads(match_id, match, timeline)
        results.append({"match_id": match_id, "stored": True, "reason": None})
    return results


def is_the_captured_game(
    match: dict,
    riot_puuid: str,
    champion_name: str,
    capture_started_ms: int,
    capture_ended_ms: int,
) -> bool:
    info = match["info"]
    game_end_ms = info.get("gameEndTimestamp", 0)
    latest_game_end_ms = capture_ended_ms + RIOT_GAME_END_SLACK_MS
    if not capture_started_ms <= game_end_ms <= latest_game_end_ms:
        return False
    captured_champion = riot_champion_key(champion_name)
    return any(
        participant["puuid"] == riot_puuid
        and riot_champion_key(participant["championName"]) == captured_champion
        for participant in info["participants"]
    )


def find_finished_riot_match(
    riot_puuid: str, champion_name: str, capture_started_ms: int, capture_ended_ms: int
) -> str | None:
    candidate_ids = new_matches(fetch_match_ids(riot_puuid, 3), riot_puuid)
    try:
        for match_id in candidate_ids:
            match = fetch_match(match_id)
            if not is_the_captured_game(
                match, riot_puuid, champion_name, capture_started_ms, capture_ended_ms
            ):
                continue
            stored = ingest_single_match(match_id, riot_puuid, ranked_only=False)
            return match_id if stored else None
    except RiotNotFound:
        return None
    return None


def import_history(puuid: str, count: int) -> list[dict]:
    results = []
    for match_id in new_matches(fetch_match_ids(puuid, count), puuid):
        stored = ingest_single_match(match_id, puuid)
        results.append({"match_id": match_id, "stored": stored})
    return results
