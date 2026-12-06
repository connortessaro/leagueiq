
import time
from dataclasses import asdict, dataclass

MARK_BUCKET_SECONDS = 30.0
GAME_END_RESULTS = {"Win": True, "Lose": False}


@dataclass
class CaptureMark:
    bucket: int
    game_time: float
    level: int
    cs: int
    gold: float | None
    kills: int
    deaths: int
    assists: int
    opponent_gold: float | None

    def near(self, target_seconds: float) -> bool:
        return abs(self.game_time - target_seconds) <= MARK_BUCKET_SECONDS

    def to_record(self) -> dict:
        return asdict(self)


class GameCapture:
    def __init__(self):
        self.marks: list[CaptureMark] = []
        self.champion_name: str | None = None
        self.role: str | None = None
        self.last: CaptureMark | None = None
        self.team_kills_last = 0
        self.my_team_last = None
        self.session_key: int | None = None
        self.win: bool | None = None

    def on_game_end(self, result: str | None) -> None:
        self.win = GAME_END_RESULTS.get(result or "")

    def start_session(self) -> int:
        if self.session_key is None:
            self.session_key = int(time.time() * 1000)
        return self.session_key

    def on_poll(
        self,
        game_time: float,
        me: dict,
        playerlist: list[dict],
    ) -> CaptureMark | None:
        self.start_session()
        scores = me.get("scores") or {}
        bucket = int(game_time // MARK_BUCKET_SECONDS)
        raw_gold = me.get("totalGold")
        gold = float(raw_gold) if raw_gold else None
        mark = CaptureMark(
            bucket=bucket,
            game_time=game_time,
            level=int(me.get("level") or 0),
            cs=int(scores.get("creepScore") or 0),
            gold=gold,
            kills=int(scores.get("kills") or 0),
            deaths=int(scores.get("deaths") or 0),
            assists=int(scores.get("assists") or 0),
            opponent_gold=find_lane_opponent_gold(me, playerlist),
        )
        new_bucket = not self.marks or bucket > self.marks[-1].bucket
        if new_bucket:
            self.marks.append(mark)
        else:
            self.marks[-1] = mark
        self.last = mark
        self.champion_name = me.get("championName")
        self.role = me.get("position")
        self.my_team_last = me.get("team")
        self.team_kills_last = sum(
            int((p.get("scores") or {}).get("kills") or 0)
            for p in playerlist
            if p.get("team") == self.my_team_last
        )
        return mark if new_bucket else None

    def mark_near(self, target_seconds: float) -> CaptureMark | None:
        candidates = [mark for mark in self.marks if mark.near(target_seconds)]
        if not candidates:
            return None
        return min(candidates, key=lambda mark: abs(mark.game_time - target_seconds))

    def finalize(self, match_id: str | None, puuid: str, match_date: int) -> dict:
        if self.last is None:
            raise ValueError("finalize called with no captured data")
        ten = self.mark_near(600.0)
        fifteen = self.mark_near(900.0)
        minutes = self.last.game_time / 60
        cs_total = self.last.cs
        participation = None
        if self.team_kills_last:
            participation = (self.last.kills + self.last.assists) / self.team_kills_last
        return {
            "match_id": match_id,
            "puuid": puuid,
            "match_date": match_date,
            "game_duration": int(self.last.game_time),
            "champion_name": self.champion_name,
            "assists": self.last.assists,
            "deaths": self.last.deaths,
            "gold_earned": int(self.last.gold) if self.last.gold is not None else None,
            "kills": self.last.kills,
            "vision_score": None,
            "role": self.role,
            "lane_minions_killed": cs_total,
            "jungle_minions_killed": 0,
            "kill_participation": participation,
            "game_cs_per_minute": cs_total / minutes if minutes else None,
            "total_damage_dealt_to_champions": None,
            "win": self.win,
            "gold_at_10": int(ten.gold) if ten and ten.gold is not None else None,
            "cs_at_10": ten.cs if ten else None,
            "xp_at_10": None,
            "gold_diff_at_15": (
                int(fifteen.gold - fifteen.opponent_gold)
                if fifteen
                and fifteen.gold is not None
                and fifteen.opponent_gold is not None
                else None
            ),
            "level_at_10": ten.level if ten else None,
        }


def find_lane_opponent_gold(me: dict, playerlist: list[dict]) -> float | None:
    position = me.get("position")
    if not position or position == "INVALID":
        return None
    my_team = me.get("team")
    for player in playerlist:
        if player.get("team") != my_team and player.get("position") == position:
            raw = player.get("totalGold")
            return float(raw) if raw else None
    return None
