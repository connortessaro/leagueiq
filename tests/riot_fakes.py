import ingest.ingest_pipeline as pipeline
from ingest.riot_client import RiotNotFound

OPPONENT_PUUID = "riot-puuid-opponent"


def make_riot_match(match_id, puuid, champion, game_end_ms, duration_seconds=1800):
    def participant(participant_id, player_puuid, champion_name, team_id, won):
        return {
            "participantId": participant_id,
            "puuid": player_puuid,
            "championName": champion_name,
            "teamId": team_id,
            "teamPosition": "BOTTOM",
            "role": "CARRY",
            "kills": 8,
            "deaths": 2,
            "assists": 6,
            "goldEarned": 13000,
            "visionScore": 25,
            "totalMinionsKilled": 210,
            "totalAllyJungleMinionsKilled": 4,
            "totalEnemyJungleMinionsKilled": 0,
            "totalDamageDealtToChampions": 27000,
            "challenges": {"killParticipation": 0.6},
            "win": won,
        }

    return {
        "metadata": {"matchId": match_id},
        "info": {
            "queueId": 420,
            "gameCreation": game_end_ms - duration_seconds * 1000,
            "gameEndTimestamp": game_end_ms,
            "gameDuration": duration_seconds,
            "participants": [
                participant(1, puuid, champion, 100, True),
                participant(2, OPPONENT_PUUID, "Ezreal", 200, False),
            ],
            "teams": [
                {"teamId": 100, "win": True},
                {"teamId": 200, "win": False},
            ],
        },
    }


def make_riot_timeline(match_id):
    def frame(
        timestamp, my_gold, opponent_gold, my_position, opponent_position, events
    ):
        def player_frame(gold, position):
            return {
                "minionsKilled": 80,
                "jungleMinionsKilled": 0,
                "totalGold": gold,
                "currentGold": gold // 10,
                "xp": 4500,
                "level": 8,
                "position": position,
                "championStats": {
                    "health": 400,
                    "healthMax": 1000,
                    "movementSpeed": 345,
                },
            }

        return {
            "timestamp": timestamp,
            "participantFrames": {
                "1": player_frame(my_gold, my_position),
                "2": player_frame(opponent_gold, opponent_position),
            },
            "events": events,
        }

    return {
        "metadata": {"matchId": match_id},
        "info": {
            "frames": [
                frame(
                    600012,
                    4100,
                    3900,
                    {"x": 12000, "y": 1500},
                    {"x": 12500, "y": 1800},
                    [],
                ),
                frame(
                    900025,
                    6500,
                    6000,
                    {"x": 9000, "y": 4000},
                    {"x": 9400, "y": 4300},
                    [
                        {
                            "type": "CHAMPION_KILL",
                            "timestamp": 845000,
                            "killerId": 2,
                            "victimId": 1,
                            "position": {"x": 9100, "y": 4100},
                        },
                        {
                            "type": "WARD_PLACED",
                            "timestamp": 850000,
                            "creatorId": 1,
                            "wardType": "YELLOW_TRINKET",
                        },
                        {
                            "type": "ITEM_PURCHASED",
                            "timestamp": 855000,
                            "participantId": 1,
                            "itemId": 2055,
                        },
                        {
                            "type": "BUILDING_KILL",
                            "timestamp": 870000,
                            "buildingType": "TOWER_BUILDING",
                            "killerId": 2,
                            "teamId": 100,
                            "laneType": "BOT_LANE",
                            "towerType": "OUTER_TURRET",
                            "position": {"x": 10504, "y": 1029},
                        },
                        {
                            "type": "BUILDING_KILL",
                            "timestamp": 875000,
                            "buildingType": "INHIBITOR_BUILDING",
                            "killerId": 2,
                            "teamId": 100,
                            "laneType": "BOT_LANE",
                            "position": {"x": 3452, "y": 1236},
                        },
                        {
                            "type": "CHAMPION_KILL",
                            "timestamp": 880000,
                            "killerId": 1,
                            "victimId": 2,
                            "assistingParticipantIds": [3, 4],
                            "position": {"x": 9300, "y": 4200},
                        },
                    ],
                ),
            ]
        },
    }


class FakeRiotApi:
    def __init__(self, puuid):
        self.puuid = puuid
        self.matches: dict[str, dict] = {}
        self.newest_first: list[str] = []
        self.fetched_match_ids: list[str] = []
        self.account_requests = 0
        self.error: Exception | None = None

    def publish(self, match: dict) -> None:
        match_id = match["metadata"]["matchId"]
        self.matches[match_id] = match
        self.newest_first.insert(0, match_id)

    def fetch_puuid(self, game_name, tag_line):
        self.account_requests += 1
        self.raise_error_if_set()
        return self.puuid

    def fetch_match_ids(self, puuid, count=20):
        self.raise_error_if_set()
        return self.newest_first[:count]

    def fetch_match(self, match_id):
        self.raise_error_if_set()
        self.fetched_match_ids.append(match_id)
        if match_id not in self.matches:
            raise RiotNotFound(f"match {match_id} not found")
        return self.matches[match_id]

    def fetch_match_timeline(self, match_id):
        self.raise_error_if_set()
        if match_id not in self.matches:
            raise RiotNotFound(f"timeline {match_id} not found")
        return make_riot_timeline(match_id)

    def raise_error_if_set(self):
        if self.error is not None:
            raise self.error

    def install(self, monkeypatch) -> None:
        monkeypatch.setattr(pipeline, "fetch_puuid", self.fetch_puuid)
        monkeypatch.setattr(pipeline, "fetch_match_ids", self.fetch_match_ids)
        monkeypatch.setattr(pipeline, "fetch_match", self.fetch_match)
        monkeypatch.setattr(pipeline, "fetch_match_timeline", self.fetch_match_timeline)
