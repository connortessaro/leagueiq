import ingest.peer_crawl as peer_crawl
from ingest.riot_client import RiotNotFound
from tests.riot_fakes import make_riot_match, make_riot_timeline

GAME_END_MS = 1_700_000_000_000


class FakePeerRiotApi:
    def __init__(self):
        self.league_pages: dict[tuple[str, str], list[list[dict]]] = {}
        self.match_ids_by_player: dict[str, list[str]] = {}
        self.matches: dict[str, dict] = {}
        self.requests: list[tuple] = []
        self.error: Exception | None = None

    def list_players(self, division: str, pages: list[list[str]]) -> None:
        self.league_pages[("SILVER", division)] = [
            [{"puuid": puuid, "tier": "SILVER", "rank": division} for puuid in page]
            for page in pages
        ]

    def publish(
        self,
        match_id: str,
        player_puuid: str,
        champion: str = "Jhin",
        duration_seconds: int = 1800,
        queue_id: int = 420,
    ) -> dict:
        match = make_riot_match(
            match_id, player_puuid, champion, GAME_END_MS, duration_seconds
        )
        match["info"]["queueId"] = queue_id
        self.matches[match_id] = match
        self.match_ids_by_player.setdefault(player_puuid, []).append(match_id)
        return match

    def fetch_league_entries(self, tier, division, page=1):
        self.record("league", tier, division, page)
        pages = self.league_pages.get((tier, division), [])
        return pages[page - 1] if page <= len(pages) else []

    def fetch_ranked_solo_match_ids(self, puuid, count):
        self.record("match ids", puuid, count)
        return self.match_ids_by_player.get(puuid, [])[:count]

    def fetch_match(self, match_id):
        self.record("match", match_id)
        if match_id not in self.matches:
            raise RiotNotFound(f"match {match_id} not found")
        return self.matches[match_id]

    def fetch_match_timeline(self, match_id):
        self.record("timeline", match_id)
        return make_riot_timeline(match_id)

    def record(self, *request) -> None:
        self.requests.append(request)
        if self.error is not None:
            raise self.error

    def install(self, monkeypatch) -> None:
        monkeypatch.setattr(
            peer_crawl, "fetch_league_entries", self.fetch_league_entries
        )
        monkeypatch.setattr(
            peer_crawl, "fetch_ranked_solo_match_ids", self.fetch_ranked_solo_match_ids
        )
        monkeypatch.setattr(peer_crawl, "fetch_match", self.fetch_match)
        monkeypatch.setattr(
            peer_crawl, "fetch_match_timeline", self.fetch_match_timeline
        )
