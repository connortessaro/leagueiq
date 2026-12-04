import storage.db as db
from analysis.death_patterns import (
    PATTERN_FEATURES,
    TEAMMATE_NEAR_SHARE,
    death_pattern_counts,
    game_from_timeline,
    teammate_near_share,
)


def extract_features(match_id: str, puuid: str) -> list[dict]:
    match = db.get_match(match_id, puuid)
    if match is None:
        raise ValueError(f"match not stored: {match_id}")
    game_duration = match["game_duration"]
    features = []
    minutes = game_duration / 60

    if match["gold_earned"] is not None:
        features.append(
            {
                "feature_name": "gold_per_min",
                "feature_value": match["gold_earned"] / minutes,
                "match_id": match["match_id"],
                "puuid": match["puuid"],
            }
        )
        features.append(
            {
                "feature_name": "gold_total",
                "feature_value": match["gold_earned"],
                "match_id": match["match_id"],
                "puuid": match["puuid"],
            }
        )
    if match["deaths"] is not None:
        features.append(
            {
                "feature_name": "deaths_per_10_min",
                "feature_value": match["deaths"] * 10 / minutes,
                "match_id": match["match_id"],
                "puuid": match["puuid"],
            }
        )
    if match["kill_participation"] is not None:
        features.append(
            {
                "feature_name": "kill_participation",
                "feature_value": match["kill_participation"],
                "match_id": match["match_id"],
                "puuid": match["puuid"],
            }
        )
    features.append(
        {
            "feature_name": "cs_total",
            "feature_value": match["lane_minions_killed"]
            + match["jungle_minions_killed"],
            "match_id": match["match_id"],
            "puuid": match["puuid"],
        }
    )
    features.append(
        {
            "feature_name": "cs_per_min",
            "feature_value": match["game_cs_per_minute"],
            "match_id": match["match_id"],
            "puuid": match["puuid"],
        }
    )
    if match["vision_score"] is not None:
        features.append(
            {
                "feature_name": "vision_score_per_min",
                "feature_value": float(match["vision_score"] / minutes),
                "match_id": match["match_id"],
                "puuid": match["puuid"],
            }
        )
    if match["total_damage_dealt_to_champions"] is not None:
        features.append(
            {
                "feature_name": "damage_per_min",
                "feature_value": match["total_damage_dealt_to_champions"] / minutes,
                "match_id": match["match_id"],
                "puuid": match["puuid"],
            }
        )

    if match["gold_at_10"] is not None:
        features.append(
            {
                "feature_name": "gold_at_10",
                "feature_value": match["gold_at_10"],
                "match_id": match["match_id"],
                "puuid": match["puuid"],
            }
        )
    if match["cs_at_10"] is not None:
        features.append(
            {
                "feature_name": "cs_at_10",
                "feature_value": match["cs_at_10"],
                "match_id": match["match_id"],
                "puuid": match["puuid"],
            }
        )
    if match.get("level_at_10") is not None:
        features.append(
            {
                "feature_name": "level_at_10",
                "feature_value": match["level_at_10"],
                "match_id": match["match_id"],
                "puuid": match["puuid"],
            }
        )
    if match["xp_at_10"] is not None:
        features.append(
            {
                "feature_name": "xp_at_10",
                "feature_value": match["xp_at_10"],
                "match_id": match["match_id"],
                "puuid": match["puuid"],
            }
        )
    if match["gold_diff_at_15"] is not None:
        features.append(
            {
                "feature_name": "gold_diff_at_15",
                "feature_value": match["gold_diff_at_15"],
                "match_id": match["match_id"],
                "puuid": match["puuid"],
            }
        )

    events = db.get_events(match_id, puuid)
    for event in events:
        event_feat = event_features(event)
        if event_feat:
            features.append(event_feat)
    features += timeline_features(match_id, puuid)
    return features


def timeline_features(match_id: str, puuid: str) -> list[dict]:
    if not db.has_timeline(match_id):
        return []
    game = game_from_timeline(db.get_timeline(match_id), puuid)
    if game is None:
        return []
    values: dict[str, float] = {
        PATTERN_FEATURES[pattern]: count
        for pattern, count in death_pattern_counts(game).items()
    }
    share = teammate_near_share(game)
    if share is not None:
        values[TEAMMATE_NEAR_SHARE] = share
    return [
        {
            "feature_name": feature_name,
            "feature_value": value,
            "match_id": match_id,
            "puuid": puuid,
        }
        for feature_name, value in values.items()
    ]


def event_features(event: dict) -> dict | None:
    feature_name = None
    feature_value = 0
    if event["event_type"] == "DRAGON_PARTICIPATION":
        feature_name = "dragon_participation"
        feature_value = 1
        return {
            "feature_name": feature_name,
            "feature_value": feature_value,
            "match_id": event["match_id"],
            "puuid": event["puuid"],
        }
    if event["event_type"] == "RIFT_HERALD_PARTICIPATION":
        feature_name = "herald_participation"
        feature_value = 1
        return {
            "feature_name": feature_name,
            "feature_value": feature_value,
            "match_id": event["match_id"],
            "puuid": event["puuid"],
        }
    if event["event_type"] == "BARON_PARTICIPATION":
        feature_name = "baron_participation"
        feature_value = 1
        return {
            "feature_name": feature_name,
            "feature_value": feature_value,
            "match_id": event["match_id"],
            "puuid": event["puuid"],
        }
    if event["event_type"] == "EARLY_DEATH":
        feature_name = "early_death"
        feature_value = 1
        return {
            "feature_name": feature_name,
            "feature_value": feature_value,
            "match_id": event["match_id"],
            "puuid": event["puuid"],
        }
    if event["event_type"] == "STRUCTURE_PARTICIPATION":
        feature_name = "structure_participation"
        feature_value = 1
        return {
            "feature_name": feature_name,
            "feature_value": feature_value,
            "match_id": event["match_id"],
            "puuid": event["puuid"],
        }
    return None


def build_features(match_id: str, puuid: str) -> int:
    with db.transaction():
        if db.features_exist(match_id, puuid):
            return 0
        features = extract_features(match_id, puuid)
        for feature in features:
            db.insert_feature(feature)
    return len(features)
