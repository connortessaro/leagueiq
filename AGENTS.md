# AGENTS.md

LeagueIQ has two parts. A Python watcher (`live/`, `coach/`, `ingest/`, `storage/`) records games and writes reviews into `match_autopsy.db`. A Next.js dashboard (`ui/`) reads that file. [README.md](README.md) explains the product, the game flow, and the folder layout. This file covers how to work on the code.

Before you edit anything in `ui/`, read [ui/AGENTS.md](ui/AGENTS.md). It requires you to read the Next.js guides in `ui/node_modules/next/dist/docs/` first, because this Next.js version differs from older ones.

## Set up

```bash
uv sync
cp .env.example .env
cd ui && npm install
```

Put the LLM variables in `ui/.env.local` too. The dashboard does not read the root `.env`. The variables are listed in the README.

## Run

| Command | Does |
| --- | --- |
| `uv run leagueiq watch` | Starts the watcher. It exits with a message if another watcher holds `~/.leagueiq-watcher.lock`. |
| `uv run leagueiq ui` | Starts `npm run dev` in `ui/` on http://localhost:3000. |
| `uv run python scripts/import_history.py 'Name#Tagline' 50` | Imports past ranked games, then rebuilds features and rules. |
| `uv run python scripts/rebuild_features.py` | Recomputes features and rules for every stored game. It keeps the old values for a game that fails. |
| `uv run python scripts/backfill_timelines.py [db_path]` | Fetches and stores timelines for games that have none. `db_path` defaults to `match_autopsy.db` in the current folder, so run it from the repo root. |
| `uv run python scripts/backfill_raw_riot.py [db_path]` | Fetches and stores the raw Riot match and timeline JSON for stored games that lack it. It skips a game Riot cannot return and stops on a rejected key. Rerunning it fetches nothing for games already done. |
| `uv run python scripts/rebuild_from_raw.py [db_path]` | Rebuilds every derived table from the stored raw data, with no network call: the `matches` columns, `events` and timeline tables of each Riot game, the capture marks of each live game, then features and rules. A game that fails keeps its old rows and makes the script exit with 1. Rerunning it changes nothing. `db_path` defaults to `match_autopsy.db` in the current folder. |
| `uv run python scripts/fetch_item_catalog.py [db_path]` | Replaces the `item_catalog` table with the Summoner's Rift items of the newest Data Dragon version. It is the only script that calls Data Dragon. Run `rebuild_from_raw.py` after it so the item timing features use the new catalog. |
| `uv run python scripts/dump_live_api.py` | Saves the Live Client responses of a running game to `tests/fixtures/live/`. |
| `uv run python scripts/crawl_peers.py [--db peer_baseline.db] [--division III] [--players 400] [--match-ids 5] [--games 1500] [--dry-run]` | Lists NA Silver ranked solo players, then stores their recent ranked solo games of 15 minutes or more, all 10 players of each game, in a separate file with the same tables as `match_autopsy.db`. `--games` caps the games stored in one run. `--dry-run` prints the request budget and the minutes it needs, and sends nothing. Rerunning it continues where it stopped and fetches nothing it already has. It refuses `match_autopsy.db`. |
| `uv run python scripts/peer_report.py [--db peer_baseline.db] [--role BOTTOM] [--tier-label silver] [--compare-db match_autopsy.db]` | Prints the 25th percentile, median and 75th percentile of every feature for one role in the peer file, for winners and losers, the win rate by gold difference at 15 minutes, and a Jhin line once 30 Jhin games exist. `--compare-db` adds your medians beside them. It opens both files read-only. |

The peer crawler shares the Riot key limit with the watcher. It paces itself to 60 percent of the personal key limit (12 requests a second, 60 every two minutes), so a 1500 game crawl takes about two hours. Run one crawler at a time: two crawlers, or a crawler next to `backfill_raw_riot.py`, can together go over the limit.

## Check your work

Run all of these before you call work done.

| Command | Checks | Expected result |
| --- | --- | --- |
| `uv run pytest` | Python tests in `tests/` | All pass. |
| `uv run pyright` | Python types | 0 errors. |
| `uv run ruff check` | Python lint | "All checks passed!" |
| `uv run ruff format --check` | Python formatting. Run `uv run ruff format` to fix it. | Every file "already formatted". |
| `cd ui && npm test` | UI tests, `src/**/*.test.ts` | All pass. |
| `cd ui && npx next typegen && npx tsc --noEmit` | UI types. `typegen` writes the `PageProps` and `LayoutProps` types that the pages use. Without it, a clean clone reports 5 errors. | No output after `typegen`. |
| `cd ui && npm run lint` | ESLint | No errors or warnings. |
| `cd ui && npm run build` | Production build | Succeeds. |
| `cd ui && node scripts/check-contrast.mjs` | Color contrast of the tokens in `globals.css` | "0 below WCAG AA". Run it after any color change. |

Run one Python test with `uv run pytest tests/test_focus.py -k name`. Run one UI test file with `cd ui && npx vitest run src/lib/queries.test.ts`.

## Write the change

1. Fix a bug in two commits. First commit a failing test that reproduces it, then commit the fix. The history uses messages like "Add failing tests for diagnosing each death on the map".
2. Write a feature test-first when the logic is more than a few lines.
3. Test behavior. Do not write a test that reads CSS, markup, or copy as text.
4. Keep tests off the network and off the real database. Python tests use `tmp_path` for a database, `FakeRiotApi` from `tests/riot_fakes.py` for Riot calls, and `tests/timeline_fakes.py` for timelines. UI tests set `LEAGUEIQ_DB_PATH` to a temporary file.
5. Put UI logic in `ui/src/lib/` and test it there. Vitest runs `.ts` files only, so React components have no tests.

## Code style

- Write no comments, docstrings, or doc blocks in code. Name things by what they do.
- Python files import from the repo root, for example `import storage.db as db`. Type hints use `str | None`.
- UI files import with the `@/` alias for `ui/src`.
- Commit messages are one plain sentence in sentence case, with no prefix and no final period. Say what changed for the user, for example "Save the win or loss from the game's own end event".
- Branch from `main` and open a pull request. CI in `.github/workflows/ci.yml` runs every check above except the contrast check, on each pull request and each push to `main`. Run the checks yourself before you push.

## Change the database

- `storage/db.py` creates tables with `CREATE TABLE IF NOT EXISTS` in `init_db()`. There are no migration files.
- To add a column to an existing table, add an `_ensure_column` call in `init_db()`, for example `_ensure_column("matches", "level_at_10 INTEGER")`. It runs `ALTER TABLE` once.
- Every function in `storage/db.py` that writes carries `@in_transaction`, so it commits on its own. To make several writes succeed or fail together, wrap them in `with db.transaction():`. Do that for any new multi-step write, and make network calls before the block, not inside it.
- The watcher runs `init_db()` at startup. The dashboard opens the file read-only and cannot migrate, so start the watcher or run a script once after a schema change.
- After you change a feature or a rule, run `uv run python scripts/rebuild_features.py` so stored games match the new logic.

## Change a rule

`rules/registry.py` holds one `RuleFamily` per measured feature. A family has the scoring function, the drill names, and an optional live check. The live check is the function the watcher calls during a game. Add a new measured feature there, in `features/feature_builder.py`, and in a test.

## Deploy

LeagueIQ runs on one Mac. It has no hosted deploy. CI runs the checks and deploys nothing.

The background service is the `com.leagueiq.watcher` launchd job. It runs the `leagueiq` tool that `uv` installed in editable mode, so code changes apply after a restart without a reinstall.

Install the service the first time:

```bash
uv tool install --editable .
mkdir -p ~/.cache/leagueiq
sed "s|/Users/YOUR_USERNAME|$HOME|g" scripts/com.leagueiq.watcher.plist > ~/Library/LaunchAgents/com.leagueiq.watcher.plist
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.leagueiq.watcher.plist
```

Common tasks:

| Task | Command |
| --- | --- |
| Restart after a code change | `launchctl kickstart -k gui/$(id -u)/com.leagueiq.watcher` |
| Stop the service | `launchctl bootout gui/$(id -u)/com.leagueiq.watcher` |
| Check that it runs | `launchctl list \| rg leagueiq` |
| Read the log | `tail -f ~/.cache/leagueiq/watcher.log` |
| Apply a change to dependencies or packages in `pyproject.toml` | `uv tool install --editable --reinstall .`, then restart |

Rules for the service:

- Stop the service before you run `uv run leagueiq watch` by hand. The two share one lock file, and the second one exits.
- Do not restart the service while a game is running. The live capture is in memory, and a restart drops every snapshot taken before it, so the stored game lacks its early numbers.
- `scripts/com.leagueiq.autostart.plist` is the alternative. It opens a Terminal window with the watcher when the League client starts, and only when no `leagueiq watch` process is running. Loading both plists is harmless but pointless.

## Keep private

- Never commit `.env`, `ui/.env.local`, or `*.db`. `.gitignore` covers them.
- Never print a key from `.env` into a log or a message.
- Keep Riot IDs and PUUIDs away from the LLM. The dashboard chat hides the `accounts` table and every `puuid` column in `ui/src/lib/coach-tools.ts`. Keep that filter when you add a table or a column.
