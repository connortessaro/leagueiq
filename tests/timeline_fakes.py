import storage.db as db

ME = 1
ALLY = 2
ENEMY = 3
SECOND_ENEMY = 4
BOT_LANE = (13516, 4605)
FAR_AWAY = (1000, 13000)
MINUTE_MS = 60_000


def death_alone(minute):
    return {"timestamp": minute * MINUTE_MS, "killer_id": ENEMY, "assisting_ids": []}


def death_outnumbered(minute):
    return {
        "timestamp": minute * MINUTE_MS,
        "killer_id": ENEMY,
        "assisting_ids": [SECOND_ENEMY],
    }


def purchase(participant_id, seconds, item_id):
    return {
        "participant_id": participant_id,
        "timestamp": seconds * 1000,
        "item_id": item_id,
    }


def store_timeline(
    match_id, puuid, my_deaths, last_minute=20, ally_near_minutes=(), purchases=()
):
    participants = [
        (ME, puuid, 200, "Jhin", "BOTTOM"),
        (ALLY, "ally-puuid", 200, "Zyra", "UTILITY"),
        (ENEMY, "enemy-puuid", 100, "Diana", "JUNGLE"),
        (SECOND_ENEMY, "second-enemy-puuid", 100, "Ezreal", "BOTTOM"),
    ]
    frames = []
    for minute in range(last_minute + 1):
        ally_spot = BOT_LANE if minute in ally_near_minutes else FAR_AWAY
        for participant_id, spot in (
            (ME, BOT_LANE),
            (ALLY, ally_spot),
            (ENEMY, FAR_AWAY),
            (SECOND_ENEMY, FAR_AWAY),
        ):
            frames.append(
                {
                    "match_id": match_id,
                    "minute": minute,
                    "participant_id": participant_id,
                    "x": spot[0],
                    "y": spot[1],
                }
            )
    kills = [
        {
            "match_id": match_id,
            "victim_id": ME,
            "x": BOT_LANE[0],
            "y": BOT_LANE[1],
            **death,
        }
        for death in my_deaths
    ] + [
        {
            "match_id": match_id,
            "timestamp": 7 * MINUTE_MS + 1,
            "killer_id": ME,
            "victim_id": ENEMY,
            "assisting_ids": [ALLY],
            "x": BOT_LANE[0],
            "y": BOT_LANE[1],
        }
    ]
    db.replace_timeline(
        match_id,
        {
            "participants": [
                {
                    "match_id": match_id,
                    "participant_id": participant_id,
                    "puuid": player_puuid,
                    "team_id": team_id,
                    "champion_name": champion,
                    "team_position": position,
                }
                for participant_id, player_puuid, team_id, champion, position in participants
            ],
            "frames": frames,
            "kills": kills,
            "purchases": [{"match_id": match_id, **row} for row in purchases],
        },
    )
