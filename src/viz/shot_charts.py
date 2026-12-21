"""Interactive Plotly shot chart builders styled with the basketball arena palette."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.analytics.metrics import compute_zone_splits, enrich_shots_df
from src.viz.court import draw_nba_half_court

ZONE_CENTROIDS: dict[str, tuple[float, float]] = {
    "Restricted Area": (0, 20),
    "In The Paint (Non-RA)": (0, 95),
    "Mid-Range": (0, 175),
    "Left Corner 3": (-232, 35),
    "Right Corner 3": (232, 35),
    "Above the Break 3": (0, 275),
    "Backcourt": (0, 385),
}


def plot_shot_scatter(
    df: pd.DataFrame,
    title: str = "NBA Shot Chart",
    height: int = 540,
) -> go.Figure:
    """Create an interactive Made (Swish Green) / Missed (Shot-Clock Red) scatter shot chart."""
    fig = go.Figure()
    if df.empty:
        draw_nba_half_court(fig)
        fig.update_layout(title=title, height=height)
        return fig

    work = df if "result_label" in df.columns else enrich_shots_df(df)
    has_xfg = "xfg_prob" in work.columns

    for made_flag, label, color, symbol in [
        (0, "Fallados", "#FC2F00", "x"),
        (1, "Convertidos", "#27FB6B", "circle"),
    ]:
        sub = work[work["shot_made_flag"] == made_flag]
        if sub.empty:
            continue

        hover_lines = [
            f"<b>{r.player_name}</b> ({'Swish!' if made_flag == 1 else 'Fallado'})<br>"
            f"{r.action_type} · {r.shot_type}<br>"
            f"Zona: {r.shot_zone_basic} ({r.shot_distance:.0f} ft)<br>"
            f"Q{r.period} · {r.minutes_remaining:02d}:{r.seconds_remaining:02d}"
            + (f"<br>xFG%: {r.xfg_prob * 100:.1f}%" if has_xfg and pd.notna(r.xfg_prob) else "")
            for r in sub.itertuples(index=False)
        ]

        fig.add_trace(
            go.Scatter(
                x=sub["loc_x"],
                y=sub["loc_y"],
                mode="markers",
                name=f"{label} ({len(sub)})",
                marker=dict(
                    color=color,
                    symbol=symbol,
                    size=7.5 if made_flag == 1 else 6.5,
                    opacity=0.88 if made_flag == 1 else 0.62,
                    line=dict(width=0.7, color="#020402") if made_flag == 1 else dict(width=1.3),
                ),
                text=hover_lines,
                hovertemplate="%{text}<extra></extra>",
            )
        )

    draw_nba_half_court(fig, layer="below")
    fig.update_layout(
        title=dict(text=title, font=dict(size=16, color="#E8EBF7", family="Gotham, Montserrat, sans-serif")),
        height=height,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.01,
            xanchor="right",
            x=1.0,
            font=dict(color="#E8EBF7"),
        ),
    )
    return fig


def plot_shot_density(
    df: pd.DataFrame,
    title: str = "Mapa de Calor de Lanzamientos",
    height: int = 540,
) -> go.Figure:
    """Create a smooth 2D contour heatmap using the Arena -> Gold -> Shot-Clock Red scale."""
    fig = go.Figure()
    if not df.empty:
        fig.add_trace(
            go.Histogram2dContour(
                x=df["loc_x"],
                y=df["loc_y"],
                colorscale=[
                    [0.0, "rgba(2, 4, 2, 0.0)"],
                    [0.2, "rgba(255, 186, 73, 0.35)"],
                    [0.55, "rgba(255, 186, 73, 0.78)"],
                    [0.82, "rgba(252, 47, 0, 0.88)"],
                    [1.0, "rgba(232, 235, 247, 0.95)"],
                ],
                contours=dict(coloring="heatmap", showlines=True),
                line=dict(width=0.6, color="rgba(232, 235, 247, 0.25)"),
                ncontours=14,
                showscale=True,
                colorbar=dict(title="Frecuencia", tickfont=dict(color="#E8EBF7")),
                hoverinfo="skip",
            )
        )

    draw_nba_half_court(fig, line_color="#E8EBF7", layer="above")
    fig.update_layout(
        title=dict(text=title, font=dict(size=16, color="#E8EBF7", family="Gotham, Montserrat, sans-serif")),
        height=height,
    )
    return fig


def plot_zone_efficiency_court(
    df: pd.DataFrame,
    title: str = "Eficiencia y Volumen por Zona",
    height: int = 540,
) -> go.Figure:
    """Plot zone efficiency bubbles (Shot-Clock Red -> Hardwood Gold -> Swish Green)."""
    fig = go.Figure()
    zones = compute_zone_splits(df)
    if not zones.empty:
        xs, ys, sizes, colors, labels, hovers = [], [], [], [], [], []
        max_fga = max(1, int(zones["fga"].max()))
        for row in zones.itertuples(index=False):
            coords = ZONE_CENTROIDS.get(row.shot_zone_basic)
            if not coords:
                continue
            xs.append(coords[0])
            ys.append(coords[1])
            sizes.append(26 + 44 * np.sqrt(row.fga / max_fga))
            colors.append(row.fg_pct * 100)
            labels.append(f"<b>{row.fg_pct * 100:.1f}%</b><br>({row.fgm}/{row.fga})")
            hovers.append(
                f"<b>{row.shot_zone_basic}</b><br>"
                f"FG: {row.fgm}/{row.fga} ({row.fg_pct * 100:.1f}%)<br>"
                f"eFG%: {row.efg_pct * 100:.1f}% · PPS: {row.pps:.2f}<br>"
                f"Participación: {row.shot_share * 100:.1f}%"
            )

        fig.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="markers+text",
                marker=dict(
                    size=sizes,
                    color=colors,
                    colorscale=[[0.0, "#FC2F00"], [0.5, "#FFBA49"], [1.0, "#27FB6B"]],
                    cmin=25,
                    cmax=70,
                    opacity=0.92,
                    line=dict(color="#020402", width=1.8),
                    colorbar=dict(title="FG%", ticksuffix="%", tickfont=dict(color="#E8EBF7")),
                ),
                text=labels,
                textposition="middle center",
                textfont=dict(size=10, color="#020402", family="Gotham, Montserrat, sans-serif"),
                hovertext=hovers,
                hovertemplate="%{hovertext}<extra></extra>",
                showlegend=False,
            )
        )

    draw_nba_half_court(fig, layer="below")
    fig.update_layout(
        title=dict(text=title, font=dict(size=16, color="#E8EBF7", family="Gotham, Montserrat, sans-serif")),
        height=height,
    )
    return fig


def plot_distance_distribution(
    dist_df: pd.DataFrame,
    title: str = "Volumen y Efectividad (FG%) por Distancia",
    height: int = 350,
) -> go.Figure:
    """Dual-axis chart showing FGA volume (Hardwood Gold bars) and FG% (Swish Green line)."""
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    if not dist_df.empty:
        fig.add_trace(
            go.Bar(
                x=dist_df["distance_bucket"].astype(str),
                y=dist_df["fga"],
                name="Intentos (FGA)",
                marker_color="#FFBA49",
                opacity=0.84,
            ),
            secondary_y=False,
        )
        fig.add_trace(
            go.Scatter(
                x=dist_df["distance_bucket"].astype(str),
                y=dist_df["fg_pct"] * 100,
                name="FG%",
                mode="lines+markers",
                line=dict(color="#27FB6B", width=2.8),
                marker=dict(size=8, color="#27FB6B", line=dict(color="#020402", width=1)),
            ),
            secondary_y=True,
        )

    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color="#E8EBF7", family="Gotham, Montserrat, sans-serif")),
        height=height,
        plot_bgcolor="#090C0A",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Gotham, Montserrat, sans-serif", color="#E8EBF7"),
        margin=dict(l=20, r=20, t=68, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
    )
    fig.update_yaxes(title_text="Intentos (FGA)", secondary_y=False, gridcolor="rgba(232,235,247,0.08)")
    fig.update_yaxes(title_text="FG%", ticksuffix="%", range=[0, 100], secondary_y=True, showgrid=False)
    return fig


def plot_zone_comparison_bar(
    zones_a: pd.DataFrame,
    label_a: str,
    zones_b: pd.DataFrame,
    label_b: str,
    metric: str = "efg_pct",
    title: str = "Comparación de Eficiencia por Zona (eFG%)",
    height: int = 380,
) -> go.Figure:
    """Grouped bar chart comparing two players or teams in Hardwood Gold vs Swish Green."""
    zone_order = [
        "Restricted Area",
        "In The Paint (Non-RA)",
        "Mid-Range",
        "Left Corner 3",
        "Right Corner 3",
        "Above the Break 3",
    ]
    map_a = zones_a.set_index("shot_zone_basic")[metric].to_dict() if not zones_a.empty else {}
    map_b = zones_b.set_index("shot_zone_basic")[metric].to_dict() if not zones_b.empty else {}

    vals_a = [map_a.get(z, 0.0) * 100 for z in zone_order]
    vals_b = [map_b.get(z, 0.0) * 100 for z in zone_order]

    fig = go.Figure()
    fig.add_trace(go.Bar(name=label_a, x=zone_order, y=vals_a, marker_color="#FFBA49"))
    fig.add_trace(go.Bar(name=label_b, x=zone_order, y=vals_b, marker_color="#27FB6B"))

    fig.update_layout(
        barmode="group",
        title=dict(text=title, font=dict(size=15, color="#E8EBF7", family="Gotham, Montserrat, sans-serif")),
        height=height,
        plot_bgcolor="#090C0A",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Gotham, Montserrat, sans-serif", color="#E8EBF7"),
        yaxis=dict(
            title="eFG%" if metric == "efg_pct" else "FG%",
            ticksuffix="%",
            gridcolor="rgba(232,235,247,0.08)",
        ),
        margin=dict(l=20, r=20, t=68, b=30),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
    )
    return fig
