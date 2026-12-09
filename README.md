# LeagueIQ

[![CI](https://github.com/connortessaro/leagueiq/actions/workflows/ci.yml/badge.svg)](https://github.com/connortessaro/leagueiq/actions/workflows/ci.yml)

LeagueIQ turns each League of Legends game you play into one drill for the next game.

After a game it reads the match timeline, finds the habit that cost you most, and asks an LLM to write a short review. In your next game it watches your live stats against that drill and sends a macOS notification when you slip. After that game it grades the drill: accomplished, not accomplished, or unknown.

Most post-game tools show KDA, damage, and CS. LeagueIQ looks at when and how you died, then follows one habit at a time.

## How a game flows

1. The watcher polls the League Live Client API every 5 seconds. While you play, it saves a snapshot every 30 seconds and records the win or loss from the game's own end event.
2. About 30 seconds after the game ends, the watcher stores the game. Games under 15 minutes are dropped.
3. If `RIOT_API_KEY` is set, the watcher looks up the finished game in the Riot API for up to 15 minutes. It retries every 30 seconds. If Riot never returns the game, it reviews the live capture instead. If the Riot account lookup fails at startup, the watcher retries every minute between games.
4. The watcher turns the timeline into numbers (levels and CS at 10 minutes, vision, deaths, where and how each death happened) and scores them against the rules in `rules/`.
5. It grades the drill you were working on.
6. It picks the next drill. The main problem is your most common death pattern over your last 10 Riot games: dying in lane, alone, outnumbered, in a teamfight, or in an even fight. If this game has no finding for that pattern, the LLM picks one finding from the game.
7. The LLM writes the review. The review and the new drill go into the database.
8. During the next game, the live monitor checks the open drill and sends a notification. It sends at most 4 per game, at least 180 seconds apart.

## Requirements

- macOS. Notifications use `osascript`, and the background service uses `launchd`.
- [uv](https://docs.astral.sh/uv/) and Python 3.10 or newer.
- Node.js 20.9 or newer and npm, for the dashboard.
- An LLM API key for an OpenAI-compatible endpoint. The default is the [Vercel AI Gateway](https://vercel.com/docs/ai-gateway).
- A Riot API key from [developer.riotgames.com](https://developer.riotgames.com/). Optional. Without it the watcher reviews from the live capture only, and history import does not work.

## Set up

1. Install the Python dependencies.

	```bash
	uv sync
	```

2. Create the environment file and fill it in.

	```bash
	cp .env.example .env
	```

3. Install the dashboard dependencies.

	```bash
	cd ui && npm install
	```

4. Create `ui/.env.local` with `LLM_API_KEY`, `LLM_BASE_URL`, and `LEAGUEIQ_LIVE_MODEL`. The dashboard does not read the root `.env`.

## Environment variables

| Variable | Needed by | Default | Meaning |
| --- | --- | --- | --- |
| `RIOT_ID` | watcher | none | Your Riot ID, written `Name#Tagline`. |
| `RIOT_API_KEY` | watcher, history import | none | Riot API key. Riot rejects an expired key, and the watcher prints a message when that happens. |
| `LLM_API_KEY` | watcher, dashboard | none | Key for the LLM endpoint. Reviews fail without it. |
| `LLM_BASE_URL` | watcher, dashboard | `https://ai-gateway.vercel.sh/v1` | OpenAI-compatible endpoint. |
| `LEAGUEIQ_MODEL` | watcher | `anthropic/claude-haiku-4.5` | Model that writes the post-game review. |
| `LEAGUEIQ_LIVE_MODEL` | dashboard | `glm-5.3-flash` | Model behind the Coach chat and the Patterns page. |
| `LEAGUEIQ_DB_PATH` | dashboard | `../match_autopsy.db` | Overrides the database file the dashboard reads. |

## Run

Start the watcher before you queue for a game.

```bash
uv run leagueiq watch
```

Start the dashboard in a second terminal. It serves on http://localhost:3000.

```bash
uv run leagueiq ui
```

The dashboard reads `match_autopsy.db`. The watcher creates that file when it starts with `RIOT_ID` set. Until the file exists, every dashboard page shows "This page did not load".

Only one watcher runs at a time. A second one prints "Another watcher is already running."

### Import past games

This stores your recent ranked solo games, then rebuilds features and rules for every stored game.

```bash
uv run python scripts/import_history.py 'Name#Tagline' 50
```

### Run the watcher in the background

`scripts/com.leagueiq.watcher.plist` runs `leagueiq watch` at login and restarts it if it stops. Its paths read `/Users/YOUR_USERNAME/...` and assume the repo sits at `~/leagueiq`. Replace `YOUR_USERNAME` with your macOS user name, and change the `WorkingDirectory` if the repo is somewhere else.

The other file, `scripts/com.leagueiq.autostart.plist`, opens a Terminal window with the watcher when the League client starts. It starts a watcher only when none is running, so you need only one of the two. [AGENTS.md](AGENTS.md) has the install commands for the first one.

## Dashboard pages

| Page | Shows |
| --- | --- |
| Overview | The drill for your next game, your last game, and its coach review. |
| Matches | Every stored game. A match page lists what cost the game and what went fine, shows the coach review, and links to a map of each death with a diagnosis. |
| Drills | Each drill, when you set it, and its grade in each later game. |
| Patterns | Your main problem, rules that repeat across recent games, and an LLM coaching summary. |
| Coach | A chat that reads your matches, deaths, drills, and any stored table. |

## Project layout

```
main.py          command line entry: watch, ui
live/            Live Client polling, game capture, game end detection, the watch loop
ingest/          Riot API client, match import, live game merging
features/        numbers derived from a match timeline
analysis/        death pattern diagnosis from kill events and player positions
rules/           rule scoring and the table that links rules to drills
coach/           drill grading, main problem, LLM review
storage/         SQLite schema and queries (match_autopsy.db)
report/          text report for one match
scripts/         one-off tools and the launchd files
tests/           pytest suite
ui/              Next.js dashboard
```

## Data

Everything lives in `match_autopsy.db` in the repo root. The file is ignored by git. The dashboard opens it read-only. Only the watcher and the scripts write to it.

## Tests

```bash
uv run pytest
cd ui && npm test
```

## License

MIT. See [LICENSE](LICENSE).

LeagueIQ isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc.
