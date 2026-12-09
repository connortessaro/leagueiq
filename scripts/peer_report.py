import argparse
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from report.peer_baseline import (
    PeerBaseline,
    Spread,
    build_peer_baseline,
    feature_medians,
    load_player_games,
)


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Print what peer players at one role look like."
    )
    parser.add_argument("--db", default="peer_baseline.db")
    parser.add_argument("--role", default="BOTTOM")
    parser.add_argument("--tier-label", default="silver")
    parser.add_argument("--compare-db")
    return parser.parse_args()


def open_read_only(path: str) -> sqlite3.Connection:
    if not Path(path).exists():
        raise SystemExit(f"No database at {path}")
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def show_number(value: float) -> str:
    if float(value).is_integer() or abs(value) >= 10:
        return f"{value:.0f}"
    return f"{value:.2f}"


def show_spread(spread: Spread | None) -> str:
    if spread is None:
        return "-"
    return (
        f"{show_number(spread.low_quarter)} / {show_number(spread.median)} / "
        f"{show_number(spread.high_quarter)} (n={spread.count})"
    )


def print_baseline(
    baseline: PeerBaseline, title: str, compare_medians: dict[str, float] | None
) -> None:
    print(title)
    if baseline.row_count == 0:
        print("No stored games for this role.")
        return
    print(
        f"Rests on {baseline.player_count} players in {baseline.game_count} games "
        f"({baseline.row_count} player games, "
        f"{baseline.wins / baseline.row_count:.0%} won)"
    )
    print()
    print("25th percentile / median / 75th percentile")
    header = f"{'feature':<28}{'everyone':<30}{'winners':<30}{'losers':<30}"
    if compare_medians is not None:
        header += "your median"
    print(header)
    for feature in baseline.features:
        line = (
            f"{feature.feature_name:<28}{show_spread(feature.everyone):<30}"
            f"{show_spread(feature.winners):<30}{show_spread(feature.losers):<30}"
        )
        if compare_medians is not None:
            mine = compare_medians.get(feature.feature_name)
            line += "-" if mine is None else show_number(mine)
        print(line)
    print()
    print("Win rate by gold difference at 15 minutes")
    for bucket in baseline.gold_buckets:
        win_rate = f"{bucket.wins / bucket.games:.0%} won" if bucket.games else "-"
        print(f"{bucket.label:<16}{bucket.games:>6} player games  {win_rate}")
    if baseline.jhin is not None:
        jhin = baseline.jhin
        medians = ", ".join(
            f"{name} {show_number(value)}" for name, value in jhin.medians.items()
        )
        print()
        print(
            f"Jhin only ({jhin.row_count} player games, "
            f"{jhin.wins / jhin.row_count:.0%} won), medians: {medians}"
        )


def main() -> int:
    arguments = parse_arguments()
    peer_rows = load_player_games(open_read_only(arguments.db), arguments.role)
    compare_medians = None
    if arguments.compare_db is not None:
        my_rows = load_player_games(
            open_read_only(arguments.compare_db), arguments.role
        )
        compare_medians = feature_medians(my_rows)
        print(
            f"Your {len(my_rows)} games at {arguments.role} from {arguments.compare_db}"
        )
    title = f"{arguments.tier_label.capitalize()} {arguments.role} players in {arguments.db}"
    print_baseline(build_peer_baseline(peer_rows), title, compare_medians)
    return 0


if __name__ == "__main__":
    sys.exit(main())
