import sqlite3
import statistics
from dataclasses import dataclass

HEADLINE_FEATURES = (
    "cs_at_10",
    "gold_diff_at_15",
    "deaths_per_10_min",
    "kill_participation",
    "vision_score_per_min",
)
JHIN_MIN_ROWS = 30


@dataclass(frozen=True)
class PlayerGame:
    match_id: str
    puuid: str
    champion_name: str
    win: bool
    features: dict[str, float]


@dataclass(frozen=True)
class Spread:
    count: int
    low_quarter: float
    median: float
    high_quarter: float


@dataclass(frozen=True)
class FeatureBaseline:
    feature_name: str
    everyone: Spread | None
    winners: Spread | None
    losers: Spread | None


@dataclass(frozen=True)
class GoldBucket:
    label: str
    games: int
    wins: int


@dataclass(frozen=True)
class ChampionLine:
    champion_name: str
    row_count: int
    wins: int
    medians: dict[str, float]


@dataclass(frozen=True)
class PeerBaseline:
    player_count: int
    game_count: int
    row_count: int
    wins: int
    features: list[FeatureBaseline]
    gold_buckets: list[GoldBucket]
    jhin: ChampionLine | None


GOLD_BUCKET_LABELS = ("1000+ ahead", "ahead or even", "behind", "1000+ behind")


def load_player_games(connection: sqlite3.Connection, role: str) -> list[PlayerGame]:
    rows = connection.execute(
        """
        SELECT m.match_id, m.puuid, m.champion_name, m.win, f.feature_name, f.feature_value
        FROM matches m
        JOIN match_participants p ON p.match_id = m.match_id AND p.puuid = m.puuid
        LEFT JOIN features f ON f.match_id = m.match_id AND f.puuid = m.puuid
        WHERE p.team_position = ?
        ORDER BY m.match_id, m.puuid
        """,
        (role,),
    ).fetchall()
    games: dict[tuple[str, str], PlayerGame] = {}
    for match_id, puuid, champion_name, win, feature_name, feature_value in rows:
        game = games.setdefault(
            (match_id, puuid),
            PlayerGame(match_id, puuid, champion_name, bool(win), {}),
        )
        if feature_name is not None:
            game.features[feature_name] = feature_value
    return list(games.values())


def spread(values: list[float]) -> Spread | None:
    if not values:
        return None
    if len(values) == 1:
        return Spread(1, values[0], values[0], values[0])
    low_quarter, median, high_quarter = statistics.quantiles(
        values, n=4, method="inclusive"
    )
    return Spread(len(values), low_quarter, median, high_quarter)


def feature_values(rows: list[PlayerGame], feature_name: str) -> list[float]:
    return [row.features[feature_name] for row in rows if feature_name in row.features]


def feature_names(rows: list[PlayerGame]) -> list[str]:
    present = {name for row in rows for name in row.features}
    other_features = sorted(present - set(HEADLINE_FEATURES))
    return [name for name in HEADLINE_FEATURES if name in present] + other_features


def feature_medians(rows: list[PlayerGame]) -> dict[str, float]:
    return {
        name: statistics.median(feature_values(rows, name))
        for name in feature_names(rows)
    }


def build_peer_baseline(rows: list[PlayerGame]) -> PeerBaseline:
    winners = [row for row in rows if row.win]
    losers = [row for row in rows if not row.win]
    features = [
        FeatureBaseline(
            name,
            spread(feature_values(rows, name)),
            spread(feature_values(winners, name)),
            spread(feature_values(losers, name)),
        )
        for name in feature_names(rows)
    ]
    return PeerBaseline(
        player_count=len({row.puuid for row in rows}),
        game_count=len({row.match_id for row in rows}),
        row_count=len(rows),
        wins=len(winners),
        features=features,
        gold_buckets=gold_buckets(rows),
        jhin=champion_line(rows, "Jhin"),
    )


def gold_bucket_label(gold_diff_at_15: float) -> str:
    if gold_diff_at_15 >= 1000:
        return "1000+ ahead"
    if gold_diff_at_15 >= 0:
        return "ahead or even"
    if gold_diff_at_15 > -1000:
        return "behind"
    return "1000+ behind"


def gold_buckets(rows: list[PlayerGame]) -> list[GoldBucket]:
    buckets = []
    for label in GOLD_BUCKET_LABELS:
        in_bucket = [
            row
            for row in rows
            if "gold_diff_at_15" in row.features
            and gold_bucket_label(row.features["gold_diff_at_15"]) == label
        ]
        buckets.append(
            GoldBucket(label, len(in_bucket), sum(row.win for row in in_bucket))
        )
    return buckets


def champion_line(rows: list[PlayerGame], champion_name: str) -> ChampionLine | None:
    champion_rows = [row for row in rows if row.champion_name == champion_name]
    if len(champion_rows) < JHIN_MIN_ROWS:
        return None
    return ChampionLine(
        champion_name,
        len(champion_rows),
        sum(row.win for row in champion_rows),
        feature_medians(champion_rows),
    )
