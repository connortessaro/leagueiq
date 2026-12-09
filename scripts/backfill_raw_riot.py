import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ingest.ingest_pipeline as pipeline
import storage.db as db
from ingest.riot_client import RiotKeyRejected


def main() -> int:
    database_path = sys.argv[1] if len(sys.argv) > 1 else "match_autopsy.db"
    db.open_connection(database_path)
    db.init_db()
    try:
        results = pipeline.backfill_raw_riot_payloads()
    except RiotKeyRejected:
        print(
            "Riot API key rejected. Get a new key at https://developer.riotgames.com/"
        )
        return 1
    for row in results:
        if row["stored"]:
            print(f"{row['match_id']}: stored the raw match and timeline")
        else:
            print(f"{row['match_id']}: skipped, {row['reason']}")
    stored_count = sum(1 for row in results if row["stored"])
    print(
        f"Stored raw Riot data for {stored_count} games, "
        f"skipped {len(results) - stored_count}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
