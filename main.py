import argparse
import os
import subprocess
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from coach.loop import process_finished_match
from features.feature_builder import build_features
from ingest.ingest_pipeline import ingest_account, ingest_matches
from live.watch_loop import run_headless
from report.report_builder import build_match_report
from rules.rules_engine import evaluate_rules
import storage.db as db

DEFAULT_DB_PATH = os.path.join(os.path.dirname(__file__), "match_autopsy.db")
DASHBOARD_URL = "http://localhost:8501"


def run_browse():
    riot_id = input("Enter Riot ID (format: Name#Tagline): \n")

    if "#" not in riot_id:
        print("Invalid Riot ID format. Please use the format Name#Tagline.")
        return

    db.open_connection(DEFAULT_DB_PATH)
    db.init_db()

    gameName, tagLine = riot_id.split("#")

    puuid = ingest_account(gameName, tagLine)

    count_input = input(
        "How many recent matches would you like to ingest? (Default is 20): \n"
    )
    ingest_matches(puuid, int(count_input) if count_input.strip() else 20)

    index = 0
    match_ids: list[str] = db.get_match_ids_by_puuid(puuid)
    if not match_ids:
        print("No matches stored yet. Play a game or backfill through this menu.")
        db.close_connection()
        return

    while True:
        print(f"Displaying match {index + 1} of {len(match_ids)}")
        match_id = match_ids[index]
        build_features(match_id, puuid)

        rules = evaluate_rules(match_id, puuid)

        match_summary = db.get_match(match_id, puuid)
        if match_summary is None:
            index = min(index + 1, len(match_ids) - 1)
            continue
        isWin = match_summary["win"]

        report = build_match_report(rules, isWin)
        print(report + "\n")
        cmd = input(
            "Type 'n' for next match, 'p' for previous match, or 'q' to quit: \n"
        ).lower()

        if cmd == "n" and index < len(match_ids) - 1:
            index += 1
        if cmd == "p" and index > 0:
            index -= 1
        if cmd == "q":
            print("Exiting the program.")
            db.close_connection()
            break


def run_ui():
    ui_dir = Path(__file__).resolve().parent / "ui"
    subprocess.run(["npm", "run", "dev"], cwd=ui_dir)


def build_parser():
    parser = argparse.ArgumentParser(
        description="League of Legends match autopsy and coaching loop"
    )
    parser.add_argument(
        "command",
        nargs="?",
        default="watch",
        choices=["browse", "watch", "ui"],
        help=(
            "watch: headless watcher, streams games into the DB (default). "
            "browse: backfill past matches through the Riot API. "
            "ui: Next.js UI dev server"
        ),
    )
    return parser


def main():
    args = build_parser().parse_args()

    if args.command == "watch":
        run_headless()
    elif args.command == "ui":
        run_ui()
    else:
        run_browse()


if __name__ == "__main__":
    main()
