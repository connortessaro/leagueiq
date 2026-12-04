import argparse
import subprocess
from pathlib import Path

from dotenv import load_dotenv

from live.watch_loop import run_headless

load_dotenv()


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
        choices=["watch", "ui"],
        help=(
            "watch: headless watcher, streams games into the DB (default). "
            "ui: Next.js UI dev server"
        ),
    )
    return parser


def main():
    args = build_parser().parse_args()

    if args.command == "ui":
        run_ui()
    else:
        run_headless()


if __name__ == "__main__":
    main()
