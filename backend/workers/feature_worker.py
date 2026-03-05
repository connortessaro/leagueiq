"""RQ worker stub for feature extraction."""


def process_feature_job(match_id: str, puuid: str) -> dict:
    """Placeholder worker task for feature extraction."""
    return {"match_id": match_id, "puuid": puuid, "processed": False}
