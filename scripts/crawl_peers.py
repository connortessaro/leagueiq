import argparse
import contextlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import storage.db as db
import storage.peer_store as peer_store
from ingest.peer_crawl import CrawlPlan, call_budget, crawl_peers
from ingest.request_pacing import CRAWLER_SHARE_OF_KEY, RequestPacer

MAIN_DATABASE_NAME = "match_autopsy.db"


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Store ranked solo games of Silver players in a separate peer file."
    )
    parser.add_argument("--db", default="peer_baseline.db")
    parser.add_argument("--division", choices=["II", "III", "IV"], default="III")
    parser.add_argument("--players", type=int, default=400)
    parser.add_argument("--match-ids", type=int, default=5)
    parser.add_argument("--games", type=int, default=1500)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> int:
    arguments = parse_arguments()
    if Path(arguments.db).name == MAIN_DATABASE_NAME:
        print(f"Refusing to crawl into {MAIN_DATABASE_NAME}. Pick another --db file.")
        return 2
    plan = CrawlPlan(
        division=arguments.division,
        player_count=arguments.players,
        match_ids_per_player=arguments.match_ids,
        game_limit=arguments.games,
    )
    budget = call_budget(plan)
    print(
        f"Plan: Silver {plan.division}, up to {plan.player_count} players, "
        f"their last {plan.match_ids_per_player} ranked solo games, "
        f"at most {plan.game_limit} games stored, into {arguments.db}"
    )
    print(
        f"Call budget: at most {budget.requests} Riot requests, about "
        f"{budget.seconds / 60:.0f} minutes at {CRAWLER_SHARE_OF_KEY:.0%} "
        "of the personal key limit"
    )
    if arguments.dry_run:
        return 0

    db.open_connection(arguments.db)
    peer_store.init_peer_db()
    real_stdout = sys.stdout

    def say(line: str) -> None:
        print(line, file=real_stdout, flush=True)

    with open(os.devnull, "w") as discard, contextlib.redirect_stdout(discard):
        result = crawl_peers(plan, RequestPacer(), say)
    statuses = [status for status, _ in peer_store.match_statuses().values()]
    db.close_connection()

    print(
        f"This run: {result.stored} stored, {result.skipped} skipped, "
        f"{result.failed} failed, {result.requests} Riot requests"
    )
    print(
        f"Peer file: {statuses.count('stored')} games stored, "
        f"{statuses.count('known')} waiting, {statuses.count('skipped')} skipped, "
        f"{statuses.count('failed')} failed"
    )
    if result.stop_reason is not None:
        print(f"Stopped: {result.stop_reason}. Rerun to continue where it stopped.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
