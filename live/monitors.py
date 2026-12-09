from rules.registry import family_for_rule


class GoalMonitor:
    def __init__(self, rule_name: str):
        self.rule_name = rule_name
        self.family = family_for_rule(rule_name)

    def check(
        self, game_time: float, me: dict, marks: list, death_events: int
    ) -> str | None:
        if self.family is None or self.family.live is None:
            return None
        return self.family.live(game_time, me, {"death_events": death_events})
