from typing import Literal

import storage.db as db

MatchStatus = Literal["known", "stored", "skipped", "failed"]


@db.locked
def init_peer_db() -> None:
    db.init_db()
    key_matches_by_game_and_player()
    db._cur().execute(
        """
    CREATE TABLE IF NOT EXISTS peer_league_pages (
        tier TEXT NOT NULL,
        division TEXT NOT NULL,
        page INTEGER NOT NULL,
        entry_count INTEGER NOT NULL,
        PRIMARY KEY (tier, division, page)
    )
    """
    )
    db._cur().execute(
        """
    CREATE TABLE IF NOT EXISTS peer_players (
        puuid TEXT PRIMARY KEY,
        tier TEXT NOT NULL,
        division TEXT NOT NULL,
        match_ids_fetched BOOLEAN NOT NULL DEFAULT 0
    )
    """
    )
    db._cur().execute(
        """
    CREATE TABLE IF NOT EXISTS peer_matches (
        match_id TEXT PRIMARY KEY,
        found_through_puuid TEXT NOT NULL,
        status TEXT NOT NULL,
        reason TEXT
    )
    """
    )
    db._conn().commit()


def key_matches_by_game_and_player() -> None:
    columns = db._cur().execute("PRAGMA table_info(matches)").fetchall()
    key_columns = [column[1] for column in columns if column[5]]
    if key_columns != ["match_id"]:
        return
    column_definitions = ", ".join(
        f"{name} {column_type}"
        + (" NOT NULL" if not_null else "")
        + (f" DEFAULT {default}" if default is not None else "")
        for _, name, column_type, not_null, default, _ in columns
    )
    with db.transaction():
        db._cur().execute(
            f"CREATE TABLE matches_by_player ({column_definitions}, "
            "PRIMARY KEY (match_id, puuid))"
        )
        db._cur().execute("INSERT INTO matches_by_player SELECT * FROM matches")
        db._cur().execute("DROP TABLE matches")
        db._cur().execute("ALTER TABLE matches_by_player RENAME TO matches")


@db.locked
def league_pages_fetched(tier: str, division: str) -> list[int]:
    db._cur().execute(
        "SELECT entry_count FROM peer_league_pages "
        "WHERE tier = ? AND division = ? ORDER BY page",
        (tier, division),
    )
    return [row[0] for row in db._cur().fetchall()]


@db.in_transaction
def save_league_page(tier: str, division: str, page: int, entries: list[dict]) -> None:
    db._cur().execute(
        "INSERT OR REPLACE INTO peer_league_pages (tier, division, page, entry_count) "
        "VALUES (?, ?, ?, ?)",
        (tier, division, page, len(entries)),
    )
    db._cur().executemany(
        "INSERT OR IGNORE INTO peer_players (puuid, tier, division) VALUES (?, ?, ?)",
        [(entry["puuid"], tier, division) for entry in entries],
    )


@db.locked
def listed_players(tier: str, division: str) -> list[tuple[str, bool]]:
    db._cur().execute(
        "SELECT puuid, match_ids_fetched FROM peer_players "
        "WHERE tier = ? AND division = ? ORDER BY rowid",
        (tier, division),
    )
    return [(row[0], bool(row[1])) for row in db._cur().fetchall()]


@db.in_transaction
def save_match_ids(puuid: str, match_ids: list[str]) -> None:
    db._cur().executemany(
        "INSERT OR IGNORE INTO peer_matches (match_id, found_through_puuid, status) "
        "VALUES (?, ?, 'known')",
        [(match_id, puuid) for match_id in match_ids],
    )
    db._cur().execute(
        "UPDATE peer_players SET match_ids_fetched = 1 WHERE puuid = ?", (puuid,)
    )


@db.locked
def known_match_ids() -> list[str]:
    db._cur().execute(
        "SELECT match_id FROM peer_matches WHERE status = 'known' ORDER BY rowid"
    )
    return [row[0] for row in db._cur().fetchall()]


@db.in_transaction
def set_match_status(match_id: str, status: MatchStatus, reason: str | None) -> None:
    db._cur().execute(
        "UPDATE peer_matches SET status = ?, reason = ? WHERE match_id = ?",
        (status, reason, match_id),
    )


@db.locked
def match_statuses() -> dict[str, tuple[MatchStatus, str | None]]:
    db._cur().execute("SELECT match_id, status, reason FROM peer_matches")
    return {row[0]: (row[1], row[2]) for row in db._cur().fetchall()}
