import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ingest.ingest_pipeline as pipeline
import storage.db as db


def main() -> int:
    database_path = sys.argv[1] if len(sys.argv) > 1 else "match_autopsy.db"
    db.open_connection(database_path)
    db.init_db()
    stored = pipeline.backfill_timelines()
    for row in stored:
        print(f"{row['match_id']}: {row['frames']} player frames, {row['kills']} kills")
    print(f"Stored timelines for {len(stored)} games.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
