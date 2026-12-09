import storage.db as db


def get_participant_id(match: dict, puuid: str) -> str | None:
    participants = match["info"]["participants"]

    for p in participants:
        if p["puuid"] == puuid:
            return str(p["participantId"])
    return None


def get_team_id(match: dict, puuid: str) -> int | None:
    for p in match["info"]["participants"]:
        if p["puuid"] == puuid:
            return p["teamId"]
    return None


MONSTER_EVENT_TYPES = {
    "DRAGON": ("DRAGON_PARTICIPATION", "MISSED_DRAGON"),
    "RIFTHERALD": ("RIFT_HERALD_PARTICIPATION", "MISSED_RIFT_HERALD"),
    "BARON_NASHOR": ("BARON_PARTICIPATION", "MISSED_BARON"),
}
STRUCTURE_EVENT_TYPES = ("STRUCTURE_PARTICIPATION", "MISSED_STRUCTURE")


def took_part(event: dict, participant_id: int) -> bool:
    return event["killerId"] == participant_id or participant_id in event.get(
        "assistingParticipantIds", []
    )


def objective_event_type(event: dict, participant_id: int, team_id: int) -> str | None:
    if event["type"] == "BUILDING_KILL":
        participated_type, missed_type = STRUCTURE_EVENT_TYPES
        team_took_it = event["teamId"] != team_id
    elif (
        event["type"] == "ELITE_MONSTER_KILL"
        and event["monsterType"] in MONSTER_EVENT_TYPES
    ):
        participated_type, missed_type = MONSTER_EVENT_TYPES[event["monsterType"]]
        team_took_it = event["killerTeamId"] == team_id
    else:
        return None
    if took_part(event, participant_id):
        return participated_type
    if team_took_it:
        return missed_type
    return None


def format_match_events(
    timeline: dict, participant_id: int, team_id: int, puuid: str
) -> list[dict]:

    events_list = []
    for frame in timeline["info"]["frames"]:
        events = frame["events"]
        for event in events:
            event_type = None
            if event["type"] == "CHAMPION_KILL":
                if event["timestamp"] < 600000 and event["victimId"] == participant_id:
                    event_type = "EARLY_DEATH"
            else:
                event_type = objective_event_type(event, participant_id, team_id)

            if event_type is None:
                continue
            events_list.append(
                {
                    "match_id": timeline["metadata"]["matchId"],
                    "timestamp": event["timestamp"],
                    "event_type": event_type,
                    "participant_id": participant_id,
                    "puuid": puuid,
                }
            )
    return events_list


def extract_timeline_checkpoints(
    timeline: dict, match: dict, puuid: str
) -> dict | None:
    participant_id = get_participant_id(match, puuid)
    ten_min_frame = None
    fifteen_min_frame = None
    user = None
    opp_fifteen_min_frame = None

    for p in match["info"]["participants"]:
        if p["puuid"] == puuid:
            user = p
            break
    if user is None:
        return None

    user_position = user["teamPosition"]
    user_teamId = user["teamId"]

    opponent = None

    for p in match["info"]["participants"]:
        if p["teamId"] != user_teamId and p["teamPosition"] == user_position:
            opponent = p
            break

    opponent_participant_id = (
        str(opponent["participantId"]) if opponent is not None else None
    )

    for frame in timeline["info"]["frames"]:
        timestamp = frame["timestamp"]
        participant_frames = frame["participantFrames"]
        if timestamp >= 590000 and timestamp <= 610000:
            ten_min_frame = participant_frames[participant_id]

        if timestamp >= 890000 and timestamp <= 910000:
            fifteen_min_frame = participant_frames[participant_id]
            if opponent_participant_id is not None:
                opp_fifteen_min_frame = participant_frames[opponent_participant_id]

    if ten_min_frame is None or fifteen_min_frame is None:
        return None
    if opponent_participant_id is not None and opp_fifteen_min_frame is None:
        return None

    cs_at_10 = ten_min_frame["minionsKilled"] + ten_min_frame["jungleMinionsKilled"]
    gold_at_10 = ten_min_frame["totalGold"]
    xp_at_10 = ten_min_frame["xp"]
    level_at_10 = ten_min_frame.get("level")
    gold_at_15 = fifteen_min_frame["totalGold"]

    gold_diff_at_15 = None
    if opp_fifteen_min_frame is not None:
        gold_diff_at_15 = gold_at_15 - opp_fifteen_min_frame["totalGold"]

    checkpoints = {
        "cs_at_10": cs_at_10,
        "gold_at_10": gold_at_10,
        "xp_at_10": xp_at_10,
        "level_at_10": level_at_10,
        "gold_diff_at_15": gold_diff_at_15,
    }
    return checkpoints


def new_matches(fetched_match_ids: list[str], puuid: str) -> list[str]:
    stored_matches = db.get_existing_match_ids(puuid)
    new_match_ids = [
        match_id for match_id in fetched_match_ids if match_id not in stored_matches
    ]

    return new_match_ids


def format_match(match: dict, puuid: str) -> dict:
    player = None
    team = None
    participants = match["info"]["participants"]
    for p in participants:
        if p["puuid"] == puuid:
            player = p
            for t in match["info"]["teams"]:
                if t["teamId"] == player["teamId"]:
                    team = t
                    break
            break
    match_id = match["metadata"]["matchId"]
    if player is None:
        raise ValueError(f"match {match_id} has no participant with this puuid")
    if team is None:
        raise ValueError(f"match {match_id} has no team {player['teamId']}")

    jungle_cs = (
        player["totalAllyJungleMinionsKilled"] + player["totalEnemyJungleMinionsKilled"]
    )

    formatted_match = {
        "match_id": match_id,
        "puuid": puuid,
        "match_date": match["info"]["gameCreation"],
        "game_duration": match["info"]["gameDuration"],
        "champion_name": player["championName"],
        "assists": player["assists"],
        "deaths": player["deaths"],
        "gold_earned": player["goldEarned"],
        "kills": player["kills"],
        "vision_score": player["visionScore"],
        "role": player["role"],
        "lane_minions_killed": player["totalMinionsKilled"],
        "jungle_minions_killed": jungle_cs,
        "kill_participation": player["challenges"]["killParticipation"],
        "game_cs_per_minute": round(
            (player["totalMinionsKilled"] + jungle_cs)
            / (match["info"]["gameDuration"] / 60),
            2,
        ),
        "total_damage_dealt_to_champions": player["totalDamageDealtToChampions"],
        "win": team["win"],
    }
    return formatted_match


MINUTE_MS = 60_000


def format_participants(match: dict) -> list[dict]:
    match_id = match["metadata"]["matchId"]
    return [
        {
            "match_id": match_id,
            "participant_id": p["participantId"],
            "puuid": p["puuid"],
            "team_id": p["teamId"],
            "champion_name": p["championName"],
            "team_position": p["teamPosition"],
        }
        for p in match["info"]["participants"]
    ]


def format_participant_frames(timeline: dict) -> list[dict]:
    match_id = timeline["metadata"]["matchId"]
    rows = []
    minutes_seen = set()
    for frame in timeline["info"]["frames"]:
        minute = round(frame["timestamp"] / MINUTE_MS)
        if minute in minutes_seen:
            continue
        minutes_seen.add(minute)
        for participant_id, participant_frame in frame["participantFrames"].items():
            position = participant_frame["position"]
            stats = participant_frame.get("championStats", {})
            rows.append(
                {
                    "match_id": match_id,
                    "minute": minute,
                    "participant_id": int(participant_id),
                    "x": position["x"],
                    "y": position["y"],
                    "current_gold": participant_frame.get("currentGold"),
                    "level": participant_frame.get("level"),
                    "health": stats.get("health"),
                    "health_max": stats.get("healthMax"),
                    "move_speed": stats.get("movementSpeed"),
                    "jungle_cs": participant_frame.get("jungleMinionsKilled"),
                }
            )
    return rows


def timeline_events(timeline: dict, event_type: str) -> list[dict]:
    return [
        event
        for frame in timeline["info"]["frames"]
        for event in frame["events"]
        if event["type"] == event_type
    ]


def format_ward_events(timeline: dict) -> list[dict]:
    match_id = timeline["metadata"]["matchId"]
    return [
        {
            "match_id": match_id,
            "timestamp": event["timestamp"],
            "participant_id": event["creatorId"],
            "ward_type": event.get("wardType"),
        }
        for event in timeline_events(timeline, "WARD_PLACED")
    ]


def format_item_purchases(timeline: dict) -> list[dict]:
    match_id = timeline["metadata"]["matchId"]
    purchases = []
    for frame in timeline["info"]["frames"]:
        for event in frame["events"]:
            if event["type"] == "ITEM_PURCHASED":
                purchases.append(
                    {
                        "match_id": match_id,
                        "timestamp": event["timestamp"],
                        "participant_id": event["participantId"],
                        "item_id": event["itemId"],
                    }
                )
            elif event["type"] == "ITEM_UNDO" and event["beforeId"] != 0:
                remove_latest_purchase(
                    purchases, event["participantId"], event["beforeId"]
                )
    return purchases


def remove_latest_purchase(
    purchases: list[dict], participant_id: int, item_id: int
) -> None:
    for index in reversed(range(len(purchases))):
        purchase = purchases[index]
        if (
            purchase["participant_id"] == participant_id
            and purchase["item_id"] == item_id
        ):
            del purchases[index]
            return


def format_towers_destroyed(timeline: dict) -> list[dict]:
    match_id = timeline["metadata"]["matchId"]
    return [
        {
            "match_id": match_id,
            "timestamp": event["timestamp"],
            "team_id": event["teamId"],
            "lane": event["laneType"],
            "tower_type": event["towerType"],
            "x": event["position"]["x"],
            "y": event["position"]["y"],
        }
        for event in timeline_events(timeline, "BUILDING_KILL")
        if event.get("buildingType") == "TOWER_BUILDING"
    ]


def format_champion_kills(timeline: dict) -> list[dict]:
    match_id = timeline["metadata"]["matchId"]
    return [
        {
            "match_id": match_id,
            "timestamp": event["timestamp"],
            "killer_id": event["killerId"],
            "victim_id": event["victimId"],
            "assisting_ids": event.get("assistingParticipantIds", []),
            "x": event["position"]["x"],
            "y": event["position"]["y"],
        }
        for event in timeline_events(timeline, "CHAMPION_KILL")
    ]
