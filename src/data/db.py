"""SQLite database schema, connection management, and query helpers."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import pandas as pd

from src.config import DATA_DIR, DB_PATH

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS teams (
    team_id INTEGER PRIMARY KEY,
    abbreviation TEXT NOT NULL,
    full_name TEXT NOT NULL,
    nickname TEXT,
    city TEXT,
    state TEXT,
    year_founded INTEGER
);

CREATE TABLE IF NOT EXISTS players (
    player_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    first_name TEXT,
    last_name TEXT,
    is_active INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS games (
    game_id TEXT PRIMARY KEY,
    season TEXT NOT NULL,
    season_type TEXT NOT NULL DEFAULT 'Regular Season',
    game_date TEXT NOT NULL,
    matchup TEXT,
    home_team_id INTEGER,
    away_team_id INTEGER,
    home_team_abbr TEXT,
    away_team_abbr TEXT,
    home_pts INTEGER,
    away_pts INTEGER
);

CREATE TABLE IF NOT EXISTS shots (
    game_id TEXT NOT NULL,
    game_event_id INTEGER NOT NULL,
    player_id INTEGER NOT NULL,
    player_name TEXT NOT NULL,
    team_id INTEGER,
    team_name TEXT,
    season TEXT NOT NULL,
    season_type TEXT NOT NULL DEFAULT 'Regular Season',
    period INTEGER NOT NULL,
    minutes_remaining INTEGER NOT NULL,
    seconds_remaining INTEGER NOT NULL,
    action_type TEXT,
    shot_type TEXT,
    shot_zone_basic TEXT,
    shot_zone_area TEXT,
    shot_zone_range TEXT,
    shot_distance REAL,
    loc_x REAL NOT NULL,
    loc_y REAL NOT NULL,
    shot_attempted_flag INTEGER NOT NULL DEFAULT 1,
    shot_made_flag INTEGER NOT NULL DEFAULT 0,
    game_date TEXT,
    htm TEXT,
    vtm TEXT,
    PRIMARY KEY (game_id, game_event_id, player_id)
);

CREATE TABLE IF NOT EXISTS play_by_play (
    game_id TEXT NOT NULL,
    event_num INTEGER NOT NULL,
    period INTEGER NOT NULL,
    clock TEXT,
    seconds_elapsed REAL,
    event_type TEXT,
    action_type TEXT,
    sub_type TEXT,
    description TEXT,
    team_tricode TEXT,
    player_name TEXT,
    player_id INTEGER,
    home_score INTEGER,
    away_score INTEGER,
    score_margin INTEGER,
    loc_x REAL,
    loc_y REAL,
    shot_result TEXT,
    is_field_goal INTEGER DEFAULT 0,
    PRIMARY KEY (game_id, event_num)
);

CREATE TABLE IF NOT EXISTS sync_log (
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    season TEXT NOT NULL,
    season_type TEXT NOT NULL DEFAULT 'Regular Season',
    row_count INTEGER NOT NULL DEFAULT 0,
    synced_at TEXT NOT NULL,
    PRIMARY KEY (entity_type, entity_id, season, season_type)
);

CREATE INDEX IF NOT EXISTS idx_shots_player_season ON shots (player_id, season);
CREATE INDEX IF NOT EXISTS idx_shots_team_season ON shots (team_id, season);
CREATE INDEX IF NOT EXISTS idx_shots_game ON shots (game_id);
CREATE INDEX IF NOT EXISTS idx_pbp_game_period ON play_by_play (game_id, period);
CREATE INDEX IF NOT EXISTS idx_games_season_date ON games (season, game_date DESC);
"""


@contextmanager
def get_connection(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with WAL mode enabled."""
    target = db_path or DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target))
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=OFF;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> Path:
    """Create database tables and indexes if they do not exist."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    target = db_path or DB_PATH
    with get_connection(target) as conn:
        conn.executescript(SCHEMA_SQL)
    return target


def query_df(
    sql: str,
    params: tuple[Any, ...] | dict[str, Any] | None = None,
    db_path: Path | None = None,
) -> pd.DataFrame:
    """Execute a SELECT query and return a DataFrame."""
    with get_connection(db_path) as conn:
        return pd.read_sql_query(sql, conn, params=params)


def upsert_dataframe(
    df: pd.DataFrame,
    table: str,
    db_path: Path | None = None,
) -> int:
    """Insert or replace rows from a DataFrame into a SQLite table."""
    if df.empty:
        return 0
    cols = list(df.columns)
    placeholders = ", ".join(["?"] * len(cols))
    col_names = ", ".join(cols)
    sql = f"INSERT OR REPLACE INTO {table} ({col_names}) VALUES ({placeholders})"

    records = [
        tuple(None if pd.isna(v) else v for v in row)
        for row in df.itertuples(index=False, name=None)
    ]
    with get_connection(db_path) as conn:
        conn.executemany(sql, records)
    return len(records)


def is_synced(
    entity_type: str,
    entity_id: str | int,
    season: str,
    season_type: str = "Regular Season",
    db_path: Path | None = None,
) -> bool:
    """Check whether an entity has already been fetched and cached."""
    df = query_df(
        """
        SELECT 1 FROM sync_log
        WHERE entity_type = ? AND entity_id = ? AND season = ? AND season_type = ?
        LIMIT 1
        """,
        (entity_type, str(entity_id), season, season_type),
        db_path=db_path,
    )
    return not df.empty


def mark_synced(
    entity_type: str,
    entity_id: str | int,
    season: str,
    row_count: int,
    season_type: str = "Regular Season",
    db_path: Path | None = None,
) -> None:
    """Record a completed sync operation in sync_log."""
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO sync_log
                (entity_type, entity_id, season, season_type, row_count, synced_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (entity_type, str(entity_id), season, season_type, int(row_count), now_iso),
        )


def get_db_summary(db_path: Path | None = None) -> dict[str, int]:
    """Return row counts for the main database tables."""
    tables = ["teams", "players", "games", "shots", "play_by_play"]
    summary: dict[str, int] = {}
    with get_connection(db_path) as conn:
        for table in tables:
            row = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
            summary[table] = int(row[0]) if row else 0
    return summary
