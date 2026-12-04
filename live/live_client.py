
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

LIVE_CLIENT_URL = "https://127.0.0.1:2999/liveclientdata"


def get_live_game(url: str = f"{LIVE_CLIENT_URL}/allgamedata") -> dict | None:
    try:
        response = requests.get(url, verify=False, timeout=3)
    except requests.RequestException:
        return None
    if response.status_code != 200:
        return None
    try:
        return response.json()
    except requests.JSONDecodeError:
        return None


def get_playerlist() -> list[dict]:
    data = get_live_game(f"{LIVE_CLIENT_URL}/playerlist")
    return data if isinstance(data, list) else []


def get_active_player() -> dict | None:
    return get_live_game(f"{LIVE_CLIENT_URL}/activeplayer")


def get_active_player_name() -> str | None:
    name = get_live_game(f"{LIVE_CLIENT_URL}/activeplayername")
    return name if isinstance(name, str) else None


def get_event_data() -> dict | None:
    return get_live_game(f"{LIVE_CLIENT_URL}/eventdata")
