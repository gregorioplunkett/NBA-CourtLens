"""CLI script to train and evaluate the xFG% models on cached SQLite shots."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.analytics.xfg_model import (  # noqa: E402
    compute_shot_quality_leaderboard,
    save_model_bundle,
    score_shots_xfg,
    train_xfg_models,
)
from src.data import db  # noqa: E402


def main() -> None:
    shots = db.query_df("SELECT * FROM shots")
    if shots.empty:
        print("No shots found in SQLite. Run scripts/seed_data.py first.")
        sys.exit(1)

    bundle = train_xfg_models(shots, cv_splits=5)
    saved_path = save_model_bundle(bundle)

    print(f"Trained xFG% models on {bundle.n_samples:,} shots -> saved to {saved_path}\n")
    print("5-Fold Stratified CV Metrics:")
    print(bundle.metrics_comparison.to_string(index=False))

    scored = score_shots_xfg(bundle, shots, model_choice="random_forest")
    lb = compute_shot_quality_leaderboard(scored, min_fga=50)
    if not lb.empty:
        print("\nTop Players by Shot Making Over Expected (SMOE = FG% - xFG%):")
        print(
            lb[["player_name", "fga", "fg_pct", "xfg_pct", "smoe", "points_over_expected"]]
            .head(10)
            .to_string(index=False)
        )


if __name__ == "__main__":
    main()
