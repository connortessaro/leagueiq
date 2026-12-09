def find_me(
    playerlist: list[dict],
    riot_id: str,
    active_player_name: str | None = None,
) -> dict | None:
    if active_player_name:
        for player in playerlist:
            if player.get("riotId") == active_player_name:
                return player
    for player in playerlist:
        if player.get("riotId") == riot_id:
            return player
    game_name = riot_id.split("#")[0]
    for player in playerlist:
        if player.get("riotIdGameName") == game_name:
            return player
    return None
