import live.watch_loop as watch_loop_module
from live.watcher import DEAD_POLL_LIMIT

ME = "Me#1103"
GAME_SECONDS = 1800
STEP_SECONDS = 5
SECONDS_PER_LEVEL = 105
RESPAWN_SECONDS = 20
MINIONS_ARRIVE_SECONDS = 90

PLAYERS = [
    (ME, "Jhin", "ORDER", "BOTTOM"),
    ("Ally Top#NA1", "Garen", "ORDER", "TOP"),
    ("Ally Jungle#NA1", "Vi", "ORDER", "JUNGLE"),
    ("Ally Mid#NA1", "Ahri", "ORDER", "MIDDLE"),
    ("Ally Support#NA1", "Thresh", "ORDER", "UTILITY"),
    ("Foe Top#EUW", "Darius", "CHAOS", "TOP"),
    ("Foe Jungle#EUW", "Lee Sin", "CHAOS", "JUNGLE"),
    ("Foe Mid#EUW", "Syndra", "CHAOS", "MIDDLE"),
    ("Foe Bot#EUW", "Ezreal", "CHAOS", "BOTTOM"),
    ("Foe Support#EUW", "Lulu", "CHAOS", "UTILITY"),
]

CREEP_SCORE_PER_MINUTE = {
    "TOP": 7.0,
    "JUNGLE": 5.5,
    "MIDDLE": 7.5,
    "BOTTOM": 8.0,
    "UTILITY": 1.0,
}

CHAMPION_KILLS = [
    (185.0, "Me", "Foe Bot", ["Ally Support"]),
    (240.0, "Foe Jungle", "Ally Top", []),
    (412.0, "Foe Bot", "Me", ["Foe Support", "Foe Jungle"]),
    (530.0, "Ally Mid", "Foe Mid", ["Ally Jungle"]),
    (655.0, "Me", "Foe Support", ["Ally Support", "Ally Jungle"]),
    (790.0, "Foe Top", "Ally Top", ["Foe Jungle"]),
    (905.0, "Ally Jungle", "Foe Bot", ["Me", "Ally Support"]),
    (1110.0, "Foe Mid", "Ally Mid", []),
    (1245.0, "Me", "Foe Mid", ["Ally Mid", "Ally Jungle"]),
    (1390.0, "Foe Bot", "Ally Support", ["Foe Support"]),
    (1520.0, "Ally Top", "Foe Top", ["Me"]),
    (1655.0, "Me", "Foe Jungle", ["Ally Top", "Ally Jungle", "Ally Support"]),
    (1710.0, "Foe Jungle", "Me", ["Foe Top"]),
]

ITEM_PURCHASES = [
    (0.0, 1055, "Doran's Blade", 450),
    (480.0, 3070, "Tear of the Goddess", 400),
    (960.0, 3031, "Infinity Edge", 3400),
    (1440.0, 3094, "Rapid Firecannon", 2650),
]


def full_live_game(result: str = "Win") -> list[dict]:
    game_times = [float(second) for second in range(0, GAME_SECONDS + 1, STEP_SECONDS)]
    events = game_events(result)
    return [
        {
            "activePlayer": active_player(game_time),
            "allPlayers": [player(entry, game_time) for entry in PLAYERS],
            "events": {
                "Events": [event for event in events if event["EventTime"] <= game_time]
            },
            "gameData": {
                "gameMode": "CLASSIC",
                "gameTime": game_time,
                "mapName": "Map11",
                "mapNumber": 11,
                "mapTerrain": "Default",
            },
        }
        for game_time in game_times
    ]


def game_events(result: str) -> list[dict]:
    events = [
        {"EventName": "GameStart", "EventTime": 0.0},
        {"EventName": "MinionsSpawning", "EventTime": 65.0},
    ]
    for kill_time, killer, victim, assisters in CHAMPION_KILLS:
        events.append(
            {
                "EventName": "ChampionKill",
                "EventTime": kill_time,
                "VictimName": victim,
                "KillerName": killer,
                "Assisters": assisters,
            }
        )
    events.append(
        {"EventName": "GameEnd", "EventTime": float(GAME_SECONDS), "Result": result}
    )
    return [{"EventID": event_id, **event} for event_id, event in enumerate(events)]


def active_player(game_time: float) -> dict:
    game_name, tag_line = ME.split("#")
    return {
        "abilities": {},
        "championStats": {},
        "currentGold": round(500.0 + game_time * 0.4, 1),
        "fullRunes": {},
        "level": level_at(game_time),
        "riotId": ME,
        "riotIdGameName": game_name,
        "riotIdTagLine": tag_line,
        "summonerName": game_name,
    }


def player(entry: tuple[str, str, str, str], game_time: float) -> dict:
    riot_id, champion, team, position = entry
    game_name, tag_line = riot_id.split("#")
    kills_so_far = [kill for kill in CHAMPION_KILLS if kill[0] <= game_time]
    last_death = max(
        (kill[0] for kill in kills_so_far if kill[2] == game_name), default=None
    )
    respawn_timer = 0.0
    if last_death is not None and game_time - last_death < RESPAWN_SECONDS:
        respawn_timer = RESPAWN_SECONDS - (game_time - last_death)
    return {
        "championName": champion,
        "isBot": False,
        "isDead": respawn_timer > 0,
        "items": items_at(game_time),
        "level": level_at(game_time),
        "position": position,
        "rawChampionName": f"game_character_displayname_{champion.replace(' ', '')}",
        "respawnTimer": respawn_timer,
        "riotId": riot_id,
        "riotIdGameName": game_name,
        "riotIdTagLine": tag_line,
        "scores": {
            "assists": sum(game_name in kill[3] for kill in kills_so_far),
            "creepScore": creep_score_at(position, game_time),
            "deaths": sum(kill[2] == game_name for kill in kills_so_far),
            "kills": sum(kill[1] == game_name for kill in kills_so_far),
            "wardScore": round(game_time / 60 * 0.8, 1),
        },
        "skinID": 0,
        "summonerName": game_name,
        "summonerSpells": {
            "summonerSpellOne": spell("Flash", "SummonerFlash"),
            "summonerSpellTwo": spell("Heal", "SummonerHeal"),
        },
        "team": team,
    }


def level_at(game_time: float) -> int:
    return min(18, 1 + int(game_time // SECONDS_PER_LEVEL))


def creep_score_at(position: str, game_time: float) -> int:
    minutes_of_farming = max(0.0, game_time - MINIONS_ARRIVE_SECONDS) / 60
    return int(minutes_of_farming * CREEP_SCORE_PER_MINUTE[position])


def items_at(game_time: float) -> list[dict]:
    bought = [purchase for purchase in ITEM_PURCHASES if purchase[0] <= game_time]
    return [
        {
            "canUse": False,
            "consumable": False,
            "count": 1,
            "displayName": display_name,
            "itemID": item_id,
            "price": price,
            "rawDescription": f"GeneratedTip_Item_{item_id}_Description",
            "rawDisplayName": f"Item_{item_id}_Name",
            "slot": slot,
        }
        for slot, (_, item_id, display_name, price) in enumerate(bought)
    ]


def spell(display_name: str, raw_name: str) -> dict:
    return {
        "displayName": display_name,
        "rawDescription": f"GeneratedTip_SummonerSpell_{raw_name}_Description",
        "rawDisplayName": f"GeneratedTip_SummonerSpell_{raw_name}_DisplayName",
    }


def play_live_game(loop, monkeypatch, payloads: list[dict]) -> int:
    feed = iter(payloads)
    current: dict = {"game": None}

    def next_poll():
        current["game"] = next(feed, None)
        return current["game"]

    def players_in_current_game():
        return (current["game"] or {}).get("allPlayers") or []

    def active_player_name_in_current_game():
        return ((current["game"] or {}).get("activePlayer") or {}).get("riotId")

    def events_in_current_game():
        return (current["game"] or {}).get("events")

    client = watch_loop_module.live_client
    monkeypatch.setattr(client, "get_live_game", next_poll)
    monkeypatch.setattr(client, "get_playerlist", players_in_current_game)
    monkeypatch.setattr(
        client, "get_active_player_name", active_player_name_in_current_game
    )
    monkeypatch.setattr(client, "get_event_data", events_in_current_game)
    puuid = loop.local_account(ME)
    for _ in payloads:
        loop.poll(puuid)
    session_key = loop.capture.session_key
    for _ in range(DEAD_POLL_LIMIT):
        loop.poll(puuid)
    return session_key
