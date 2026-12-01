import storage.db as db
from ingest.champion_names import riot_champion_key

SAME_GAME_WINDOW_MS = 5 * 60 * 1000


def is_same_game(live_match: dict, riot_match: dict) -> bool:
    same_champion = riot_champion_key(live_match["champion_name"] or "") == riot_champion_key(
        riot_match["champion_name"] or ""
    )
    riot_ended_ms = riot_match["match_date"] + riot_match["game_duration"] * 1000
    ended_together = abs(live_match["match_date"] - riot_ended_ms) <= SAME_GAME_WINDOW_MS
    return same_champion and ended_together


def merge_live_duplicates() -> list[tuple[str, str]]:
    riot_matches = db.get_riot_matches()
    merged = []
    for live_match in db.get_live_matches():
        for riot_match in riot_matches:
            if is_same_game(live_match, riot_match):
                db.merge_live_match_into(live_match["match_id"], riot_match["match_id"])
                merged.append((live_match["match_id"], riot_match["match_id"]))
                break
    return merged
