import storage.db as db
from features.feature_builder import extract_features
from rules.rules_engine import rules_for_features


def rebuild_match(match_id: str, puuid: str) -> tuple[int, int]:
    features = extract_features(match_id, puuid)
    rules = rules_for_features(features)
    db.replace_features_and_rules(match_id, puuid, features, rules)
    return len(features), len(rules)


def rebuild_all_matches() -> tuple[list[tuple[str, int, int]], list[tuple[str, str]]]:
    rebuilt = []
    failed = []
    for match_id, puuid in db.get_all_match_ids():
        try:
            feature_count, rule_count = rebuild_match(match_id, puuid)
        except Exception as error:
            failed.append((match_id, str(error)))
        else:
            rebuilt.append((match_id, feature_count, rule_count))
    return rebuilt, failed
