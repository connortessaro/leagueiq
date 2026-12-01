import sys
from pathlib import Path

import storage.db as db
from features.rebuild import rebuild_all_matches

DB_PATH = Path(__file__).resolve().parent.parent / "match_autopsy.db"


def main() -> int:
    db.open_connection(str(DB_PATH))
    db.init_db()
    for match_id, feature_count, rule_count in rebuild_all_matches():
        print(f"{match_id}: {feature_count} features, {rule_count} rules")
    db.close_connection()
    return 0


if __name__ == "__main__":
    sys.exit(main())
