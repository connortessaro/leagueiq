import contextlib
import functools
import json
import sqlite3
import threading
import time

from storage.raw_payload import pack, unpack


connect: sqlite3.Connection | None = None
cursor: sqlite3.Cursor | None = None
_db_lock = threading.RLock()
_open_transactions = 0


def _conn() -> sqlite3.Connection:
    assert connect is not None, "call open_connection() first"
    return connect


def _cur() -> sqlite3.Cursor:
    assert cursor is not None, "call open_connection() first"
    return cursor


def locked(func):

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        with _db_lock:
            return func(*args, **kwargs)

    return wrapper


@contextlib.contextmanager
def transaction():
    global _open_transactions
    with _db_lock:
        is_outermost = _open_transactions == 0
        savepoint = f"nested_{_open_transactions}"
        _cur().execute("BEGIN" if is_outermost else f"SAVEPOINT {savepoint}")
        _open_transactions += 1
        try:
            yield
            if is_outermost:
                _conn().commit()
            else:
                _cur().execute(f"RELEASE {savepoint}")
        except BaseException:
            if is_outermost:
                _conn().rollback()
            else:
                _cur().execute(f"ROLLBACK TO {savepoint}")
                _cur().execute(f"RELEASE {savepoint}")
            raise
        finally:
            _open_transactions -= 1


def in_transaction(func):

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        with transaction():
            return func(*args, **kwargs)

    return wrapper


@locked
def open_connection(path: str = "match_autopsy.db"):
    global connect, cursor
    if connect is not None:
        connect.close()
    connect = sqlite3.connect(path, check_same_thread=False)
    cursor = _conn().cursor()


@locked
def close_connection():
    _conn().close()


@locked
def _ensure_column(table: str, column_def: str):
    column_name = column_def.split()[0]
    existing = {
        row[1] for row in _cur().execute(f"PRAGMA table_info({table})").fetchall()
    }
    if column_name not in existing:
        _cur().execute(f"ALTER TABLE {table} ADD COLUMN {column_def}")
        _conn().commit()


@locked
def init_db():
    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS accounts (
        puuid TEXT PRIMARY KEY,
        riot_id TEXT,
        tag_line TEXT
    )
    """
    )

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS matches (
        match_id TEXT PRIMARY KEY,
        puuid TEXT NOT NULL,
        match_date LONG,
        game_duration INTEGER,
        champion_name TEXT,
        assists INTEGER,
        deaths INTEGER,
        gold_earned INTEGER,
        kills INTEGER,
        vision_score INTEGER,
        role TEXT,
        lane_minions_killed INTEGER,
        jungle_minions_killed INTEGER,
        kill_participation FLOAT,
        game_cs_per_minute FLOAT,
        total_damage_dealt_to_champions INTEGER,
        win BOOLEAN,
        gold_at_10 INTEGER,
        cs_at_10 INTEGER,
        xp_at_10 INTEGER,
        gold_diff_at_15 INTEGER,
        level_at_10 INTEGER,
        FOREIGN KEY (puuid) REFERENCES accounts(puuid)
    )
    """
    )
    _ensure_column("matches", "level_at_10 INTEGER")

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS events (
        match_id TEXT NOT NULL,
        puuid TEXT NOT NULL,
        participant_id INTEGER NOT NULL,
        timestamp INTEGER NOT NULL,
        event_type TEXT NOT NULL,
        FOREIGN KEY (match_id) REFERENCES matches(match_id),
        FOREIGN KEY (puuid) REFERENCES accounts(puuid)
    )
    """
    )

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS features (
        match_id TEXT NOT NULL,
        puuid TEXT NOT NULL,
        feature_name TEXT NOT NULL,
        feature_value FLOAT NOT NULL,
        FOREIGN KEY (match_id) REFERENCES matches(match_id),
        FOREIGN KEY (puuid) REFERENCES accounts(puuid)
    )
    """
    )

    _conn().commit()

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS focus_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        match_id TEXT,
        rule_name TEXT NOT NULL,
        text TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'open',
        checked_match_id TEXT,
        created_at INTEGER,
        FOREIGN KEY (match_id) REFERENCES matches(match_id)
    )
    """
    )

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS match_rules (
        match_id TEXT,
        puuid TEXT,
        rule_name TEXT,
        severity INTEGER,
        PRIMARY KEY (match_id, puuid, rule_name)
    )
    """
    )

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS reviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        match_id TEXT UNIQUE,
        review TEXT NOT NULL,
        focus_rule TEXT,
        focus_text TEXT,
        coach_lines TEXT,
        created_at INTEGER
    )
    """
    )

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS live_tips (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        match_id TEXT,
        game_time_seconds REAL,
        summary TEXT NOT NULL,
        tip TEXT NOT NULL,
        created_at INTEGER
    )
    """
    )

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS capture_marks (
        session_key TEXT,
        bucket INTEGER,
        puuid TEXT,
        game_time REAL,
        level INTEGER,
        cs INTEGER,
        gold REAL,
        kills INTEGER,
        deaths INTEGER,
        assists INTEGER,
        opponent_gold REAL,
        created_at INTEGER,
        PRIMARY KEY (session_key, bucket)
    )
    """
    )

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS match_participants (
        match_id TEXT NOT NULL,
        participant_id INTEGER NOT NULL,
        puuid TEXT,
        team_id INTEGER,
        champion_name TEXT,
        team_position TEXT,
        PRIMARY KEY (match_id, participant_id)
    )
    """
    )

    _cur().execute("DROP TABLE IF EXISTS timeline_positions")

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS participant_frames (
        match_id TEXT NOT NULL,
        minute INTEGER NOT NULL,
        participant_id INTEGER NOT NULL,
        x INTEGER,
        y INTEGER,
        current_gold INTEGER,
        level INTEGER,
        health INTEGER,
        health_max INTEGER,
        move_speed INTEGER,
        jungle_cs INTEGER,
        PRIMARY KEY (match_id, minute, participant_id)
    )
    """
    )

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS ward_events (
        match_id TEXT NOT NULL,
        timestamp INTEGER NOT NULL,
        participant_id INTEGER NOT NULL,
        ward_type TEXT
    )
    """
    )

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS item_purchases (
        match_id TEXT NOT NULL,
        timestamp INTEGER NOT NULL,
        participant_id INTEGER NOT NULL,
        item_id INTEGER NOT NULL
    )
    """
    )

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS towers_destroyed (
        match_id TEXT NOT NULL,
        timestamp INTEGER NOT NULL,
        team_id INTEGER NOT NULL,
        lane TEXT NOT NULL,
        tower_type TEXT NOT NULL,
        x INTEGER,
        y INTEGER
    )
    """
    )

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS champion_kills (
        match_id TEXT NOT NULL,
        timestamp INTEGER NOT NULL,
        killer_id INTEGER,
        victim_id INTEGER NOT NULL,
        assisting_ids TEXT NOT NULL,
        x INTEGER,
        y INTEGER,
        PRIMARY KEY (match_id, timestamp, victim_id)
    )
    """
    )

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS item_catalog (
        item_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        total_gold INTEGER NOT NULL,
        tags TEXT NOT NULL,
        builds_into_count INTEGER NOT NULL,
        depth INTEGER,
        version TEXT NOT NULL
    )
    """
    )

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS raw_riot_payloads (
        match_id TEXT NOT NULL,
        kind TEXT NOT NULL,
        payload BLOB NOT NULL,
        stored_at INTEGER NOT NULL,
        PRIMARY KEY (match_id, kind)
    )
    """
    )

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS raw_live_snapshots (
        session_key INTEGER NOT NULL,
        game_time_ms INTEGER NOT NULL,
        payload BLOB NOT NULL,
        PRIMARY KEY (session_key, game_time_ms)
    )
    """
    )

    _cur().execute(
        """
    CREATE TABLE IF NOT EXISTS raw_live_events (
        session_key INTEGER NOT NULL,
        event_id INTEGER NOT NULL,
        payload TEXT NOT NULL,
        PRIMARY KEY (session_key, event_id)
    )
    """
    )

    _conn().commit()


@locked
def account_exists(puuid: str) -> bool:
    _cur().execute("SELECT 1 FROM accounts WHERE puuid = ?", (puuid,))
    return _cur().fetchone() is not None


@locked
def get_riot_id(puuid: str) -> str | None:
    _cur().execute("SELECT riot_id, tag_line FROM accounts WHERE puuid = ?", (puuid,))
    row = _cur().fetchone()
    if row is None or None in row:
        return None
    return f"{row[0]}#{row[1]}"


@in_transaction
def insert_account(puuid: str, gameName: str, tagLine: str):
    _cur().execute(
        "INSERT INTO accounts (puuid, riot_id, tag_line) VALUES (?, ?, ?)",
        (puuid, gameName, tagLine),
    )


MATCH_COLUMNS = (
    "match_id",
    "puuid",
    "match_date",
    "game_duration",
    "champion_name",
    "assists",
    "deaths",
    "gold_earned",
    "kills",
    "vision_score",
    "role",
    "lane_minions_killed",
    "jungle_minions_killed",
    "kill_participation",
    "game_cs_per_minute",
    "total_damage_dealt_to_champions",
    "win",
    "gold_at_10",
    "cs_at_10",
    "xp_at_10",
    "gold_diff_at_15",
    "level_at_10",
)


@in_transaction
def insert_match(match: dict):
    columns = ", ".join(MATCH_COLUMNS)
    placeholders = ", ".join("?" for _ in MATCH_COLUMNS)
    _cur().execute(
        f"INSERT INTO matches ({columns}) VALUES ({placeholders})",
        tuple(match.get(column) for column in MATCH_COLUMNS),
    )


@in_transaction
def update_match(match: dict):
    columns = [column for column in MATCH_COLUMNS if column not in ("match_id", "puuid")]
    assignments = ", ".join(f"{column} = ?" for column in columns)
    _cur().execute(
        f"UPDATE matches SET {assignments} WHERE match_id = ? AND puuid = ?",
        (*(match.get(column) for column in columns), match["match_id"], match["puuid"]),
    )


@in_transaction
def replace_events(match_id: str, puuid: str, events: list[dict]):
    _cur().execute(
        "DELETE FROM events WHERE match_id = ? AND puuid = ?", (match_id, puuid)
    )
    for event in events:
        insert_event(event)


@in_transaction
def insert_event(event: dict):
    _cur().execute(
        "INSERT INTO events (match_id, puuid, timestamp, event_type, participant_id) VALUES (?, ?, ?, ?, ?)",
        (
            event["match_id"],
            event["puuid"],
            event["timestamp"],
            event["event_type"],
            event["participant_id"],
        ),
    )


@locked
def get_existing_match_ids(puuid: str) -> set:
    _cur().execute("SELECT match_id FROM matches WHERE puuid = ?", (puuid,))
    rows = _cur().fetchall()
    return {row[0] for row in rows}


@locked
def get_match_ids_by_puuid(puuid: str) -> list[str]:
    _cur().execute(
        "SELECT match_id FROM matches WHERE puuid = ? ORDER BY match_date DESC",
        (puuid,),
    )
    rows = _cur().fetchall()
    return [row[0] for row in rows]


@locked
def get_match(match_id: str, puuid: str) -> dict | None:
    _cur().execute(
        "SELECT * FROM matches WHERE match_id = ? AND puuid = ?", (match_id, puuid)
    )
    row = _cur().fetchone()
    if row is None:
        return None
    columns = [column[0] for column in _cur().description]
    match = dict(zip(columns, row))
    if match["win"] is not None:
        match["win"] = bool(match["win"])
    return match


@locked
def get_events(match_id: str, puuid: str) -> list[dict]:
    _cur().execute(
        "SELECT * FROM events WHERE match_id = ? AND puuid = ?", (match_id, puuid)
    )
    rows = _cur().fetchall()
    columns = [column[0] for column in _cur().description]
    return [dict(zip(columns, row)) for row in rows]


@locked
def get_puuid_by_match_id(
    match_id: str,
) -> str | None:
    _cur().execute("SELECT puuid FROM matches WHERE match_id = ?", (match_id,))
    row = _cur().fetchone()
    return row[0] if row else None


@locked
def features_exist(match_id: str, puuid: str) -> bool:
    _cur().execute(
        "SELECT 1 FROM features WHERE match_id = ? AND puuid = ?", (match_id, puuid)
    )
    return _cur().fetchone() is not None


@in_transaction
def insert_feature(feature: dict):
    _cur().execute(
        "INSERT INTO features (match_id, puuid, feature_name, feature_value) VALUES (?, ?, ?, ?)",
        (
            feature["match_id"],
            feature["puuid"],
            feature["feature_name"],
            feature["feature_value"],
        ),
    )


@in_transaction
def insert_focus_item(item: dict) -> int:
    _cur().execute(
        "INSERT INTO focus_items (match_id, rule_name, text, status, created_at) VALUES (?, ?, ?, ?, ?)",
        (
            item["match_id"],
            item["rule_name"],
            item["text"],
            item.get("status", "open"),
            item.get("created_at"),
        ),
    )
    last_row_id = _cur().lastrowid
    assert last_row_id is not None
    return last_row_id


@in_transaction
def replace_features_and_rules(
    match_id: str, puuid: str, features: list[dict], rules: list
) -> None:
    _cur().execute(
        "DELETE FROM features WHERE match_id = ? AND puuid = ?", (match_id, puuid)
    )
    for feature in features:
        _cur().execute(
            "INSERT INTO features (match_id, puuid, feature_name, feature_value) "
            "VALUES (?, ?, ?, ?)",
            (match_id, puuid, feature["feature_name"], feature["feature_value"]),
        )
    _cur().execute(
        "DELETE FROM match_rules WHERE match_id = ? AND puuid = ?",
        (match_id, puuid),
    )
    for rule in rules:
        _cur().execute(
            "INSERT OR REPLACE INTO match_rules "
            "(match_id, puuid, rule_name, severity) VALUES (?, ?, ?, ?)",
            (match_id, puuid, rule.rule_name, rule.severity),
        )


@locked
def get_match_rules(match_id: str, puuid: str) -> list[dict]:
    _cur().execute(
        "SELECT rule_name, severity FROM match_rules WHERE match_id = ? AND puuid = ?",
        (match_id, puuid),
    )
    return [{"rule_name": row[0], "severity": row[1]} for row in _cur().fetchall()]


@locked
def get_live_matches() -> list[dict]:
    _cur().execute(
        "SELECT m.match_id, m.puuid, m.champion_name, m.match_date, "
        "a.riot_id, a.tag_line FROM matches m "
        "LEFT JOIN accounts a ON a.puuid = m.puuid "
        "WHERE substr(m.match_id, 1, 5) = 'LIVE_'"
    )
    columns = [column[0] for column in _cur().description]
    return [dict(zip(columns, row)) for row in _cur().fetchall()]


@locked
def get_riot_matches() -> list[dict]:
    _cur().execute(
        "SELECT m.match_id, m.puuid, m.champion_name, m.match_date, "
        "m.game_duration, a.riot_id, a.tag_line FROM matches m "
        "LEFT JOIN accounts a ON a.puuid = m.puuid "
        "WHERE substr(m.match_id, 1, 5) != 'LIVE_'"
    )
    columns = [column[0] for column in _cur().description]
    return [dict(zip(columns, row)) for row in _cur().fetchall()]


@in_transaction
def merge_live_match_into(live_match_id: str, riot_match_id: str) -> None:
    riot_match_has_review = (
        _cur()
        .execute("SELECT 1 FROM reviews WHERE match_id = ?", (riot_match_id,))
        .fetchone()
        is not None
    )
    if riot_match_has_review:
        _cur().execute("DELETE FROM reviews WHERE match_id = ?", (live_match_id,))
    else:
        _cur().execute(
            "UPDATE reviews SET match_id = ? WHERE match_id = ?",
            (riot_match_id, live_match_id),
        )
    _cur().execute(
        "UPDATE focus_items SET match_id = ? WHERE match_id = ?",
        (riot_match_id, live_match_id),
    )
    _cur().execute(
        "UPDATE focus_items SET checked_match_id = ? WHERE checked_match_id = ?",
        (riot_match_id, live_match_id),
    )
    _cur().execute(
        "UPDATE live_tips SET match_id = ? WHERE match_id = ?",
        (riot_match_id, live_match_id),
    )
    for table in ("features", "match_rules", "events", "matches"):
        _cur().execute(f"DELETE FROM {table} WHERE match_id = ?", (live_match_id,))


@locked
def get_unreviewed_live_matches() -> list[dict]:
    _cur().execute(
        "SELECT * FROM matches m "
        "WHERE substr(m.match_id, 1, 5) = 'LIVE_' "
        "AND NOT EXISTS (SELECT 1 FROM reviews r WHERE r.match_id = m.match_id) "
        "AND NOT EXISTS "
        "(SELECT 1 FROM focus_items f WHERE f.checked_match_id = m.match_id) "
        "AND m.match_date > COALESCE((SELECT MAX(created_at) * 1000 FROM reviews), 0) "
        "ORDER BY m.match_date"
    )
    columns = [column[0] for column in _cur().description]
    return [dict(zip(columns, row)) for row in _cur().fetchall()]


@locked
def get_all_match_ids() -> list[tuple[str, str]]:
    _cur().execute("SELECT match_id, puuid FROM matches ORDER BY match_date DESC")
    return [(row[0], row[1]) for row in _cur().fetchall()]


@in_transaction
def replace_match_rules(match_id: str, puuid: str, rules: list) -> None:
    _cur().execute(
        "DELETE FROM match_rules WHERE match_id = ? AND puuid = ?",
        (match_id, puuid),
    )
    _cur().executemany(
        "INSERT OR REPLACE INTO match_rules (match_id, puuid, rule_name, severity) VALUES (?, ?, ?, ?)",
        [(match_id, puuid, rule.rule_name, rule.severity) for rule in rules],
    )


@locked
def get_repeated_rules(
    min_games: int = 2, min_severity: int = 3, limit_games: int = 10
) -> list[dict]:
    _cur().execute(
        """
        SELECT mr.rule_name,
               COUNT(*) AS games,
               MAX(mr.severity) AS severity,
               MAX(mr.match_id) AS latest_match_id
        FROM match_rules mr
        JOIN (SELECT match_id, puuid FROM matches ORDER BY match_date DESC LIMIT ?) recent
          ON recent.match_id = mr.match_id AND recent.puuid = mr.puuid
        GROUP BY mr.rule_name
        HAVING COUNT(*) >= ? AND MAX(mr.severity) >= ?
        ORDER BY games DESC, severity DESC
        """,
        (limit_games, min_games, min_severity),
    )
    rows = _cur().fetchall()
    columns = [column[0] for column in _cur().description]
    return [dict(zip(columns, row)) for row in rows]


@in_transaction
def save_review(review: dict) -> None:
    _cur().execute(
        "INSERT OR REPLACE INTO reviews (match_id, review, focus_rule, focus_text, coach_lines, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (
            review["match_id"],
            review["review"],
            review.get("focus_rule"),
            review.get("focus_text"),
            review.get("coach_lines"),
            review.get("created_at"),
        ),
    )


@locked
def get_recent_reviews(limit: int = 10) -> list[dict]:
    _cur().execute(
        "SELECT * FROM reviews ORDER BY created_at DESC LIMIT ?",
        (limit,),
    )
    rows = _cur().fetchall()
    columns = [column[0] for column in _cur().description]
    return [dict(zip(columns, row)) for row in rows]


@locked
def get_open_focus_item() -> dict | None:
    _cur().execute(
        "SELECT * FROM focus_items WHERE status = 'open' ORDER BY id DESC LIMIT 1"
    )
    row = _cur().fetchone()
    if row is None:
        return None
    columns = [column[0] for column in _cur().description]
    return dict(zip(columns, row))


@in_transaction
def update_focus_item_status(focus_item_id: int, status: str, checked_match_id: str):
    _cur().execute(
        "UPDATE focus_items SET status = ?, checked_match_id = ? WHERE id = ?",
        (status, checked_match_id, focus_item_id),
    )


@in_transaction
def insert_live_tip(tip: dict):
    _cur().execute(
        "INSERT INTO live_tips (match_id, game_time_seconds, summary, tip, created_at) VALUES (?, ?, ?, ?, ?)",
        (
            tip["match_id"],
            tip["game_time_seconds"],
            tip["summary"],
            tip["tip"],
            tip.get("created_at"),
        ),
    )


CAPTURE_MARK_FIELDS = (
    "bucket",
    "game_time",
    "level",
    "cs",
    "gold",
    "kills",
    "deaths",
    "assists",
    "opponent_gold",
)


@in_transaction
def insert_capture_mark(puuid: str, session_key: str | int, mark: dict):
    columns = ("session_key", "puuid", *CAPTURE_MARK_FIELDS, "created_at")
    values = (
        str(session_key),
        puuid,
        *(mark[field] for field in CAPTURE_MARK_FIELDS),
        int(time.time() * 1000),
    )
    placeholders = ", ".join("?" for _ in columns)
    updates = ", ".join(
        f"{column} = excluded.{column}" for column in ("puuid", *CAPTURE_MARK_FIELDS)
    )
    _cur().execute(
        f"INSERT INTO capture_marks ({', '.join(columns)}) VALUES ({placeholders}) "
        f"ON CONFLICT (session_key, bucket) DO UPDATE SET {updates}",
        values,
    )


@locked
def get_capture_mark_puuids(session_key: str | int) -> list[str]:
    _cur().execute(
        "SELECT DISTINCT puuid FROM capture_marks WHERE session_key = ? ORDER BY puuid",
        (str(session_key),),
    )
    return [row[0] for row in _cur().fetchall()]


@locked
def get_capture_marks(session_key: str | int) -> list[dict]:
    _cur().execute(
        "SELECT * FROM capture_marks WHERE session_key = ? ORDER BY bucket",
        (str(session_key),),
    )
    rows = _cur().fetchall()
    columns = [column[0] for column in _cur().description]
    return [dict(zip(columns, row)) for row in rows]


@locked
def get_recent_live_tips(limit: int = 50) -> list[dict]:
    _cur().execute(
        "SELECT * FROM live_tips ORDER BY id DESC LIMIT ?",
        (limit,),
    )
    rows = _cur().fetchall()
    columns = [column[0] for column in _cur().description]
    return [dict(zip(columns, row)) for row in rows]


@locked
def get_focus_history(limit: int = 10) -> list[dict]:
    _cur().execute(
        "SELECT status, text, rule_name, checked_match_id FROM focus_items "
        "ORDER BY id DESC LIMIT ?",
        (limit,),
    )
    rows = _cur().fetchall()
    columns = [column[0] for column in _cur().description]
    return [dict(zip(columns, row)) for row in rows]


@locked
def get_recent_matches(limit: int = 30) -> list[dict]:
    _cur().execute(
        """
        SELECT match_date, champion_name, win, kills, deaths, assists,
               game_cs_per_minute, vision_score, gold_diff_at_15, game_duration
        FROM matches ORDER BY match_date DESC LIMIT ?
        """,
        (limit,),
    )
    rows = _cur().fetchall()
    columns = [
        "match_date",
        "champion_name",
        "win",
        "kills",
        "deaths",
        "assists",
        "game_cs_per_minute",
        "vision_score",
        "gold_diff_at_15",
        "game_duration",
    ]
    return [dict(zip(columns, row)) for row in rows]


@locked
def get_recent_match_ids(limit: int = 10) -> list[tuple[str, str]]:
    _cur().execute(
        "SELECT match_id, puuid FROM matches ORDER BY match_date DESC LIMIT ?",
        (limit,),
    )
    return [(row[0], row[1]) for row in _cur().fetchall()]


@locked
def get_recent_riot_match_ids_with_feature(
    puuid: str, feature_name: str, limit: int
) -> list[str]:
    _cur().execute(
        """
        SELECT m.match_id FROM matches m
        WHERE m.puuid = ? AND substr(m.match_id, 1, 5) != 'LIVE_'
          AND EXISTS (
            SELECT 1 FROM features f
            WHERE f.match_id = m.match_id AND f.puuid = m.puuid AND f.feature_name = ?
          )
        ORDER BY m.match_date DESC LIMIT ?
        """,
        (puuid, feature_name, limit),
    )
    return [row[0] for row in _cur().fetchall()]


@locked
def get_recent_lanes(puuid: str, limit: int) -> list[str]:
    _cur().execute(
        """
        SELECT p.team_position FROM matches m
        JOIN match_participants p ON p.match_id = m.match_id AND p.puuid = m.puuid
        WHERE m.puuid = ? AND p.team_position IS NOT NULL AND p.team_position != ''
        ORDER BY m.match_date DESC LIMIT ?
        """,
        (puuid, limit),
    )
    return [row[0] for row in _cur().fetchall()]


@locked
def get_lane(match_id: str, puuid: str) -> str | None:
    _cur().execute(
        """
        SELECT team_position FROM match_participants
        WHERE match_id = ? AND puuid = ? AND team_position != ''
        """,
        (match_id, puuid),
    )
    row = _cur().fetchone()
    return row[0] if row else None


DATA_TABLES = (
    "accounts",
    "events",
    "features",
    "focus_items",
    "live_tips",
    "matches",
)


@locked
def get_table_rows(table: str, limit: int = 1000) -> list[dict]:
    if table not in DATA_TABLES:
        raise ValueError(f"unknown table: {table}")
    _cur().execute(f"SELECT * FROM {table} ORDER BY rowid DESC LIMIT ?", (limit,))
    rows = _cur().fetchall()
    columns = [column[0] for column in _cur().description]
    return [dict(zip(columns, row)) for row in rows]


@locked
def get_features(match_id: str, puuid: str) -> list[dict]:
    _cur().execute(
        "SELECT * FROM features WHERE match_id = ? AND puuid = ?", (match_id, puuid)
    )
    rows = _cur().fetchall()
    columns = [column[0] for column in _cur().description]
    return [dict(zip(columns, row)) for row in rows]


TIMELINE_TABLES = {
    "participants": ("match_participants", "participant_id"),
    "frames": ("participant_frames", "minute, participant_id"),
    "kills": ("champion_kills", "timestamp"),
    "wards": ("ward_events", "timestamp"),
    "purchases": ("item_purchases", "timestamp"),
    "towers_destroyed": ("towers_destroyed", "timestamp"),
}


def insert_rows(table: str, rows: list[dict]) -> None:
    if not rows:
        return
    columns = list(rows[0].keys())
    placeholders = ", ".join("?" for _ in columns)
    _cur().executemany(
        f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})",
        [tuple(row[column] for column in columns) for row in rows],
    )


@in_transaction
def replace_timeline(match_id: str, timeline_rows: dict[str, list[dict]]) -> None:
    for name, (table, _) in TIMELINE_TABLES.items():
        _cur().execute(f"DELETE FROM {table} WHERE match_id = ?", (match_id,))
        rows = timeline_rows.get(name, [])
        if name == "kills":
            rows = [
                {**kill, "assisting_ids": json.dumps(kill["assisting_ids"])}
                for kill in rows
            ]
        insert_rows(table, rows)


@locked
def has_timeline(match_id: str) -> bool:
    _cur().execute(
        "SELECT 1 FROM participant_frames WHERE match_id = ? LIMIT 1", (match_id,)
    )
    return _cur().fetchone() is not None


@locked
def get_timeline(match_id: str) -> dict:
    def table_rows(table: str, order: str) -> list[dict]:
        _cur().execute(
            f"SELECT * FROM {table} WHERE match_id = ? ORDER BY {order}", (match_id,)
        )
        columns = [column[0] for column in _cur().description]
        return [dict(zip(columns, row)) for row in _cur().fetchall()]

    timeline = {
        name: table_rows(table, order)
        for name, (table, order) in TIMELINE_TABLES.items()
    }
    for kill in timeline["kills"]:
        kill["assisting_ids"] = json.loads(kill["assisting_ids"])
    return timeline


@in_transaction
def replace_item_catalog(rows: list[dict]) -> None:
    _cur().execute("DELETE FROM item_catalog")
    insert_rows("item_catalog", rows)


@locked
def get_item_catalog() -> dict[int, dict]:
    _cur().execute("SELECT * FROM item_catalog ORDER BY item_id")
    columns = [column[0] for column in _cur().description]
    catalog = {}
    for row in _cur().fetchall():
        item = dict(zip(columns, row))
        item["tags"] = json.loads(item["tags"])
        catalog[item["item_id"]] = item
    return catalog


@in_transaction
def insert_raw_riot_payload(match_id: str, kind: str, payload) -> None:
    _cur().execute(
        "INSERT OR REPLACE INTO raw_riot_payloads (match_id, kind, payload, stored_at) "
        "VALUES (?, ?, ?, ?)",
        (match_id, kind, pack(payload), int(time.time() * 1000)),
    )


@locked
def get_raw_riot_payload(match_id: str, kind: str):
    _cur().execute(
        "SELECT payload FROM raw_riot_payloads WHERE match_id = ? AND kind = ?",
        (match_id, kind),
    )
    row = _cur().fetchone()
    return unpack(row[0]) if row else None


@locked
def get_raw_riot_match_ids() -> list[str]:
    _cur().execute("SELECT DISTINCT match_id FROM raw_riot_payloads ORDER BY match_id")
    return [row[0] for row in _cur().fetchall()]


@locked
def get_riot_match_ids_without_raw_payloads() -> list[str]:
    _cur().execute(
        """
        SELECT m.match_id FROM matches m
        WHERE substr(m.match_id, 1, 5) != 'LIVE_'
          AND (
            SELECT COUNT(*) FROM raw_riot_payloads r
            WHERE r.match_id = m.match_id AND r.kind IN ('match', 'timeline')
          ) < 2
        ORDER BY m.match_date DESC
        """
    )
    return [row[0] for row in _cur().fetchall()]


@in_transaction
def insert_raw_live_snapshot(session_key: int, game_time_ms: int, payload: dict) -> None:
    _cur().execute(
        "INSERT OR IGNORE INTO raw_live_snapshots (session_key, game_time_ms, payload) "
        "VALUES (?, ?, ?)",
        (session_key, game_time_ms, pack(payload)),
    )


@in_transaction
def insert_raw_live_event(session_key: int, event_id: int, event: dict) -> None:
    _cur().execute(
        "INSERT OR IGNORE INTO raw_live_events (session_key, event_id, payload) "
        "VALUES (?, ?, ?)",
        (session_key, event_id, json.dumps(event)),
    )


@locked
def get_raw_live_session_keys() -> list[int]:
    _cur().execute(
        "SELECT DISTINCT session_key FROM raw_live_snapshots ORDER BY session_key"
    )
    return [row[0] for row in _cur().fetchall()]


@locked
def get_raw_live_snapshots(session_key: int) -> list[dict]:
    _cur().execute(
        "SELECT game_time_ms, payload FROM raw_live_snapshots "
        "WHERE session_key = ? ORDER BY game_time_ms",
        (session_key,),
    )
    return [
        {"game_time_ms": row[0], "payload": unpack(row[1])}
        for row in _cur().fetchall()
    ]


@locked
def get_raw_live_events(session_key: int) -> list[dict]:
    _cur().execute(
        "SELECT payload FROM raw_live_events WHERE session_key = ? ORDER BY event_id",
        (session_key,),
    )
    return [json.loads(row[0]) for row in _cur().fetchall()]
