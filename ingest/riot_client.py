import os
import time
from urllib.parse import quote

import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("RIOT_API_KEY") or ""
REQUEST_TIMEOUT_SECONDS = 10
RIOT_BASE_URL = "https://americas.api.riotgames.com"
NA_PLATFORM_BASE_URL = "https://na1.api.riotgames.com"
RANKED_SOLO_QUEUE_ID = 420
RATE_LIMIT_RETRIES = 5
DEFAULT_RETRY_SECONDS = 10
MAX_RETRY_WAIT_SECONDS = 120


class RiotError(Exception):
    pass


class RiotKeyRejected(RiotError):
    pass


class RiotNotFound(RiotError):
    pass


class RiotRateLimited(RiotError):
    pass


def retry_seconds(response) -> int:
    try:
        return int(response.headers.get("Retry-After", DEFAULT_RETRY_SECONDS))
    except ValueError:
        return DEFAULT_RETRY_SECONDS


def riot_get(path: str, base_url: str = RIOT_BASE_URL):
    for _ in range(RATE_LIMIT_RETRIES):
        response = requests.get(
            f"{base_url}{path}",
            headers={"X-RIOT-TOKEN": API_KEY},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        if response.status_code != 429:
            return riot_body(response, path)
        wait_seconds = retry_seconds(response)
        if wait_seconds > MAX_RETRY_WAIT_SECONDS:
            raise RiotRateLimited(
                f"Riot API asked to wait {wait_seconds} seconds for {path}"
            )
        time.sleep(wait_seconds)
    raise RiotRateLimited(f"Riot API kept rate limiting {path}")


def riot_body(response, path: str):
    if response.status_code in (401, 403):
        raise RiotKeyRejected(f"Riot API key rejected ({response.status_code})")
    if response.status_code == 404:
        raise RiotNotFound(f"Riot API has no data at {path}")
    if response.status_code != 200:
        raise RiotError(f"Riot API returned {response.status_code} for {path}")
    return response.json()


def fetch_puuid(gameName: str, tagLine: str) -> str:
    encoded_name = quote(gameName, safe="")
    encoded_tag = quote(tagLine, safe="")
    account = riot_get(
        f"/riot/account/v1/accounts/by-riot-id/{encoded_name}/{encoded_tag}"
    )
    return account["puuid"]


def fetch_match_ids(puuid: str, count: int = 20) -> list[str]:
    if count < 0 or count > 100:
        raise ValueError("Count must be between 0 and 100")
    return riot_get(f"/lol/match/v5/matches/by-puuid/{puuid}/ids?count={count}")


def fetch_ranked_solo_match_ids(puuid: str, count: int) -> list[str]:
    if count < 0 or count > 100:
        raise ValueError("Count must be between 0 and 100")
    return riot_get(
        f"/lol/match/v5/matches/by-puuid/{puuid}/ids"
        f"?queue={RANKED_SOLO_QUEUE_ID}&count={count}"
    )


def fetch_league_entries(tier: str, division: str, page: int = 1) -> list[dict]:
    return riot_get(
        f"/lol/league/v4/entries/RANKED_SOLO_5x5/{tier}/{division}?page={page}",
        base_url=NA_PLATFORM_BASE_URL,
    )


def fetch_match(matchId: str) -> dict:
    return riot_get(f"/lol/match/v5/matches/{matchId}")


def fetch_match_timeline(matchId: str) -> dict:
    return riot_get(f"/lol/match/v5/matches/{matchId}/timeline")
