import storage.db as db
from features.rebuild import rebuild_match
from ingest.champion_names import riot_champion_key

SAME_GAME_WINDOW_MS = 5 * 60 * 1000


def same_player(live_match: dict, riot_match: dict) -> bool:
    live_name = (live_match["riot_id"], live_match["tag_line"])
    riot_name = (riot_match["riot_id"], riot_match["tag_line"])
    if None in live_name or None in riot_name:
        return False
    return [part.lower() for part in live_name] == [part.lower() for part in riot_name]


def is_same_game(live_match: dict, riot_match: dict) -> bool:
    live_ended_ms = live_match["match_date"]
    riot_started_ms = riot_match["match_date"]
    riot_duration_seconds = riot_match["game_duration"]
    if None in (live_ended_ms, riot_started_ms, riot_duration_seconds):
        return False
    same_champion = riot_champion_key(live_match["champion_name"] or "") == riot_champion_key(
        riot_match["champion_name"] or ""
    )
    riot_ended_ms = riot_started_ms + riot_duration_seconds * 1000
    ended_together = abs(live_ended_ms - riot_ended_ms) <= SAME_GAME_WINDOW_MS
    return same_player(live_match, riot_match) and same_champion and ended_together


def merge_live_duplicates() -> list[tuple[str, str]]:
    riot_matches = db.get_riot_matches()
    merged = []
    for live_match in db.get_live_matches():
        for riot_match in riot_matches:
            if is_same_game(live_match, riot_match):
                db.merge_live_match_into(live_match["match_id"], riot_match["match_id"])
                rebuild_match(riot_match["match_id"], riot_match["puuid"])
                merged.append((live_match["match_id"], riot_match["match_id"]))
                break
    return merged
