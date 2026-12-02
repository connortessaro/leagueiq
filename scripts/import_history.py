import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ingest.ingest_pipeline as pipeline
import storage.db as db
from features.rebuild import rebuild_all_matches

DB_PATH = Path(__file__).resolve().parent.parent / "match_autopsy.db"
DEFAULT_COUNT = 50


def main() -> int:
    if len(sys.argv) < 2 or "#" not in sys.argv[1]:
        print("Usage: uv run python scripts/import_history.py 'name#tag' [count]")
        return 2
    game_name, tag_line = sys.argv[1].rsplit("#", 1)
    count = int(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_COUNT

    db.open_connection(str(DB_PATH))
    db.init_db()
    puuid = pipeline.ingest_account(game_name, tag_line)
    results = pipeline.import_history(puuid, count)
    for row in results:
        print(f"{row['match_id']}: {'stored' if row['stored'] else 'skipped'}")
    stored = sum(1 for row in results if row["stored"])
    print(f"Stored {stored} new games, skipped {len(results) - stored}.")

    rebuilt, failed = rebuild_all_matches()
    print(f"Rebuilt features and rules for {len(rebuilt)} games.")
    for match_id, error in failed:
        print(f"{match_id}: rebuild failed ({error})")
    db.close_connection()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
