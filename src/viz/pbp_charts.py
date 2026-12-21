"""Interactive Plotly charts for Play-by-Play game flow styled with the arena palette."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go


def plot_lead_tracker(
    pbp_df: pd.DataFrame,
    home_label: str = "Local",
    away_label: str = "Visitante",
    title: str = "Pulso del Partido (Lead Tracker)",
    height: int = 390,
) -> go.Figure:
    """Plot score margin (Home - Away) across game minutes with quarter markers."""
    fig = go.Figure()
    if pbp_df.empty:
        fig.update_layout(title=title, height=height)
        return fig

    ordered = pbp_df.sort_values(["period", "seconds_elapsed", "event_num"]).copy()
    ordered["minutes_elapsed"] = ordered["seconds_elapsed"] / 60.0
    margin = ordered["score_margin"].fillna(0).astype(float)

    pos_margin = np.maximum(margin, 0)
    neg_margin = np.minimum(margin, 0)

    hover_text = [
        f"<b>Q{r.period} · {r.clock}</b><br>"
        f"{home_label} {r.home_score} - {r.away_score} {away_label} (Dif: {r.score_margin:+d})<br>"
        f"{r.description}"
        for r in ordered.itertuples(index=False)
    ]

    fig.add_trace(
        go.Scatter(
            x=ordered["minutes_elapsed"],
            y=pos_margin,
            mode="lines",
            name=f"Ventaja {home_label}",
            line=dict(color="#FFBA49", width=2.0),
            fill="tozeroy",
            fillcolor="rgba(255, 186, 73, 0.28)",
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=ordered["minutes_elapsed"],
            y=neg_margin,
            mode="lines",
            name=f"Ventaja {away_label}",
            line=dict(color="#FC2F00", width=2.0),
            fill="tozeroy",
            fillcolor="rgba(252, 47, 0, 0.25)",
            hoverinfo="skip",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=ordered["minutes_elapsed"],
            y=margin,
            mode="lines",
            name="Diferencia",
            line=dict(color="#E8EBF7", width=1.6),
            text=hover_text,
            hovertemplate="%{text}<extra></extra>",
            showlegend=False,
        )
    )

    max_min = max(48.0, float(ordered["minutes_elapsed"].max()))
    for q_mark, q_lbl in [(12, "Q2"), (24, "Q3"), (36, "Q4"), (48, "OT")]:
        if q_mark < max_min:
            fig.add_vline(
                x=q_mark,
                line_dash="dot",
                line_color="rgba(232,235,247,0.32)",
                annotation_text=q_lbl,
                annotation_font_color="#FFBA49",
            )
    fig.add_hline(y=0, line_color="#27FB6B", line_width=1.2, line_dash="solid")

    fig.update_layout(
        title=dict(text=title, font=dict(size=16, color="#E8EBF7", family="Gotham, Montserrat, sans-serif")),
        height=height,
        plot_bgcolor="#090C0A",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Gotham, Montserrat, sans-serif", color="#E8EBF7"),
        xaxis=dict(title="Minutos de partido", gridcolor="rgba(232,235,247,0.08)"),
        yaxis=dict(title=f"Diferencia ({home_label} - {away_label})", gridcolor="rgba(232,235,247,0.08)"),
        margin=dict(l=20, r=20, t=68, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
    )
    return fig


def plot_quarter_scoring(
    quarter_df: pd.DataFrame,
    home_label: str = "Local",
    away_label: str = "Visitante",
    height: int = 310,
) -> go.Figure:
    """Grouped bar chart of points scored per quarter."""
    fig = go.Figure()
    if not quarter_df.empty:
        fig.add_trace(
            go.Bar(
                name=home_label,
                x=quarter_df["period_label"],
                y=quarter_df["home_pts"],
                marker_color="#FFBA49",
                text=quarter_df["home_pts"],
                textposition="outside",
            )
        )
        fig.add_trace(
            go.Bar(
                name=away_label,
                x=quarter_df["period_label"],
                y=quarter_df["away_pts"],
                marker_color="#FC2F00",
                text=quarter_df["away_pts"],
                textposition="outside",
            )
        )
    fig.update_layout(
        barmode="group",
        title=dict(text="Puntos por Cuarto", font=dict(size=15, color="#E8EBF7", family="Gotham, Montserrat, sans-serif")),
        height=height,
        plot_bgcolor="#090C0A",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Gotham, Montserrat, sans-serif", color="#E8EBF7"),
        yaxis=dict(title="Puntos", gridcolor="rgba(232,235,247,0.08)"),
        margin=dict(l=20, r=20, t=68, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
    )
    return fig
