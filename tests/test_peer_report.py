import runpy
import sqlite3
from pathlib import Path

import pytest

import storage.db as db
import storage.peer_store as peer_store
from ingest.peer_crawl import CrawlPlan, crawl_peers
from ingest.request_pacing import RequestPacer
from report.peer_baseline import (
    HEADLINE_FEATURES,
    PlayerGame,
    Spread,
    build_peer_baseline,
    feature_medians,
    load_player_games,
)
from tests.peer_fakes import FakePeerRiotApi
from tests.riot_fakes import OPPONENT_PUUID

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def player_game(match_id, puuid, win, champion="Jhin", **features):
    return PlayerGame(match_id, puuid, champion, win, features)


def test_each_feature_is_spread_into_winners_and_losers():
    rows = [
        player_game(f"NA1_{cs}", "a", True, cs_at_10=cs) for cs in (60, 70, 80, 90, 100)
    ] + [player_game(f"NA1_{cs}", "b", False, cs_at_10=cs) for cs in (40, 50, 60)]
    cs_at_10 = build_peer_baseline(rows).features[0]
    assert cs_at_10.feature_name == "cs_at_10"
    assert cs_at_10.winners == Spread(
        count=5, low_quarter=70, median=80, high_quarter=90
    )
    assert cs_at_10.losers == Spread(
        count=3, low_quarter=45, median=50, high_quarter=55
    )


def test_baseline_counts_players_and_games_it_rests_on():
    rows = [
        player_game("NA1_1", "a", True, cs_at_10=70),
        player_game("NA1_1", "b", False, cs_at_10=60),
        player_game("NA1_2", "a", False, cs_at_10=50),
    ]
    baseline = build_peer_baseline(rows)
    assert (baseline.player_count, baseline.game_count) == (2, 2)


def test_named_features_come_first_then_every_other_feature_present():
    rows = [
        player_game(
            "NA1_1",
            "a",
            True,
            vision_score_per_min=1.0,
            deaths_before_14_min=1,
            cs_at_10=70,
            deaths_per_10_min=2.0,
            kill_participation=0.5,
            gold_diff_at_15=100,
        )
    ]
    names = [feature.feature_name for feature in build_peer_baseline(rows).features]
    assert names == [*HEADLINE_FEATURES, "deaths_before_14_min"]


def test_win_rate_by_gold_difference_at_15():
    diffs_and_wins = [
        (1500, True),
        (1000, True),
        (300, True),
        (0, False),
        (-200, False),
        (-1000, True),
        (-1500, False),
    ]
    rows = [
        player_game(f"NA1_{index}", "a", won, gold_diff_at_15=diff)
        for index, (diff, won) in enumerate(diffs_and_wins)
    ]
    buckets = build_peer_baseline(rows).gold_buckets
    assert [(bucket.games, bucket.wins) for bucket in buckets] == [
        (2, 2),
        (2, 1),
        (1, 0),
        (2, 1),
    ]


def test_jhin_line_needs_thirty_jhin_rows():
    jhin_rows = [
        player_game(f"NA1_{index}", "a", index % 2 == 0, cs_at_10=60 + index)
        for index in range(29)
    ]
    ezreal_row = player_game("NA1_EZ", "b", True, champion="Ezreal", cs_at_10=90)
    assert build_peer_baseline(jhin_rows + [ezreal_row]).jhin is None
    extra_jhin = player_game("NA1_29", "a", False, cs_at_10=89)
    jhin = build_peer_baseline(jhin_rows + [extra_jhin, ezreal_row]).jhin
    assert jhin is not None
    assert jhin.row_count == 30
    assert jhin.wins == 15
    assert jhin.medians["cs_at_10"] == 74.5


def test_feature_medians_give_the_middle_value_of_each_feature():
    rows = [
        player_game("NA1_1", "me", True, cs_at_10=50, kill_participation=0.4),
        player_game("NA1_2", "me", False, cs_at_10=70),
        player_game("NA1_3", "me", False, cs_at_10=90, kill_participation=0.6),
    ]
    assert feature_medians(rows) == {"cs_at_10": 70, "kill_participation": 0.5}


class FakeClock:
    def __init__(self):
        self.seconds = 0.0

    def now(self) -> float:
        return self.seconds

    def sleep(self, seconds: float) -> None:
        self.seconds += seconds


def crawl_two_games(path: str, monkeypatch) -> None:
    riot = FakePeerRiotApi()
    riot.install(monkeypatch)
    riot.list_players("III", [["silver-a"]])
    riot.publish("NA1_1", "silver-a")
    support_game = riot.publish("NA1_2", "silver-a")
    for player in support_game["info"]["participants"]:
        player["teamPosition"] = "UTILITY"
    db.open_connection(path)
    peer_store.init_peer_db()
    clock = FakeClock()
    crawl_peers(CrawlPlan(), RequestPacer(now=clock.now, sleep=clock.sleep))
    db.close_connection()


def open_read_only(path: str) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def test_role_comes_from_the_team_position_of_the_match(tmp_path, monkeypatch):
    path = str(tmp_path / "peers.db")
    crawl_two_games(path, monkeypatch)
    rows = load_player_games(open_read_only(path), "BOTTOM")
    assert sorted((row.match_id, row.puuid) for row in rows) == [
        ("NA1_1", OPPONENT_PUUID),
        ("NA1_1", "silver-a"),
    ]
    assert all(row.features["cs_at_10"] == 80 for row in rows)
    assert all(row.champion_name for row in rows)


def run_script(name: str, arguments: list[str]) -> int:
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("sys.argv", [name, *arguments])
        with pytest.raises(SystemExit) as exit_info:
            runpy.run_path(str(SCRIPTS / name), run_name="__main__")
    return int(exit_info.value.code or 0)


def test_report_reads_the_compare_file_without_changing_it(tmp_path, monkeypatch):
    peer_path = str(tmp_path / "peers.db")
    compare_path = tmp_path / "mine.db"
    crawl_two_games(peer_path, monkeypatch)
    crawl_two_games(str(compare_path), monkeypatch)
    compare_bytes = compare_path.read_bytes()
    exit_code = run_script(
        "peer_report.py", ["--db", peer_path, "--compare-db", str(compare_path)]
    )
    assert exit_code == 0
    assert compare_path.read_bytes() == compare_bytes


def test_crawl_dry_run_sends_no_request_and_creates_no_file(tmp_path, monkeypatch):
    riot = FakePeerRiotApi()
    riot.install(monkeypatch)
    path = tmp_path / "peers.db"
    assert run_script("crawl_peers.py", ["--db", str(path), "--dry-run"]) == 0
    assert riot.requests == []
    assert not path.exists()


def test_crawl_script_refuses_the_main_database(tmp_path, monkeypatch):
    riot = FakePeerRiotApi()
    riot.install(monkeypatch)
    path = tmp_path / "match_autopsy.db"
    assert run_script("crawl_peers.py", ["--db", str(path)]) != 0
    assert riot.requests == []
    assert not path.exists()


def test_crawl_script_stores_games_into_the_peer_file(tmp_path, monkeypatch):
    riot = FakePeerRiotApi()
    riot.install(monkeypatch)
    riot.list_players("III", [["silver-a"]])
    riot.publish("NA1_1", "silver-a")
    path = str(tmp_path / "peers.db")
    assert run_script("crawl_peers.py", ["--db", path, "--games", "1"]) == 0
    rows = load_player_games(open_read_only(path), "BOTTOM")
    assert len(rows) == 2
