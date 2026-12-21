"""Resilient wrapper around nba_api endpoints with retry and rate limiting."""

from __future__ import annotations

import logging
import re
import time
from typing import Callable, TypeVar

import pandas as pd
from nba_api.stats.endpoints import leaguegamefinder, playbyplayv2, playbyplayv3, shotchartdetail
from nba_api.stats.static import players as static_players
from nba_api.stats.static import teams as static_teams

from src.config import (
    NBA_API_DELAY_SECONDS,
    NBA_API_MAX_RETRIES,
    NBA_API_TIMEOUT,
    NBA_CUSTOM_HEADERS,
)

logger = logging.getLogger(__name__)
T = TypeVar("T")


def _call_with_retry(fn: Callable[[], T], label: str) -> T:
    """Execute an nba_api call with polite delay and exponential backoff."""
    last_exc: Exception | None = None
    for attempt in range(1, NBA_API_MAX_RETRIES + 1):
        try:
            time.sleep(NBA_API_DELAY_SECONDS)
            return fn()
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            wait = NBA_API_DELAY_SECONDS * (2 ** attempt)
            logger.warning(
                "nba_api call '%s' failed (attempt %d/%d): %s. Retrying in %.1fs...",
                label,
                attempt,
                NBA_API_MAX_RETRIES,
                exc,
                wait,
            )
            time.sleep(wait)
    raise RuntimeError(f"nba_api call '{label}' failed after {NBA_API_MAX_RETRIES} retries") from last_exc


def get_static_teams_df() -> pd.DataFrame:
    """Return all NBA teams from nba_api static catalog."""
    raw = pd.DataFrame(static_teams.get_teams())
    return raw.rename(columns={"id": "team_id"})[
        ["team_id", "abbreviation", "full_name", "nickname", "city", "state", "year_founded"]
    ]


def get_static_players_df() -> pd.DataFrame:
    """Return all NBA players from nba_api static catalog."""
    raw = pd.DataFrame(static_players.get_players())
    raw["is_active"] = raw["is_active"].astype(int)
    return raw.rename(columns={"id": "player_id"})[
        ["player_id", "full_name", "first_name", "last_name", "is_active"]
    ]


def _normalize_shots_df(df: pd.DataFrame, season: str, season_type: str) -> pd.DataFrame:
    """Normalize ShotChartDetail columns to match the SQLite shots schema."""
    if df.empty:
        return pd.DataFrame()
    df = df.copy()
    df.columns = [c.lower() for c in df.columns]
    df["season"] = season
    df["season_type"] = season_type
    expected = [
        "game_id",
        "game_event_id",
        "player_id",
        "player_name",
        "team_id",
        "team_name",
        "season",
        "season_type",
        "period",
        "minutes_remaining",
        "seconds_remaining",
        "action_type",
        "shot_type",
        "shot_zone_basic",
        "shot_zone_area",
        "shot_zone_range",
        "shot_distance",
        "loc_x",
        "loc_y",
        "shot_attempted_flag",
        "shot_made_flag",
        "game_date",
        "htm",
        "vtm",
    ]
    for col in expected:
        if col not in df.columns:
            df[col] = None
    return df[expected]


def fetch_player_shots(
    player_id: int,
    season: str,
    season_type: str = "Regular Season",
) -> pd.DataFrame:
    """Fetch all FGA shot chart records for a player in a given season."""
    def _request() -> pd.DataFrame:
        endpoint = shotchartdetail.ShotChartDetail(
            team_id=0,
            player_id=player_id,
            season_nullable=season,
            season_type_all_star=season_type,
            context_measure_simple="FGA",
            timeout=NBA_API_TIMEOUT,
        )
        return endpoint.get_data_frames()[0]

    raw = _call_with_retry(_request, f"ShotChartDetail(player={player_id}, season={season})")
    return _normalize_shots_df(raw, season=season, season_type=season_type)


def fetch_team_shots(
    team_id: int,
    season: str,
    season_type: str = "Regular Season",
) -> pd.DataFrame:
    """Fetch all FGA shot chart records for a team in a given season."""
    def _request() -> pd.DataFrame:
        endpoint = shotchartdetail.ShotChartDetail(
            team_id=team_id,
            player_id=0,
            season_nullable=season,
            season_type_all_star=season_type,
            context_measure_simple="FGA",
            timeout=NBA_API_TIMEOUT,
        )
        return endpoint.get_data_frames()[0]

    raw = _call_with_retry(_request, f"ShotChartDetail(team={team_id}, season={season})")
    return _normalize_shots_df(raw, season=season, season_type=season_type)


def fetch_game_shots(
    game_id: str,
    season: str,
    season_type: str = "Regular Season",
) -> pd.DataFrame:
    """Fetch all FGA shot chart records for a specific game."""
    def _request() -> pd.DataFrame:
        endpoint = shotchartdetail.ShotChartDetail(
            team_id=0,
            player_id=0,
            game_id_nullable=game_id,
            season_nullable=season,
            season_type_all_star=season_type,
            context_measure_simple="FGA",
            timeout=NBA_API_TIMEOUT,
        )
        return endpoint.get_data_frames()[0]

    raw = _call_with_retry(_request, f"ShotChartDetail(game={game_id})")
    return _normalize_shots_df(raw, season=season, season_type=season_type)


def fetch_games_for_season(
    season: str,
    season_type: str = "Regular Season",
    team_id: int | None = None,
) -> pd.DataFrame:
    """Fetch NBA games via LeagueGameFinder and consolidate to 1 row per game."""
    def _request() -> pd.DataFrame:
        kwargs = {
            "league_id_nullable": "00",
            "season_nullable": season,
            "season_type_nullable": season_type,
            "timeout": NBA_API_TIMEOUT,
        }
        if team_id is not None:
            kwargs["team_id_nullable"] = team_id
        endpoint = leaguegamefinder.LeagueGameFinder(**kwargs)
        return endpoint.get_data_frames()[0]

    raw = _call_with_retry(_request, f"LeagueGameFinder(season={season}, team={team_id})")
    if raw.empty:
        return pd.DataFrame()

    raw = raw.copy()
    raw.columns = [c.lower() for c in raw.columns]

    # Each game has 2 rows (home "vs." and away "@"). Consolidate to 1 row per game.
    home_rows = raw[raw["matchup"].str.contains("vs.", na=False)].copy()
    away_rows = raw[raw["matchup"].str.contains("@", na=False)].copy()

    if home_rows.empty and away_rows.empty:
        return pd.DataFrame()

    merged = pd.merge(
        home_rows[["game_id", "game_date", "matchup", "team_id", "team_abbreviation", "pts"]].rename(
            columns={
                "team_id": "home_team_id",
                "team_abbreviation": "home_team_abbr",
                "pts": "home_pts",
            }
        ),
        away_rows[["game_id", "team_id", "team_abbreviation", "pts"]].rename(
            columns={
                "team_id": "away_team_id",
                "team_abbreviation": "away_team_abbr",
                "pts": "away_pts",
            }
        ),
        on="game_id",
        how="outer",
    )
    # Fill missing metadata if only one side was returned (when filtered by team_id)
    if "game_date" in merged.columns:
        date_lookup = raw.groupby("game_id")["game_date"].first()
        matchup_lookup = raw.groupby("game_id")["matchup"].first()
        merged["game_date"] = merged["game_date"].fillna(merged["game_id"].map(date_lookup))
        merged["matchup"] = merged["matchup"].fillna(merged["game_id"].map(matchup_lookup))

    merged["season"] = season
    merged["season_type"] = season_type
    return merged[
        [
            "game_id",
            "season",
            "season_type",
            "game_date",
            "matchup",
            "home_team_id",
            "away_team_id",
            "home_team_abbr",
            "away_team_abbr",
            "home_pts",
            "away_pts",
        ]
    ].sort_values("game_date", ascending=False)


def _parse_clock_to_seconds_remaining(clock_str: str | None) -> float:
    """Parse either ISO 'PT11M42.00S' or 'MM:SS' clock strings into seconds remaining."""
    if not clock_str or not isinstance(clock_str, str):
        return 0.0
    iso_match = re.match(r"PT(\d+)M([\d.]+)S", clock_str.strip())
    if iso_match:
        return int(iso_match.group(1)) * 60 + float(iso_match.group(2))
    mmss_match = re.match(r"(\d+):(\d+(?:\.\d+)?)", clock_str.strip())
    if mmss_match:
        return int(mmss_match.group(1)) * 60 + float(mmss_match.group(2))
    return 0.0


def _compute_seconds_elapsed(period: int, clock_str: str | None) -> float:
    """Convert (period, clock) into total elapsed game seconds."""
    rem = _parse_clock_to_seconds_remaining(clock_str)
    if period <= 4:
        return (period - 1) * 720.0 + (720.0 - rem)
    return 2880.0 + (period - 5) * 300.0 + (300.0 - rem)


def _format_clock_mmss(clock_str: str | None) -> str:
    """Format ISO or MM:SS clock string cleanly as 'MM:SS'."""
    rem = _parse_clock_to_seconds_remaining(clock_str)
    mins = int(rem // 60)
    secs = int(rem % 60)
    return f"{mins:02d}:{secs:02d}"


def _normalize_pbp_v3(df: pd.DataFrame, game_id: str) -> pd.DataFrame:
    """Normalize PlayByPlayV3 DataFrame to our unified play_by_play schema."""
    if df.empty:
        return pd.DataFrame()
    out = pd.DataFrame(index=df.index)
    out["game_id"] = str(game_id)
    out["event_num"] = pd.to_numeric(df.get("actionNumber", df.index + 1), errors="coerce").fillna(0).astype(int)
    out["period"] = pd.to_numeric(df.get("period", 1), errors="coerce").fillna(1).astype(int)
    raw_clock = df.get("clock", pd.Series([""] * len(df)))
    out["clock"] = raw_clock.apply(_format_clock_mmss)
    out["seconds_elapsed"] = [
        _compute_seconds_elapsed(int(p), c) for p, c in zip(out["period"], raw_clock)
    ]
    out["event_type"] = df.get("actionType", "").fillna("").astype(str)
    out["action_type"] = df.get("actionType", "").fillna("").astype(str)
    out["sub_type"] = df.get("subType", "").fillna("").astype(str)
    out["description"] = df.get("description", "").fillna("").astype(str)
    out["team_tricode"] = df.get("teamTricode", "").fillna("").astype(str)
    out["player_name"] = df.get("playerNameI", df.get("playerName", "")).fillna("").astype(str)
    out["player_id"] = pd.to_numeric(df.get("personId"), errors="coerce")

    home_s = pd.to_numeric(df.get("scoreHome"), errors="coerce").ffill().fillna(0).astype(int)
    away_s = pd.to_numeric(df.get("scoreAway"), errors="coerce").ffill().fillna(0).astype(int)
    out["home_score"] = home_s
    out["away_score"] = away_s
    out["score_margin"] = home_s - away_s

    out["loc_x"] = pd.to_numeric(df.get("xLegacy"), errors="coerce")
    out["loc_y"] = pd.to_numeric(df.get("yLegacy"), errors="coerce")
    out["shot_result"] = df.get("shotResult", "").fillna("").astype(str)
    out["is_field_goal"] = pd.to_numeric(df.get("isFieldGoal", 0), errors="coerce").fillna(0).astype(int)
    return out.drop_duplicates(subset=["game_id", "event_num"]).sort_values("event_num")


def _normalize_pbp_v2(df: pd.DataFrame, game_id: str) -> pd.DataFrame:
    """Fallback normalizer for legacy PlayByPlayV2 DataFrame."""
    if df.empty:
        return pd.DataFrame()
    out = pd.DataFrame(index=df.index)
    out["game_id"] = str(game_id)
    out["event_num"] = pd.to_numeric(df["EVENTNUM"], errors="coerce").fillna(0).astype(int)
    out["period"] = pd.to_numeric(df["PERIOD"], errors="coerce").fillna(1).astype(int)
    raw_clock = df["PCTIMESTRING"].fillna("").astype(str)
    out["clock"] = raw_clock.apply(_format_clock_mmss)
    out["seconds_elapsed"] = [
        _compute_seconds_elapsed(int(p), c) for p, c in zip(out["period"], raw_clock)
    ]
    event_map = {
        1: "Made Shot",
        2: "Missed Shot",
        3: "Free Throw",
        4: "Rebound",
        5: "Turnover",
        6: "Foul",
        7: "Violation",
        8: "Substitution",
        9: "Timeout",
        10: "Jump Ball",
        12: "Period",
        13: "Period",
    }
    out["event_type"] = df["EVENTMSGTYPE"].map(event_map).fillna("Other")
    out["action_type"] = out["event_type"]
    out["sub_type"] = ""
    out["description"] = (
        df["HOMEDESCRIPTION"].fillna("")
        + " "
        + df["NEUTRALDESCRIPTION"].fillna("")
        + " "
        + df["VISITORDESCRIPTION"].fillna("")
    ).str.strip()
    out["team_tricode"] = df.get("PLAYER1_TEAM_ABBREVIATION", "").fillna("").astype(str)
    out["player_name"] = df.get("PLAYER1_NAME", "").fillna("").astype(str)
    out["player_id"] = pd.to_numeric(df.get("PLAYER1_ID"), errors="coerce")

    scores = df["SCORE"].astype(str).str.split(" - ", expand=True)
    if scores.shape[1] == 2:
        away_s = pd.to_numeric(scores[0], errors="coerce").ffill().fillna(0).astype(int)
        home_s = pd.to_numeric(scores[1], errors="coerce").ffill().fillna(0).astype(int)
    else:
        away_s = pd.Series([0] * len(df))
        home_s = pd.Series([0] * len(df))
    out["home_score"] = home_s
    out["away_score"] = away_s
    out["score_margin"] = home_s - away_s
    out["loc_x"] = None
    out["loc_y"] = None
    out["shot_result"] = df["EVENTMSGTYPE"].map({1: "Made", 2: "Missed"}).fillna("")
    out["is_field_goal"] = df["EVENTMSGTYPE"].isin([1, 2]).astype(int)
    return out.drop_duplicates(subset=["game_id", "event_num"]).sort_values("event_num")


def fetch_play_by_play(game_id: str) -> pd.DataFrame:
    """Fetch play-by-play data for a game (PlayByPlayV3 with V2 fallback)."""
    try:
        def _req_v3() -> pd.DataFrame:
            ep = playbyplayv3.PlayByPlayV3(
                game_id=game_id,
                timeout=NBA_API_TIMEOUT,
            )
            return ep.get_data_frames()[0]

        raw_v3 = _call_with_retry(_req_v3, f"PlayByPlayV3(game={game_id})")
        if not raw_v3.empty:
            return _normalize_pbp_v3(raw_v3, game_id)
    except Exception as exc:  # noqa: BLE001
        logger.warning("PlayByPlayV3 failed for %s (%s), falling back to V2.", game_id, exc)

    def _req_v2() -> pd.DataFrame:
        ep = playbyplayv2.PlayByPlayV2(
            game_id=game_id,
            timeout=NBA_API_TIMEOUT,
        )
        return ep.get_data_frames()[0]

    raw_v2 = _call_with_retry(_req_v2, f"PlayByPlayV2(game={game_id})")
    return _normalize_pbp_v2(raw_v2, game_id)
