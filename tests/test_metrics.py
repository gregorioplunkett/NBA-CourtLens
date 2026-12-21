"""Unit tests for shooting and play-by-play analytics."""

import pandas as pd
import pytest

from src.analytics.metrics import (
    compute_distance_profile,
    compute_shooting_summary,
    compute_zone_splits,
    enrich_shots_df,
    filter_shots,
)
from src.analytics.pbp_metrics import (
    compute_game_flow_summary,
    compute_quarter_scores,
    detect_scoring_runs,
)


def _sample_shots() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "game_id": "001",
                "game_event_id": 1,
                "player_id": 201939,
                "player_name": "Stephen Curry",
                "team_id": 1610612744,
                "team_name": "Golden State Warriors",
                "season": "2025-26",
                "period": 1,
                "minutes_remaining": 10,
                "seconds_remaining": 30,
                "action_type": "Pullup Jump shot",
                "shot_type": "3PT Field Goal",
                "shot_zone_basic": "Above the Break 3",
                "shot_zone_area": "Center(C)",
                "shot_distance": 26,
                "loc_x": 10,
                "loc_y": 260,
                "shot_made_flag": 1,
            },
            {
                "game_id": "001",
                "game_event_id": 2,
                "player_id": 201939,
                "player_name": "Stephen Curry",
                "team_id": 1610612744,
                "team_name": "Golden State Warriors",
                "season": "2025-26",
                "period": 4,
                "minutes_remaining": 2,
                "seconds_remaining": 15,
                "action_type": "Driving Layup Shot",
                "shot_type": "2PT Field Goal",
                "shot_zone_basic": "Restricted Area",
                "shot_zone_area": "Center(C)",
                "shot_distance": 2,
                "loc_x": -5,
                "loc_y": 15,
                "shot_made_flag": 1,
            },
            {
                "game_id": "001",
                "game_event_id": 3,
                "player_id": 201939,
                "player_name": "Stephen Curry",
                "team_id": 1610612744,
                "team_name": "Golden State Warriors",
                "season": "2025-26",
                "period": 4,
                "minutes_remaining": 1,
                "seconds_remaining": 0,
                "action_type": "Step Back Jump shot",
                "shot_type": "3PT Field Goal",
                "shot_zone_basic": "Above the Break 3",
                "shot_zone_area": "Left Side Center(LC)",
                "shot_distance": 28,
                "loc_x": -120,
                "loc_y": 250,
                "shot_made_flag": 0,
            },
        ]
    )


def test_enrich_and_shooting_summary() -> None:
    df = enrich_shots_df(_sample_shots())
    summary = compute_shooting_summary(df)

    assert summary["fga"] == 3
    assert summary["fgm"] == 2
    assert summary["fg3a"] == 2
    assert summary["fg3m"] == 1
    assert summary["points_from_fg"] == 5
    # eFG% = (2 + 0.5 * 1) / 3 = 2.5 / 3
    assert summary["efg_pct"] == pytest.approx(2.5 / 3.0)
    assert summary["pps"] == pytest.approx(5.0 / 3.0)


def test_filter_shots_clutch_and_zones() -> None:
    df = enrich_shots_df(_sample_shots())
    clutch = filter_shots(df, clutch_only=True)
    assert len(clutch) == 2

    made_only = filter_shots(df, made_filter="Made")
    assert len(made_only) == 2

    zones = compute_zone_splits(df)
    assert set(zones["shot_zone_basic"]) == {"Above the Break 3", "Restricted Area"}

    dist = compute_distance_profile(df)
    assert dist["fga"].sum() == 3


def test_pbp_game_flow_and_runs() -> None:
    pbp = pd.DataFrame(
        [
            {"game_id": "001", "event_num": 1, "period": 1, "clock": "11:40", "seconds_elapsed": 20.0, "home_score": 2, "away_score": 0, "score_margin": 2},
            {"game_id": "001", "event_num": 2, "period": 1, "clock": "11:00", "seconds_elapsed": 60.0, "home_score": 2, "away_score": 2, "score_margin": 0},
            {"game_id": "001", "event_num": 3, "period": 1, "clock": "10:10", "seconds_elapsed": 110.0, "home_score": 2, "away_score": 5, "score_margin": -3},
            {"game_id": "001", "event_num": 4, "period": 2, "clock": "09:00", "seconds_elapsed": 900.0, "home_score": 12, "away_score": 5, "score_margin": 7},
            {"game_id": "001", "event_num": 5, "period": 2, "clock": "08:00", "seconds_elapsed": 960.0, "home_score": 22, "away_score": 5, "score_margin": 17},
        ]
    )
    flow = compute_game_flow_summary(pbp)
    assert flow["final_home_score"] == 22
    assert flow["final_away_score"] == 5
    assert flow["max_home_lead"] == 17
    assert flow["max_away_lead"] == 3
    assert flow["lead_changes"] == 2
    assert flow["times_tied"] == 1

    quarters = compute_quarter_scores(pbp)
    assert list(quarters["home_pts"]) == [2, 20]
    assert list(quarters["away_pts"]) == [5, 0]

    runs = detect_scoring_runs(pbp, min_net_swing=8, window_seconds=240.0)
    assert not runs.empty
    assert runs.iloc[0]["side"] == "Home"
    assert runs.iloc[0]["run_margin"] >= 10
