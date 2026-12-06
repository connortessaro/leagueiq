import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import storage.db as db
from ingest.rebuild_from_raw import rebuild_from_raw


def main() -> int:
    database_path = sys.argv[1] if len(sys.argv) > 1 else "match_autopsy.db"
    db.open_connection(database_path)
    db.init_db()
    results = rebuild_from_raw()
    db.close_connection()
    for result in results:
        print(f"{result.step} {result.name}: {result.outcome}, {result.detail}")
    for outcome in ("rebuilt", "skipped", "failed"):
        count = sum(result.outcome == outcome for result in results)
        print(f"{outcome}: {count}")
    return 1 if any(result.outcome == "failed" for result in results) else 0


if __name__ == "__main__":
    sys.exit(main())
