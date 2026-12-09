import math
from collections import Counter
from dataclasses import dataclass
from typing import NamedTuple


class Point(NamedTuple):
    x: float
    y: float


@dataclass(frozen=True)
class Participant:
    participant_id: int
    team_id: int | None


@dataclass(frozen=True)
class Kill:
    timestamp: int
    killer_id: int
    victim_id: int
    assisting_ids: list[int]
    position: Point


@dataclass(frozen=True)
class Pattern:
    name: str
    rule: str


Frame = dict[int, Point]

PATTERNS = {
    "lane": Pattern(
        "Lane death",
        "Respect the enemy's level and summoner spells. Trade when they use cooldowns.",
    ),
    "alone": Pattern(
        "Caught alone",
        "Stay within reach of a teammate unless you can see where the enemy jungler is.",
    ),
    "outnumbered": Pattern(
        "Outnumbered",
        "Back off when you can see fewer allies than enemies.",
    ),
    "teamfight": Pattern(
        "Teamfight",
        "Stay behind your frontline and hit the closest target.",
    ),
    "even": Pattern(
        "Lost an even fight",
        "Take even fights only when you are ahead in items or levels, or their key spell is down.",
    ),
}

PATTERN_ORDER = ("lane", "alone", "outnumbered", "teamfight", "even")

PATTERN_FEATURES = {
    "lane": "lane_deaths",
    "alone": "caught_alone_deaths",
    "outnumbered": "outnumbered_deaths",
    "teamfight": "teamfight_deaths",
    "even": "even_fight_deaths",
}

TEAMMATE_NEAR_SHARE = "teammate_near_share"

NEARBY_UNITS = 2000
LANING_ENDS_MS = 14 * 60_000
LANE_DEATH_MAX_ENEMIES = 2
TEAMFIGHT_MIN_ALLIES = 2
TEAMFIGHT_MIN_ENEMIES = 3
MINUTE_MS = 60_000

LANES = ("top lane", "mid lane", "bot lane")

BLUE_BASE_EDGE = 4900
RED_BASE_EDGE = 9900
SIDE_LANE_WIDTH = 2100
FAR_SIDE_LANE_START = 12700
MID_LANE_HALF_WIDTH = 1200
RIVER_CENTER_SUM = 14800
RIVER_HALF_WIDTH = 1300


def map_region(point: Point) -> str:
    x, y = point
    if x < BLUE_BASE_EDGE and y < BLUE_BASE_EDGE:
        return "blue base"
    if x > RED_BASE_EDGE and y > RED_BASE_EDGE:
        return "red base"
    if abs(x - y) < MID_LANE_HALF_WIDTH:
        return "mid lane"
    if x < SIDE_LANE_WIDTH or y > FAR_SIDE_LANE_START:
        return "top lane"
    if y < SIDE_LANE_WIDTH or x > FAR_SIDE_LANE_START:
        return "bot lane"
    if abs(x + y - RIVER_CENTER_SUM) < RIVER_HALF_WIDTH:
        return "river"
    return "top side jungle" if y > x else "bot side jungle"


def distance(a: Point, b: Point) -> float:
    return math.hypot(a.x - b.x, a.y - b.y)


def frame_at(frames: list[Frame], minute: int) -> Frame:
    if not frames:
        return {}
    return frames[max(0, min(minute, len(frames) - 1))]


def positions_at(frames: list[Frame], timestamp: int) -> Frame:
    minute = timestamp // MINUTE_MS
    start = frame_at(frames, minute)
    if minute + 1 >= len(frames):
        return start
    end = frames[minute + 1]
    share = (timestamp - minute * MINUTE_MS) / MINUTE_MS
    moment: Frame = {}
    for participant_id, start_point in start.items():
        end_point = end.get(participant_id)
        if end_point is None:
            moment[participant_id] = start_point
        else:
            moment[participant_id] = Point(
                start_point.x + (end_point.x - start_point.x) * share,
                start_point.y + (end_point.y - start_point.y) * share,
            )
    return moment


@dataclass(frozen=True)
class Diagnosis:
    pattern: str
    region: str
    enemies_involved: list[int]
    allies_nearby: list[int]


def team_of(participants: list[Participant], participant_id: int) -> int | None:
    for participant in participants:
        if participant.participant_id == participant_id:
            return participant.team_id
    return None


def pick_pattern(timestamp: int, region: str, allies: int, enemies: int) -> str:
    if (
        timestamp < LANING_ENDS_MS
        and region in LANES
        and enemies <= LANE_DEATH_MAX_ENEMIES
    ):
        return "lane"
    if enemies > allies + 1:
        return "outnumbered"
    if allies == 0 and enemies >= 1:
        return "alone"
    if allies >= TEAMFIGHT_MIN_ALLIES and enemies >= TEAMFIGHT_MIN_ENEMIES:
        return "teamfight"
    return "even"


def diagnose_death(
    death: Kill, frame: Frame, participants: list[Participant]
) -> Diagnosis:
    my_team = team_of(participants, death.victim_id)
    allies_nearby = [
        p.participant_id
        for p in participants
        if p.participant_id != death.victim_id
        and p.participant_id in frame
        and p.team_id == my_team
        and distance(frame[p.participant_id], death.position) <= NEARBY_UNITS
    ]
    enemies_involved = [
        participant_id
        for participant_id in [death.killer_id, *death.assisting_ids]
        if team_of(participants, participant_id) not in (None, my_team)
    ]
    region = map_region(death.position)
    return Diagnosis(
        pattern=pick_pattern(
            death.timestamp, region, len(allies_nearby), len(enemies_involved)
        ),
        region=region,
        enemies_involved=enemies_involved,
        allies_nearby=allies_nearby,
    )


def habit_share(
    frames: list[Frame], me: int, team: list[int], from_minute: int
) -> float | None:
    minutes = [frame for frame in frames[from_minute:] if me in frame]
    if not minutes:
        return None
    with_teammate = [
        frame
        for frame in minutes
        if any(
            teammate in frame and distance(frame[teammate], frame[me]) <= NEARBY_UNITS
            for teammate in team
        )
    ]
    return len(with_teammate) / len(minutes)


@dataclass(frozen=True)
class Game:
    me: int
    participants: list[Participant]
    frames: list[Frame]
    my_deaths: list[Kill]


def game_from_timeline(timeline: dict, puuid: str) -> Game | None:
    me = next(
        (
            row["participant_id"]
            for row in timeline["participants"]
            if row["puuid"] == puuid
        ),
        None,
    )
    if me is None or not timeline["frames"]:
        return None
    last_minute = max(row["minute"] for row in timeline["frames"])
    frames: list[Frame] = [{} for _ in range(last_minute + 1)]
    for row in timeline["frames"]:
        if row["x"] is not None and row["y"] is not None:
            frames[row["minute"]][row["participant_id"]] = Point(row["x"], row["y"])
    my_deaths = [
        Kill(
            timestamp=row["timestamp"],
            killer_id=row["killer_id"],
            victim_id=row["victim_id"],
            assisting_ids=row["assisting_ids"],
            position=Point(row["x"], row["y"]),
        )
        for row in timeline["kills"]
        if row["victim_id"] == me
    ]
    participants = [
        Participant(participant_id=row["participant_id"], team_id=row["team_id"])
        for row in timeline["participants"]
    ]
    return Game(me=me, participants=participants, frames=frames, my_deaths=my_deaths)


def death_pattern_counts(game: Game) -> dict[str, int]:
    found = Counter(
        diagnose_death(
            death, positions_at(game.frames, death.timestamp), game.participants
        ).pattern
        for death in game.my_deaths
    )
    return {pattern: found[pattern] for pattern in PATTERN_ORDER}


def teammate_near_share(game: Game) -> float | None:
    my_team = team_of(game.participants, game.me)
    team = [
        p.participant_id
        for p in game.participants
        if p.team_id == my_team and p.participant_id != game.me
    ]
    return habit_share(game.frames, game.me, team, LANING_ENDS_MS // MINUTE_MS)
