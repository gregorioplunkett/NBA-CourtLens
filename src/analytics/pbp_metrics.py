"""Play-by-play analytics: game flow, lead changes, scoring runs, quarter splits."""

from __future__ import annotations

import pandas as pd


def compute_game_flow_summary(pbp_df: pd.DataFrame) -> dict[str, int]:
    """Compute high-level game flow metrics from play-by-play data."""
    if pbp_df.empty:
        return {
            "final_home_score": 0,
            "final_away_score": 0,
            "max_home_lead": 0,
            "max_away_lead": 0,
            "lead_changes": 0,
            "times_tied": 0,
            "total_events": 0,
        }

    ordered = pbp_df.sort_values(["period", "seconds_elapsed", "event_num"]).reset_index(drop=True)
    margins = ordered["score_margin"].fillna(0).astype(int)

    # Track lead changes ignoring ties (0)
    non_zero = margins[margins != 0]
    signs = non_zero.apply(lambda m: 1 if m > 0 else -1)
    lead_changes = int((signs != signs.shift(1)).sum() - 1) if len(signs) > 1 else 0

    # Count distinct ties after tip-off (excluding initial 0-0 before first score)
    scoring_mask = (ordered["home_score"] > 0) | (ordered["away_score"] > 0)
    after_first = ordered.loc[scoring_mask, "score_margin"]
    is_tied = after_first == 0
    times_tied = int((is_tied & ~is_tied.shift(1, fill_value=False)).sum())

    return {
        "final_home_score": int(ordered["home_score"].iloc[-1]),
        "final_away_score": int(ordered["away_score"].iloc[-1]),
        "max_home_lead": int(max(0, margins.max())),
        "max_away_lead": int(max(0, (-margins).max())),
        "lead_changes": max(0, lead_changes),
        "times_tied": times_tied,
        "total_events": int(len(ordered)),
    }


def compute_quarter_scores(pbp_df: pd.DataFrame) -> pd.DataFrame:
    """Compute points scored by home and away teams in each period."""
    if pbp_df.empty:
        return pd.DataFrame(columns=["period", "period_label", "home_pts", "away_pts"])

    ordered = pbp_df.sort_values("event_num")
    end_by_period = (
        ordered.groupby("period")[["home_score", "away_score"]].max().reset_index()
    )
    end_by_period["home_pts"] = end_by_period["home_score"].diff().fillna(end_by_period["home_score"]).astype(int)
    end_by_period["away_pts"] = end_by_period["away_score"].diff().fillna(end_by_period["away_score"]).astype(int)
    end_by_period["period_label"] = end_by_period["period"].apply(
        lambda p: f"Q{p}" if p <= 4 else f"OT{p - 4}"
    )
    return end_by_period[["period", "period_label", "home_pts", "away_pts"]]


def detect_scoring_runs(
    pbp_df: pd.DataFrame,
    min_net_swing: int = 8,
    window_seconds: float = 240.0,
) -> pd.DataFrame:
    """Detect notable scoring runs where score_margin swings by >= min_net_swing within window_seconds."""
    if pbp_df.empty:
        return pd.DataFrame(columns=["side", "period", "start_clock", "end_clock", "run_margin", "summary"])

    ordered = pbp_df.sort_values(["period", "seconds_elapsed", "event_num"]).reset_index(drop=True)
    # Keep only rows where score changed
    score_changed = (ordered["home_score"] != ordered["home_score"].shift(1)) | (
        ordered["away_score"] != ordered["away_score"].shift(1)
    )
    scoring = ordered.loc[score_changed].reset_index(drop=True)
    if len(scoring) < 2:
        return pd.DataFrame(columns=["side", "period", "start_clock", "end_clock", "run_margin", "summary"])

    runs: list[dict] = []
    used_until_sec = -1.0

    for i in range(len(scoring)):
        start_sec = float(scoring.loc[i, "seconds_elapsed"])
        if start_sec < used_until_sec:
            continue
        best_swing = 0
        best_j = -1
        for j in range(i + 1, len(scoring)):
            end_sec = float(scoring.loc[j, "seconds_elapsed"])
            if end_sec - start_sec > window_seconds:
                break
            swing = int(scoring.loc[j, "score_margin"] - scoring.loc[i, "score_margin"])
            if abs(swing) >= min_net_swing and abs(swing) > abs(best_swing):
                best_swing = swing
                best_j = j

        if best_j != -1:
            dh = int(scoring.loc[best_j, "home_score"] - scoring.loc[i, "home_score"])
            da = int(scoring.loc[best_j, "away_score"] - scoring.loc[i, "away_score"])
            side = "Home" if best_swing > 0 else "Away"
            runs.append(
                {
                    "side": side,
                    "period": int(scoring.loc[best_j, "period"]),
                    "start_clock": str(scoring.loc[i, "clock"]),
                    "end_clock": str(scoring.loc[best_j, "clock"]),
                    "run_margin": abs(best_swing),
                    "summary": f"{dh}-{da} ({side} +{abs(best_swing)})",
                }
            )
            used_until_sec = float(scoring.loc[best_j, "seconds_elapsed"])

    return pd.DataFrame(runs)


def filter_pbp(
    pbp_df: pd.DataFrame,
    periods: list[int] | None = None,
    event_types: list[str] | None = None,
    team_tricode: str | None = None,
    search_text: str | None = None,
) -> pd.DataFrame:
    """Filter play-by-play table for interactive exploration."""
    if pbp_df.empty:
        return pbp_df.copy()
    mask = pd.Series(True, index=pbp_df.index)

    if periods:
        mask &= pbp_df["period"].isin(periods)
    if event_types:
        mask &= pbp_df["event_type"].isin(event_types)
    if team_tricode and team_tricode != "All":
        mask &= pbp_df["team_tricode"] == team_tricode
    if search_text and search_text.strip():
        q = search_text.strip().lower()
        desc_match = pbp_df["description"].fillna("").str.lower().str.contains(q, regex=False)
        player_match = pbp_df["player_name"].fillna("").str.lower().str.contains(q, regex=False)
        mask &= desc_match | player_match

    return pbp_df.loc[mask].sort_values("event_num").copy()
