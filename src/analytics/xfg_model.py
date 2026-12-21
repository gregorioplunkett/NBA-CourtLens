"""Expected Field Goal % (xFG%) modeling: Logistic Regression & Random Forest."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.analytics.metrics import enrich_shots_df
from src.config import MODEL_PATH

NUMERIC_FEATURES = [
    "shot_distance",
    "dist_sq",
    "abs_angle",
    "loc_x",
    "loc_y",
    "period",
    "seconds_remaining_period",
    "is_three_int",
    "is_clutch_int",
]

CATEGORICAL_FEATURES = [
    "action_category",
    "shot_zone_basic",
    "shot_zone_area",
]


@dataclass
class XFGModelBundle:
    """Container holding trained xFG% models, CV metrics, and interpretability tables."""

    logit_pipeline: Pipeline
    rf_pipeline: Pipeline
    metrics_comparison: pd.DataFrame
    feature_importance: pd.DataFrame
    logit_coefficients: pd.DataFrame
    calibration_df: pd.DataFrame
    n_samples: int


def build_feature_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Create the model-ready feature matrix from a shots DataFrame."""
    work = df if "action_category" in df.columns else enrich_shots_df(df)
    feats = pd.DataFrame(index=work.index)
    feats["shot_distance"] = work["shot_distance"].astype(float)
    feats["dist_sq"] = feats["shot_distance"] ** 2
    feats["abs_angle"] = work["shot_angle"].abs().astype(float)
    feats["loc_x"] = work["loc_x"].astype(float)
    feats["loc_y"] = work["loc_y"].astype(float)
    feats["period"] = work["period"].astype(float)
    feats["seconds_remaining_period"] = work["seconds_remaining_period"].astype(float)
    feats["is_three_int"] = work["is_three"].astype(int)
    feats["is_clutch_int"] = work["is_clutch"].astype(int)

    for col in CATEGORICAL_FEATURES:
        feats[col] = work[col].fillna("Unknown").astype(str)
    return feats


def _make_preprocessor() -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), NUMERIC_FEATURES),
            (
                "cat",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                CATEGORICAL_FEATURES,
            ),
        ]
    )


def _compute_calibration_bins(y_true: np.ndarray, probs: np.ndarray, n_bins: int = 8) -> pd.DataFrame:
    """Compute reliability/calibration table across probability buckets."""
    tmp = pd.DataFrame({"y": y_true, "p": probs})
    tmp["bin"] = pd.cut(tmp["p"], bins=np.linspace(0.0, 1.0, n_bins + 1), include_lowest=True)
    cal = (
        tmp.groupby("bin", observed=True)
        .agg(
            n_shots=("y", "count"),
            mean_pred=("p", "mean"),
            actual_fg=("y", "mean"),
        )
        .reset_index()
    )
    cal["bin_label"] = cal["bin"].astype(str)
    return cal[["bin_label", "n_shots", "mean_pred", "actual_fg"]]


def train_xfg_models(
    shots_df: pd.DataFrame,
    cv_splits: int = 5,
    random_state: int = 42,
) -> XFGModelBundle:
    """Train and cross-validate Logistic Regression and Random Forest xFG% models."""
    work = enrich_shots_df(shots_df)
    if len(work) < 40:
        raise ValueError(f"Need at least 40 shots to train xFG% models, got {len(work)}.")

    X = build_feature_frame(work)
    y = work["shot_made_flag"].astype(int).to_numpy()

    logit_pipe = Pipeline(
        [
            ("prep", _make_preprocessor()),
            ("clf", LogisticRegression(max_iter=1000, random_state=random_state)),
        ]
    )
    rf_pipe = Pipeline(
        [
            ("prep", _make_preprocessor()),
            (
                "clf",
                RandomForestClassifier(
                    n_estimators=200,
                    max_depth=10,
                    min_samples_leaf=12,
                    random_state=random_state,
                    n_jobs=-1,
                ),
            ),
        ]
    )

    min_class = int(min(np.sum(y == 0), np.sum(y == 1)))
    effective_cv = max(2, min(cv_splits, min_class))
    skf = StratifiedKFold(n_splits=effective_cv, shuffle=True, random_state=random_state)

    logit_oof = cross_val_predict(logit_pipe, X, y, cv=skf, method="predict_proba")[:, 1]
    rf_oof = cross_val_predict(rf_pipe, X, y, cv=skf, method="predict_proba")[:, 1]

    metrics_rows = []
    for name, probs in [("Logistic Regression", logit_oof), ("Random Forest", rf_oof)]:
        metrics_rows.append(
            {
                "model": name,
                "roc_auc": float(roc_auc_score(y, probs)),
                "log_loss": float(log_loss(y, probs)),
                "brier_score": float(brier_score_loss(y, probs)),
                "accuracy": float(np.mean((probs >= 0.5) == y)),
            }
        )
    metrics_df = pd.DataFrame(metrics_rows)

    # Fit final models on full dataset
    logit_pipe.fit(X, y)
    rf_pipe.fit(X, y)

    # Extract feature names after one-hot encoding
    feat_names = list(rf_pipe.named_steps["prep"].get_feature_names_out())
    clean_names = [n.replace("num__", "").replace("cat__", "") for n in feat_names]

    rf_imp = pd.DataFrame(
        {
            "feature": clean_names,
            "importance": rf_pipe.named_steps["clf"].feature_importances_,
        }
    ).sort_values("importance", ascending=False).reset_index(drop=True)

    logit_coef = pd.DataFrame(
        {
            "feature": clean_names,
            "coefficient": logit_pipe.named_steps["clf"].coef_[0],
        }
    )
    logit_coef["abs_coef"] = logit_coef["coefficient"].abs()
    logit_coef = logit_coef.sort_values("abs_coef", ascending=False).drop(columns=["abs_coef"]).reset_index(drop=True)

    cal_logit = _compute_calibration_bins(y, logit_oof)
    cal_logit["model"] = "Logistic Regression"
    cal_rf = _compute_calibration_bins(y, rf_oof)
    cal_rf["model"] = "Random Forest"
    calibration_df = pd.concat([cal_logit, cal_rf], ignore_index=True)

    return XFGModelBundle(
        logit_pipeline=logit_pipe,
        rf_pipeline=rf_pipe,
        metrics_comparison=metrics_df,
        feature_importance=rf_imp,
        logit_coefficients=logit_coef,
        calibration_df=calibration_df,
        n_samples=len(work),
    )


def score_shots_xfg(
    bundle: XFGModelBundle,
    shots_df: pd.DataFrame,
    model_choice: str = "random_forest",
) -> pd.DataFrame:
    """Attach xFG%, expected points, and Shot Making Over Expected to a shots DataFrame."""
    work = enrich_shots_df(shots_df)
    if work.empty:
        return work
    X = build_feature_frame(work)
    pipe = bundle.rf_pipeline if model_choice == "random_forest" else bundle.logit_pipeline
    probs = pipe.predict_proba(X)[:, 1]
    work["xfg_prob"] = probs
    work["expected_points"] = probs * work["shot_value"]
    work["smoe"] = work["shot_made_flag"] - work["xfg_prob"]
    work["poe"] = work["points_scored"] - work["expected_points"]
    return work


def compute_shot_quality_leaderboard(scored_df: pd.DataFrame, min_fga: int = 20) -> pd.DataFrame:
    """Rank players by Shot Making Over Expected (FG% - xFG%) and Points Over Expected."""
    if scored_df.empty or "xfg_prob" not in scored_df.columns:
        return pd.DataFrame()
    grouped = (
        scored_df.groupby(["player_id", "player_name"], dropna=False)
        .agg(
            fga=("shot_made_flag", "count"),
            fgm=("shot_made_flag", "sum"),
            fg_pct=("shot_made_flag", "mean"),
            xfg_pct=("xfg_prob", "mean"),
            pps=("points_scored", "mean"),
            xpps=("expected_points", "mean"),
            points_over_expected=("poe", "sum"),
            avg_distance=("shot_distance", "mean"),
        )
        .reset_index()
    )
    grouped = grouped[grouped["fga"] >= min_fga].copy()
    grouped["smoe"] = grouped["fg_pct"] - grouped["xfg_pct"]
    return grouped.sort_values("smoe", ascending=False).reset_index(drop=True)


def save_model_bundle(bundle: XFGModelBundle, path: Path | None = None) -> Path:
    """Persist trained model bundle to disk with joblib."""
    target = path or MODEL_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, target)
    return target


def load_model_bundle(path: Path | None = None) -> XFGModelBundle | None:
    """Load persisted model bundle if available."""
    target = path or MODEL_PATH
    if not target.exists():
        return None
    return joblib.load(target)
