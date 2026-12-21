"""Shot-chart feature engineering, filtering, and shooting efficiency metrics."""

from __future__ import annotations

import numpy as np
import pandas as pd


def categorize_action_type(action: str | None) -> str:
    """Group granular NBA action_type strings into clean analytical categories."""
    if not action or not isinstance(action, str):
        return "Other"
    low = action.lower()
    if "dunk" in low:
        return "Dunk"
    if "layup" in low or "finger roll" in low or "tip" in low:
        return "Layup / Rim"
    if "hook" in low or "float" in low or "bank" in low:
        return "Floater / Hook"
    if "step back" in low or "fadeaway" in low or "turnaround" in low:
        return "Step Back / Fadeaway"
    if "pullup" in low or "pull-up" in low or "driving" in low or "running" in low:
        return "Pullup / Off-Dribble"
    if "jump" in low:
        return "Catch & Shoot / Jumper"
    return "Other"


def enrich_shots_df(df: pd.DataFrame) -> pd.DataFrame:
    """Add derived basketball analytics columns to a shots DataFrame."""
    if df.empty:
        return df.copy()
    out = df.copy()

    out["shot_made_flag"] = pd.to_numeric(out["shot_made_flag"], errors="coerce").fillna(0).astype(int)
    out["shot_distance"] = pd.to_numeric(out["shot_distance"], errors="coerce").fillna(0.0)
    out["loc_x"] = pd.to_numeric(out["loc_x"], errors="coerce").fillna(0.0)
    out["loc_y"] = pd.to_numeric(out["loc_y"], errors="coerce").fillna(0.0)
    out["period"] = pd.to_numeric(out["period"], errors="coerce").fillna(1).astype(int)
    out["minutes_remaining"] = pd.to_numeric(out["minutes_remaining"], errors="coerce").fillna(0).astype(int)
    out["seconds_remaining"] = pd.to_numeric(out["seconds_remaining"], errors="coerce").fillna(0).astype(int)

    out["is_three"] = out["shot_type"].fillna("").astype(str).str.contains("3PT", case=False)
    out["shot_value"] = np.where(out["is_three"], 3, 2)
    out["points_scored"] = out["shot_made_flag"] * out["shot_value"]
    out["seconds_remaining_period"] = out["minutes_remaining"] * 60 + out["seconds_remaining"]
    out["is_clutch"] = (out["period"] >= 4) & (out["seconds_remaining_period"] <= 300)
    out["shot_angle"] = np.degrees(np.arctan2(out["loc_x"], np.maximum(out["loc_y"], -47.5)))
    out["action_category"] = out["action_type"].apply(categorize_action_type)
    out["result_label"] = np.where(out["shot_made_flag"] == 1, "Made", "Missed")
    return out


def filter_shots(
    df: pd.DataFrame,
    periods: list[int] | None = None,
    shot_values: list[int] | None = None,
    action_categories: list[str] | None = None,
    zones: list[str] | None = None,
    distance_range: tuple[float, float] | None = None,
    made_filter: str = "All",
    clutch_only: bool = False,
) -> pd.DataFrame:
    """Apply interactive dashboard filters to an enriched shots DataFrame."""
    if df.empty:
        return df.copy()
    mask = pd.Series(True, index=df.index)

    if periods:
        mask &= df["period"].isin(periods)
    if shot_values:
        mask &= df["shot_value"].isin(shot_values)
    if action_categories:
        mask &= df["action_category"].isin(action_categories)
    if zones:
        mask &= df["shot_zone_basic"].isin(zones)
    if distance_range is not None:
        lo, hi = distance_range
        mask &= (df["shot_distance"] >= lo) & (df["shot_distance"] <= hi)
    if made_filter == "Made":
        mask &= df["shot_made_flag"] == 1
    elif made_filter == "Missed":
        mask &= df["shot_made_flag"] == 0
    if clutch_only:
        mask &= df["is_clutch"]

    return df.loc[mask].copy()


def compute_shooting_summary(df: pd.DataFrame) -> dict[str, float | int]:
    """Compute core and advanced shooting metrics (FG%, 3P%, eFG%, PPS)."""
    if df.empty:
        return {
            "fga": 0,
            "fgm": 0,
            "fg_pct": 0.0,
            "fg2a": 0,
            "fg2m": 0,
            "fg2_pct": 0.0,
            "fg3a": 0,
            "fg3m": 0,
            "fg3_pct": 0.0,
            "efg_pct": 0.0,
            "pps": 0.0,
            "three_pt_rate": 0.0,
            "avg_distance": 0.0,
            "points_from_fg": 0,
        }

    work = df if "is_three" in df.columns else enrich_shots_df(df)
    fga = int(len(work))
    fgm = int(work["shot_made_flag"].sum())
    threes = work[work["is_three"]]
    twos = work[~work["is_three"]]

    fg3a = int(len(threes))
    fg3m = int(threes["shot_made_flag"].sum())
    fg2a = int(len(twos))
    fg2m = int(twos["shot_made_flag"].sum())
    points = int(work["points_scored"].sum())

    return {
        "fga": fga,
        "fgm": fgm,
        "fg_pct": fgm / fga if fga else 0.0,
        "fg2a": fg2a,
        "fg2m": fg2m,
        "fg2_pct": fg2m / fg2a if fg2a else 0.0,
        "fg3a": fg3a,
        "fg3m": fg3m,
        "fg3_pct": fg3m / fg3a if fg3a else 0.0,
        "efg_pct": (fgm + 0.5 * fg3m) / fga if fga else 0.0,
        "pps": points / fga if fga else 0.0,
        "three_pt_rate": fg3a / fga if fga else 0.0,
        "avg_distance": float(work["shot_distance"].mean()) if fga else 0.0,
        "points_from_fg": points,
    }


def compute_zone_splits(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate shooting volume and efficiency by NBA basic shot zone."""
    if df.empty:
        return pd.DataFrame(
            columns=["shot_zone_basic", "fga", "fgm", "fg_pct", "efg_pct", "pps", "shot_share"]
        )
    work = df if "points_scored" in df.columns else enrich_shots_df(df)
    total_fga = len(work)

    grouped = (
        work.groupby("shot_zone_basic", dropna=False)
        .agg(
            fga=("shot_made_flag", "count"),
            fgm=("shot_made_flag", "sum"),
            fg3m=("shot_made_flag", lambda s: int((s * work.loc[s.index, "is_three"]).sum())),
            points=("points_scored", "sum"),
        )
        .reset_index()
    )
    grouped["fg_pct"] = grouped["fgm"] / grouped["fga"]
    grouped["efg_pct"] = (grouped["fgm"] + 0.5 * grouped["fg3m"]) / grouped["fga"]
    grouped["pps"] = grouped["points"] / grouped["fga"]
    grouped["shot_share"] = grouped["fga"] / total_fga
    return grouped.sort_values("fga", ascending=False).reset_index(drop=True)


def compute_distance_profile(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate shooting accuracy and volume across distance buckets."""
    if df.empty:
        return pd.DataFrame(columns=["distance_bucket", "fga", "fgm", "fg_pct", "pps"])
    work = df if "points_scored" in df.columns else enrich_shots_df(df)
    bins = [-1, 4, 9, 14, 19, 24, 29, 100]
    labels = ["0-4 ft", "5-9 ft", "10-14 ft", "15-19 ft", "20-24 ft", "25-29 ft", "30+ ft"]
    work = work.copy()
    work["distance_bucket"] = pd.cut(work["shot_distance"], bins=bins, labels=labels)
    grouped = (
        work.groupby("distance_bucket", observed=False)
        .agg(
            fga=("shot_made_flag", "count"),
            fgm=("shot_made_flag", "sum"),
            points=("points_scored", "sum"),
        )
        .reset_index()
    )
    grouped["fg_pct"] = np.where(grouped["fga"] > 0, grouped["fgm"] / grouped["fga"], 0.0)
    grouped["pps"] = np.where(grouped["fga"] > 0, grouped["points"] / grouped["fga"], 0.0)
    return grouped
