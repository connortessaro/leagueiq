
import os

from live import live_client
from live.snapshot import (
    GameEvent,
    format_recent_events,
    parse_active_player_name,
    parse_events,
)

LIVE_TIP_PROMPT = """You are a live League of Legends coach. You get a snapshot \
of the current game state.

Write ONE tip for the player: at most 25 words, concrete and actionable \
right now (positioning, next objective, what to buy, what to watch for). \
Use the recent events list when it is present: play around objective \
respawn timers and the kill feed. \
If the snapshot shows they are neglecting their focus item, mention it. \
No preamble, no markdown, just the tip.

Current focus item for the player (may be none):
{focus}
"""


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


def find_me_by_champion(playerlist: list[dict], activeplayer: dict) -> dict | None:
    abilities = activeplayer.get("abilities") or {}
    ability_ids = [a.get("id", "") for a in abilities.values() if isinstance(a, dict)]
    if not ability_ids:
        return None
    for player in playerlist:
        champion = (player.get("championName") or "").lower()
        raw = (player.get("rawChampionName") or "").lower()
        if not champion:
            continue
        if any(aid.lower().startswith(champion) for aid in ability_ids) or any(
            raw.endswith(champion) for aid in ability_ids
        ):
            return player
    return None


def format_player(player: dict) -> str:
    scores = player.get("scores") or {}
    return (
        f"{player.get('championName')} lvl {player.get('level')} "
        f"{scores.get('kills', 0)}/{scores.get('deaths', 0)}/"
        f"{scores.get('assists', 0)} cs {scores.get('creepScore', 0)}"
        f"{' DEAD' if player.get('isDead') else ''}"
    )


def summarize_live_game(
    allgamedata: dict,
    riot_id: str,
    playerlist: list[dict] | None = None,
    activeplayer: dict | None = None,
    events: list[GameEvent] | None = None,
    active_player_name: str | None = None,
) -> str | None:
    if playerlist is None:
        playerlist = allgamedata.get("playerlist") or []
    if not playerlist:
        playerlist = live_client.get_playerlist()
    game_data = allgamedata.get("gameData") or {}
    if not playerlist:
        return None

    me = find_me(playerlist, riot_id, active_player_name)
    if me is None and activeplayer is not None:
        me = find_me_by_champion(playerlist, activeplayer)
    if me is None:
        return None

    my_team = me.get("team")
    minutes = game_data.get("gameTime", 0) / 60

    me_scores = me.get("scores") or {}
    my_summary = (
        f"You: {me.get('championName')} ({me.get('position')}), "
        f"lvl {me.get('level')}, "
        f"{me_scores.get('kills', 0)}/{me_scores.get('deaths', 0)}/"
        f"{me_scores.get('assists', 0)}, "
        f"cs {me_scores.get('creepScore', 0)}, "
        f"gold {me.get('totalGold', 0):.0f}"
        f"{', currently DEAD' if me.get('isDead') else ''}"
    )

    allies = [
        format_player(p)
        for p in playerlist
        if p.get("team") == my_team and p is not me
    ]
    enemies = [
        format_player(p) for p in playerlist if p.get("team") != my_team
    ]

    sections = [f"Game time: {minutes:.0f} min", my_summary]
    if events:
        recent = format_recent_events(events, game_data.get("gameTime", 0))
        if recent:
            sections.append(f"Recent events:\n{recent}")
    sections.append(f"Team: {'; '.join(allies) or 'solo'}")
    sections.append(f"Enemies: {'; '.join(enemies) or 'unknown'}")
    return "\n".join(sections)


def build_snapshot(riot_id: str) -> str | None:
    allgamedata = live_client.get_live_game()
    if allgamedata is None:
        return None
    return summarize_live_game(
        allgamedata,
        riot_id,
        playerlist=live_client.get_playerlist(),
        activeplayer=live_client.get_active_player(),
        events=parse_events(live_client.get_event_data()),
        active_player_name=parse_active_player_name(
            live_client.get_active_player_name()
        ),
    )

def generate_live_tip(summary: str, focus_text: str | None) -> str:
    from openai import OpenAI

    client = OpenAI(
        api_key=os.environ["LLM_API_KEY"],
        base_url=os.environ.get("LLM_BASE_URL"),
    )
    model = os.environ.get("LEAGUEIQ_LIVE_MODEL", "glm-5.3-flash")
    prompt = LIVE_TIP_PROMPT.format(focus=focus_text or "none yet")
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "user", "content": prompt + "\n\n" + summary},
        ],
        max_tokens=300,
        extra_body={"thinking": {"type": "disabled"}},
    )
    content = response.choices[0].message.content
    if content is None:
        raise RuntimeError("model returned an empty tip")
    return content.strip()
