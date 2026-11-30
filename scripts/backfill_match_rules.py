import sys

sys.path.insert(0, "/Users/tessaro/leagueiq")
from dotenv import load_dotenv

load_dotenv()

import storage.db as db
from rules.rules_engine import evaluate_rules


def main() -> int:
    db.open_connection("/Users/tessaro/leagueiq/match_autopsy.db")
    db.init_db()
    for match_id, puuid in db.get_recent_match_ids(50):
        rules = evaluate_rules(match_id, puuid)
        db.replace_match_rules(match_id, puuid, rules)
        print(f"{match_id}: {len(rules)} rules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
