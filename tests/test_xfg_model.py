"""Unit tests for the xFG% shot quality modeling pipeline."""

import numpy as np
import pandas as pd

from src.analytics.xfg_model import (
    compute_shot_quality_leaderboard,
    score_shots_xfg,
    train_xfg_models,
)


def _synthetic_shots(n: int = 240) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    distances = rng.uniform(0.5, 28.0, size=n)
    angles = rng.uniform(-np.pi / 2, np.pi / 2, size=n)
    loc_x = distances * 10 * np.sin(angles)
    loc_y = distances * 10 * np.cos(angles)
    is_three = distances >= 23.75

    # Realistic probability curve: closer shots have higher make probability
    true_prob = np.clip(0.68 - 0.014 * distances, 0.2, 0.85)
    made = (rng.random(n) < true_prob).astype(int)

    players = rng.choice(["Stephen Curry", "Nikola Jokic", "LeBron James"], size=n)
    player_ids = [{"Stephen Curry": 1, "Nikola Jokic": 2, "LeBron James": 3}[p] for p in players]

    return pd.DataFrame(
        {
            "game_id": [f"00{i // 20}" for i in range(n)],
            "game_event_id": np.arange(n),
            "player_id": player_ids,
            "player_name": players,
            "team_id": 1,
            "team_name": "Test Team",
            "season": "2025-26",
            "period": rng.integers(1, 5, size=n),
            "minutes_remaining": rng.integers(0, 12, size=n),
            "seconds_remaining": rng.integers(0, 60, size=n),
            "action_type": np.where(distances < 4, "Driving Layup Shot", "Jump Shot"),
            "shot_type": np.where(is_three, "3PT Field Goal", "2PT Field Goal"),
            "shot_zone_basic": np.where(
                distances < 4,
                "Restricted Area",
                np.where(is_three, "Above the Break 3", "Mid-Range"),
            ),
            "shot_zone_area": "Center(C)",
            "shot_distance": distances,
            "loc_x": loc_x,
            "loc_y": loc_y,
            "shot_made_flag": made,
        }
    )


def test_train_and_score_xfg_models() -> None:
    df = _synthetic_shots(240)
    bundle = train_xfg_models(df, cv_splits=4, random_state=42)

    assert len(bundle.metrics_comparison) == 2
    assert (bundle.metrics_comparison["roc_auc"] > 0.55).all()
    assert not bundle.feature_importance.empty
    assert not bundle.logit_coefficients.empty

    scored = score_shots_xfg(bundle, df, model_choice="random_forest")
    assert "xfg_prob" in scored.columns
    assert scored["xfg_prob"].between(0.0, 1.0).all()

    lb = compute_shot_quality_leaderboard(scored, min_fga=10)
    assert len(lb) == 3
    assert "smoe" in lb.columns
