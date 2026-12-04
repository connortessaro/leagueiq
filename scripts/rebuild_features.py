import sys
from pathlib import Path

import storage.db as db
from features.rebuild import rebuild_all_matches

DB_PATH = Path(__file__).resolve().parent.parent / "match_autopsy.db"


def main() -> int:
    db.open_connection(str(DB_PATH))
    db.init_db()
    rebuilt, failed = rebuild_all_matches()
    for match_id, feature_count, rule_count in rebuilt:
        print(f"{match_id}: {feature_count} features, {rule_count} rules")
    for match_id, error in failed:
        print(f"{match_id}: failed, kept old features ({error})")
    db.close_connection()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
