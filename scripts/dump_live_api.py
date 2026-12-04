
import json
import sys
from pathlib import Path

from live import live_client

ENDPOINTS = {
    "allgamedata": live_client.get_live_game,
    "playerlist": live_client.get_playerlist,
    "activeplayer": live_client.get_active_player,
    "activeplayername": lambda: live_client.get_live_game(
        f"{live_client.LIVE_CLIENT_URL}/activeplayername"
    ),
    "eventdata": lambda: live_client.get_live_game(
        f"{live_client.LIVE_CLIENT_URL}/eventdata"
    ),
}

FIXTURE_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "live"


def main() -> int:
    FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    saved = 0
    for name, fetch in ENDPOINTS.items():
        payload = fetch()
        if payload is None:
            print(f"{name}: no data")
            continue
        path = FIXTURE_DIR / f"{name}.json"
        path.write_text(json.dumps(payload, indent=2))
        print(f"{name}: wrote {path}")
        saved += 1
    if saved == 0:
        print("No game running; start one and rerun.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
