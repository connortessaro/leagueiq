
from dataclasses import dataclass, field

OBJECTIVE_EVENT_NAMES = {
    "DragonKill": "dragon",
    "BaronKill": "Baron",
    "HeraldKill": "Rift Herald",
    "TurretKilled": "tower",
}


@dataclass
class GameEvent:
    event_id: int
    name: str
    time: float
    details: dict = field(default_factory=dict)

    def describe(self) -> str:
        killer = self.details.get("KillerName")
        victim = self.details.get("VictimName")
        if self.name == "ChampionKill" and killer and victim:
            return f"{self.time:.0f}s: {killer} killed {victim}"
        if self.name in OBJECTIVE_EVENT_NAMES:
            label = OBJECTIVE_EVENT_NAMES[self.name]
            if killer:
                return f"{self.time:.0f}s: {killer} took {label}"
            return f"{self.time:.0f}s: {label} fell"
        return f"{self.time:.0f}s: {self.name}"


def parse_events(payload: dict | None) -> list[GameEvent]:
    if not payload:
        return []
    events = []
    for raw in payload.get("Events") or []:
        events.append(
            GameEvent(
                event_id=int(raw.get("EventID", 0)),
                name=raw.get("EventName", "Unknown"),
                time=float(raw.get("EventTime", 0.0)),
                details={
                    key: value
                    for key, value in raw.items()
                    if key not in ("EventID", "EventName", "EventTime")
                },
            )
        )
    return events


def parse_active_player_name(payload) -> str | None:
    if isinstance(payload, str) and payload:
        return payload
    return None


class EventTracker:

    def __init__(self):
        self.seen_ids: set[int] = set()

    def add_new_events(self, events: list[GameEvent]) -> list[GameEvent]:
        new_events = [event for event in events if event.event_id not in self.seen_ids]
        self.seen_ids.update(event.event_id for event in events)
        return new_events
