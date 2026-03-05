"""RQ worker stub for match ingestion."""


def process_match_job(match_id: str) -> dict:
    """Placeholder worker task for processing a single match."""
    return {"match_id": match_id, "processed": False}
