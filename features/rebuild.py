import storage.db as db
from features.feature_builder import build_features
from rules.rules_engine import evaluate_rules


def rebuild_match(match_id: str, puuid: str) -> tuple[int, int]:
    db.delete_features(match_id, puuid)
    feature_count = build_features(match_id, puuid)
    rules = evaluate_rules(match_id, puuid)
    db.replace_match_rules(match_id, puuid, rules)
    return feature_count, len(rules)


def rebuild_all_matches() -> list[tuple[str, int, int]]:
    results = []
    for match_id, puuid in db.get_all_match_ids():
        feature_count, rule_count = rebuild_match(match_id, puuid)
        results.append((match_id, feature_count, rule_count))
    return results
