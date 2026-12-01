from ingest.riot_client import (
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


RIOT_CHAMPION_NAMES = {
    "wukong": "monkeyking",
    "nunuwillump": "nunu",
    "renataglasc": "renata",
}


def riot_champion_key(champion_name: str) -> str:
    letters_only = "".join(ch for ch in champion_name.lower() if ch.isalnum())
    return RIOT_CHAMPION_NAMES.get(letters_only, letters_only)


def is_the_captured_game(
    match: dict, riot_puuid: str, champion_name: str, capture_started_ms: int
) -> bool:
    info = match["info"]
    if info.get("gameEndTimestamp", 0) < capture_started_ms:
        return False
    captured_champion = riot_champion_key(champion_name)
    return any(
        participant["puuid"] == riot_puuid
        and riot_champion_key(participant["championName"]) == captured_champion
        for participant in info["participants"]
    )


def find_finished_riot_match(
    riot_puuid: str, champion_name: str, capture_started_ms: int
) -> str | None:
    candidate_ids = new_matches(fetch_match_ids(riot_puuid, 3), riot_puuid)
    try:
        for match_id in candidate_ids:
            match = fetch_match(match_id)
            if not is_the_captured_game(
                match, riot_puuid, champion_name, capture_started_ms
            ):
                continue
            stored = ingest_single_match(match_id, riot_puuid, ranked_only=False)
            return match_id if stored else None
    except RiotNotFound:
        return None
    return None


def ingest_matches(puuid: str, count: int) -> list[str]:
    fetched_match_ids = fetch_match_ids(puuid, count)

    # Determine which matches are new
    match_ids_to_ingest = new_matches(fetched_match_ids, puuid)

    for match_id in match_ids_to_ingest:
        ingest_single_match(match_id, puuid)

    return match_ids_to_ingest
