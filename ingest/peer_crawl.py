import math
from collections.abc import Callable
from dataclasses import dataclass

import storage.db as db
import storage.peer_store as peer_store
from features.rebuild import rebuild_match
from ingest.ingest_pipeline import MIN_GAME_SECONDS, format_match_rows, store_timeline
from ingest.request_pacing import RequestPacer, seconds_needed_for
from ingest.riot_client import (
    RANKED_SOLO_QUEUE_ID,
    RiotError,
    RiotKeyRejected,
    RiotRateLimited,
    fetch_league_entries,
    fetch_match,
    fetch_match_timeline,
    fetch_ranked_solo_match_ids,
)

TIER = "SILVER"
LEAGUE_PAGE_SIZE = 205


@dataclass(frozen=True)
class CrawlPlan:
    division: str = "III"
    player_count: int = 400
    match_ids_per_player: int = 5
    game_limit: int = 1500


@dataclass
class CrawlResult:
    stored: int = 0
    skipped: int = 0
    failed: int = 0
    requests: int = 0
    stop_reason: str | None = None


@dataclass(frozen=True)
class CallBudget:
    requests: int
    seconds: float


def call_budget(plan: CrawlPlan) -> CallBudget:
    games = min(plan.game_limit, plan.player_count * plan.match_ids_per_player)
    league_pages = math.ceil(plan.player_count / LEAGUE_PAGE_SIZE)
    players_needed = min(
        plan.player_count, math.ceil(games / plan.match_ids_per_player)
    )
    requests = league_pages + players_needed + 2 * games
    return CallBudget(requests, seconds_needed_for(requests))


def say_nothing(line: str) -> None:
    pass


def crawl_peers(
    plan: CrawlPlan, pacer: RequestPacer, say: Callable[[str], None] = say_nothing
) -> CrawlResult:
    crawler = PeerCrawler(plan, pacer, say)
    try:
        crawler.crawl()
    except RiotKeyRejected as error:
        crawler.result.stop_reason = f"Riot rejected the API key ({error})"
    except RiotRateLimited as error:
        crawler.result.stop_reason = f"Riot rate limited the crawl ({error})"
    return crawler.result


class PeerCrawler:
    def __init__(
        self, plan: CrawlPlan, pacer: RequestPacer, say: Callable[[str], None]
    ):
        self.plan = plan
        self.pacer = pacer
        self.say = say
        self.result = CrawlResult()

    def call_riot(self, fetch, *arguments):
        self.pacer.wait_for_turn()
        self.result.requests += 1
        return fetch(*arguments)

    def reached_game_limit(self) -> bool:
        return self.result.stored >= self.plan.game_limit

    def crawl(self) -> None:
        players = self.list_players()
        self.store_known_games()
        for puuid, match_ids_fetched in players:
            if self.reached_game_limit():
                return
            if match_ids_fetched:
                continue
            match_ids = self.call_riot(
                fetch_ranked_solo_match_ids, puuid, self.plan.match_ids_per_player
            )
            peer_store.save_match_ids(puuid, match_ids)
            self.store_known_games()

    def list_players(self) -> list[tuple[str, bool]]:
        division = self.plan.division
        while len(peer_store.listed_players(TIER, division)) < self.plan.player_count:
            pages = peer_store.league_pages_fetched(TIER, division)
            if 0 in pages:
                break
            next_page = len(pages) + 1
            entries = self.call_riot(fetch_league_entries, TIER, division, next_page)
            peer_store.save_league_page(TIER, division, next_page, entries)
        return peer_store.listed_players(TIER, division)[: self.plan.player_count]

    def store_known_games(self) -> None:
        for match_id in peer_store.known_match_ids():
            if self.reached_game_limit():
                return
            self.store_game(match_id)

    def store_game(self, match_id: str) -> None:
        try:
            match = self.call_riot(fetch_match, match_id)
            skip_reason = reason_to_skip(match)
            if skip_reason is not None:
                peer_store.set_match_status(match_id, "skipped", skip_reason)
                self.result.skipped += 1
                self.say(f"skipped {match_id}: {skip_reason}")
                return
            timeline = self.call_riot(fetch_match_timeline, match_id)
        except (RiotKeyRejected, RiotRateLimited):
            raise
        except RiotError as error:
            peer_store.set_match_status(match_id, "failed", str(error))
            self.result.failed += 1
            self.say(f"failed {match_id}: {error}")
            return
        save_game(match, timeline)
        self.result.stored += 1
        self.say(
            f"stored {match_id} ({self.result.stored} of {self.plan.game_limit}, "
            f"{self.result.requests} requests)"
        )


def reason_to_skip(match: dict) -> str | None:
    info = match["info"]
    if info["queueId"] != RANKED_SOLO_QUEUE_ID:
        return f"queue {info['queueId']} is not ranked solo"
    if info.get("gameDuration", 0) < MIN_GAME_SECONDS:
        return "shorter than 15 minutes"
    return None


def players_with_a_lane_opponent(match: dict) -> list[str]:
    participants = match["info"]["participants"]
    return [
        player["puuid"]
        for player in participants
        if player["teamPosition"]
        and any(
            other["teamId"] != player["teamId"]
            and other["teamPosition"] == player["teamPosition"]
            for other in participants
        )
    ]


def save_game(match: dict, timeline: dict) -> None:
    match_id = match["metadata"]["matchId"]
    player_puuids = players_with_a_lane_opponent(match)
    rows_by_player = [
        rows
        for rows in (
            format_match_rows(match, timeline, puuid) for puuid in player_puuids
        )
        if rows is not None
    ]
    with db.transaction():
        store_timeline(match, timeline)
        for formatted_match, events in rows_by_player:
            db.insert_match(formatted_match)
            for event in events:
                db.insert_event(event)
        for formatted_match, _ in rows_by_player:
            rebuild_match(match_id, formatted_match["puuid"])
        peer_store.set_match_status(match_id, "stored", None)
