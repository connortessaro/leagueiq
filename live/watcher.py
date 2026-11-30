
IN_GAME = "in_game"
IDLE = "idle"
DEAD_POLL_LIMIT = 6


class GameFinished:
    def __init__(self, match_id: str | None):
        self.match_id = match_id


class GameWatcher:
    def __init__(self):
        self.state = IDLE
        self.current_match_id = None
        self.dead_polls = 0

    def on_poll(self, game_data: dict | None) -> GameFinished | None:
        game_running = (
            game_data is not None
            and bool((game_data.get("gameData") or {}).get("gameMode"))
        )

        if game_running and game_data is not None:
            match_id = game_data.get("matchId")
            if match_id and not self.current_match_id:
                self.current_match_id = str(match_id)

        if self.state == IDLE:
            if game_running:
                self.state = IN_GAME
                self.dead_polls = 0
            return None

        if game_running:
            self.dead_polls = 0
            return None
        self.dead_polls += 1
        if self.dead_polls < DEAD_POLL_LIMIT:
            return None
        finished = GameFinished(self.current_match_id)
        self.state = IDLE
        self.current_match_id = None
        self.dead_polls = 0
        return finished
