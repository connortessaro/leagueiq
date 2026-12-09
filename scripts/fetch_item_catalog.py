import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import requests

import storage.db as db
from ingest.item_catalog import format_item_catalog

DATA_DRAGON_URL = "https://ddragon.leagueoflegends.com"


def get_json(url: str):
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    return response.json()


def main() -> int:
    database_path = sys.argv[1] if len(sys.argv) > 1 else "match_autopsy.db"
    newest_version = get_json(f"{DATA_DRAGON_URL}/api/versions.json")[0]
    item_json = get_json(f"{DATA_DRAGON_URL}/cdn/{newest_version}/data/en_US/item.json")
    rows = format_item_catalog(item_json)
    db.open_connection(database_path)
    db.init_db()
    db.replace_item_catalog(rows)
    db.close_connection()
    print(
        f"Stored {len(rows)} Summoner's Rift items from Data Dragon {newest_version}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
