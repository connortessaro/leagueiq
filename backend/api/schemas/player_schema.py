"""Schema placeholders for LeagueIQ API."""

from dataclasses import dataclass


@dataclass
class AnalyzePlayerRequest:
    """Request payload for POST /analyze-player."""

    summoner: str
    region: str
