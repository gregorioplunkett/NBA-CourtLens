"""ETL orchestration: fetch from nba_api, normalize, and cache in SQLite."""

from __future__ import annotations

import logging
import unicodedata
from pathlib import Path

import pandas as pd

from src.config import AVAILABLE_SEASONS, DEFAULT_SEASON_TYPE, FEATURED_PLAYERS
from src.data import db, nba_client

logger = logging.getLogger(__name__)


def _strip_accents(text: str) -> str:
    """Normalize unicode string removing accents for forgiving name matching."""
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower().strip()


def sync_static_catalog(db_path: Path | None = None) -> dict[str, int]:
    """Initialize DB and populate teams & players static reference tables."""
    db.init_db(db_path)
    teams_df = nba_client.get_static_teams_df()
    players_df = nba_client.get_static_players_df()
    n_teams = db.upsert_dataframe(teams_df, "teams", db_path=db_path)
    n_players = db.upsert_dataframe(players_df, "players", db_path=db_path)
    return {"teams": n_teams, "players": n_players}


def find_player_by_name(name: str, db_path: Path | None = None) -> dict | None:
    """Find a player record by full name (case- and accent-insensitive)."""
    players_df = db.query_df(
        "SELECT player_id, full_name, is_active FROM players",
        db_path=db_path,
    )
    if players_df.empty:
        return None
    target = _strip_accents(name)
    players_df["norm"] = players_df["full_name"].apply(_strip_accents)
    exact = players_df[players_df["norm"] == target]
    if not exact.empty:
        row = exact.sort_values("is_active", ascending=False).iloc[0]
        return {"player_id": int(row["player_id"]), "full_name": str(row["full_name"])}
    partial = players_df[players_df["norm"].str.contains(target, na=False)]
    if not partial.empty:
        row = partial.sort_values("is_active", ascending=False).iloc[0]
        return {"player_id": int(row["player_id"]), "full_name": str(row["full_name"])}
    return None


def find_team_by_abbr(abbr: str, db_path: Path | None = None) -> dict | None:
    """Find a team record by abbreviation (e.g. 'GSW', 'LAL')."""
    df = db.query_df(
        "SELECT team_id, abbreviation, full_name FROM teams WHERE UPPER(abbreviation) = UPPER(?)",
        (abbr,),
        db_path=db_path,
    )
    if df.empty:
        return None
    row = df.iloc[0]
    return {
        "team_id": int(row["team_id"]),
        "abbreviation": str(row["abbreviation"]),
        "full_name": str(row["full_name"]),
    }


def detect_latest_available_season(
    candidate_seasons: list[str] | None = None,
    season_type: str = DEFAULT_SEASON_TYPE,
) -> str:
    """Probe nba_api to find the most recent season that actually has game data."""
    candidates = candidate_seasons or AVAILABLE_SEASONS
    for season in candidates:
        try:
            games = nba_client.fetch_games_for_season(season=season, season_type=season_type)
            if not games.empty:
                logger.info("Detected latest available NBA season: %s (%d games)", season, len(games))
                return season
        except Exception as exc:  # noqa: BLE001
            logger.warning("Season %s probe failed: %s", season, exc)
    # Fallback to last candidate if all probes fail
    return candidates[-1]


def sync_player_shots(
    player_id: int,
    season: str,
    season_type: str = DEFAULT_SEASON_TYPE,
    force: bool = False,
    db_path: Path | None = None,
) -> int:
    """Fetch and cache a player's season shots in SQLite. Returns number of rows synced."""
    db.init_db(db_path)
    if not force and db.is_synced("player_shots", player_id, season, season_type, db_path=db_path):
        existing = db.query_df(
            "SELECT COUNT(*) AS n FROM shots WHERE player_id = ? AND season = ? AND season_type = ?",
            (player_id, season, season_type),
            db_path=db_path,
        )
        return int(existing.iloc[0]["n"])

    shots_df = nba_client.fetch_player_shots(player_id, season, season_type)
    count = db.upsert_dataframe(shots_df, "shots", db_path=db_path)
    db.mark_synced("player_shots", player_id, season, count, season_type, db_path=db_path)
    return count


def sync_team_shots(
    team_id: int,
    season: str,
    season_type: str = DEFAULT_SEASON_TYPE,
    force: bool = False,
    db_path: Path | None = None,
) -> int:
    """Fetch and cache a team's season shots in SQLite."""
    db.init_db(db_path)
    if not force and db.is_synced("team_shots", team_id, season, season_type, db_path=db_path):
        existing = db.query_df(
            "SELECT COUNT(*) AS n FROM shots WHERE team_id = ? AND season = ? AND season_type = ?",
            (team_id, season, season_type),
            db_path=db_path,
        )
        return int(existing.iloc[0]["n"])

    shots_df = nba_client.fetch_team_shots(team_id, season, season_type)
    count = db.upsert_dataframe(shots_df, "shots", db_path=db_path)
    db.mark_synced("team_shots", team_id, season, count, season_type, db_path=db_path)
    return count


def sync_season_games(
    season: str,
    season_type: str = DEFAULT_SEASON_TYPE,
    force: bool = False,
    db_path: Path | None = None,
) -> int:
    """Fetch and cache all games for a season."""
    db.init_db(db_path)
    if not force and db.is_synced("season_games", "ALL", season, season_type, db_path=db_path):
        existing = db.query_df(
            "SELECT COUNT(*) AS n FROM games WHERE season = ? AND season_type = ?",
            (season, season_type),
            db_path=db_path,
        )
        return int(existing.iloc[0]["n"])

    games_df = nba_client.fetch_games_for_season(season=season, season_type=season_type)
    count = db.upsert_dataframe(games_df, "games", db_path=db_path)
    db.mark_synced("season_games", "ALL", season, count, season_type, db_path=db_path)
    return count


def sync_game_detail(
    game_id: str,
    season: str,
    season_type: str = DEFAULT_SEASON_TYPE,
    force: bool = False,
    db_path: Path | None = None,
) -> dict[str, int]:
    """Fetch and cache both play-by-play and shot chart data for a single game."""
    db.init_db(db_path)
    pbp_count = 0
    shot_count = 0

    if force or not db.is_synced("game_pbp", game_id, season, season_type, db_path=db_path):
        pbp_df = nba_client.fetch_play_by_play(game_id)
        pbp_count = db.upsert_dataframe(pbp_df, "play_by_play", db_path=db_path)
        db.mark_synced("game_pbp", game_id, season, pbp_count, season_type, db_path=db_path)
    else:
        pbp_count = int(
            db.query_df("SELECT COUNT(*) AS n FROM play_by_play WHERE game_id = ?", (game_id,), db_path=db_path).iloc[0]["n"]
        )

    if force or not db.is_synced("game_shots", game_id, season, season_type, db_path=db_path):
        shots_df = nba_client.fetch_game_shots(game_id, season, season_type)
        shot_count = db.upsert_dataframe(shots_df, "shots", db_path=db_path)
        db.mark_synced("game_shots", game_id, season, shot_count, season_type, db_path=db_path)
    else:
        shot_count = int(
            db.query_df("SELECT COUNT(*) AS n FROM shots WHERE game_id = ?", (game_id,), db_path=db_path).iloc[0]["n"]
        )

    return {"pbp_events": pbp_count, "shots": shot_count}


def seed_initial_data(
    season: str | None = None,
    featured_players: list[str] | None = None,
    num_sample_games: int = 3,
    db_path: Path | None = None,
) -> dict:
    """Populate SQLite with static catalog, featured players, and recent sample games."""
    sync_static_catalog(db_path=db_path)
    active_season = season or detect_latest_available_season()

    games_count = sync_season_games(active_season, db_path=db_path)

    players_to_load = featured_players or FEATURED_PLAYERS
    synced_players: dict[str, int] = {}
    for name in players_to_load:
        player = find_player_by_name(name, db_path=db_path)
        if not player:
            logger.warning("Featured player not found in static catalog: %s", name)
            continue
        try:
            n_shots = sync_player_shots(player["player_id"], active_season, db_path=db_path)
            synced_players[player["full_name"]] = n_shots
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not sync shots for %s: %s", name, exc)

    recent_games = db.query_df(
        """
        SELECT game_id, matchup, game_date
        FROM games
        WHERE season = ? AND home_pts IS NOT NULL AND away_pts IS NOT NULL
        ORDER BY game_date DESC, game_id DESC
        LIMIT ?
        """,
        (active_season, num_sample_games),
        db_path=db_path,
    )
    synced_games: dict[str, dict[str, int]] = {}
    for row in recent_games.itertuples(index=False):
        try:
            synced_games[row.game_id] = sync_game_detail(row.game_id, active_season, db_path=db_path)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not sync PBP for game %s: %s", row.game_id, exc)

    return {
        "season": active_season,
        "games_indexed": games_count,
        "players_synced": synced_players,
        "sample_games_synced": synced_games,
        "db_summary": db.get_db_summary(db_path=db_path),
    }
