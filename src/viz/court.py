"""Vector NBA half-court drawing utilities for Plotly figures."""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go


def _arc_path(
    x_center: float,
    y_center: float,
    radius: float,
    start_angle_deg: float,
    end_angle_deg: float,
    n_points: int = 80,
) -> str:
    """Build an SVG path string for a circular arc in NBA court coordinates."""
    angles = np.linspace(np.radians(start_angle_deg), np.radians(end_angle_deg), n_points)
    xs = x_center + radius * np.cos(angles)
    ys = y_center + radius * np.sin(angles)
    cmds = [f"M {xs[0]:.2f},{ys[0]:.2f}"] + [f"L {x:.2f},{y:.2f}" for x, y in zip(xs[1:], ys[1:])]
    return " ".join(cmds)


def draw_nba_half_court(
    fig: go.Figure,
    line_color: str = "#E8EBF7",
    court_bg: str = "#090C0A",
    paper_bg: str = "rgba(0,0,0,0)",
    line_width: float = 1.6,
    layer: str = "above",
) -> go.Figure:
    """Add official NBA half-court vector geometry styled with the arena palette.

    NBA stats coordinates are in tenths of a foot with hoop center at (0, 0):
    X in [-250, 250] (50 ft wide), Y in [-47.5, 422.5] (47 ft half-court).
    """
    line_style = dict(color=line_color, width=line_width)
    gold_line = dict(color="#FFBA49", width=line_width)
    dashed_gold = dict(color="#FFBA49", width=line_width, dash="dash")

    # 3-point arc meets corner lines at x = +-220, y = sqrt(237.5^2 - 220^2) ≈ 89.48
    angle_corner = np.degrees(np.arccos(220.0 / 237.5))

    shapes = [
        # Subtle warm paint fill (only when court lines sit below data)
        dict(
            type="rect",
            x0=-80,
            y0=-47.5,
            x1=80,
            y1=142.5,
            fillcolor="rgba(255, 186, 73, 0.08)",
            line=gold_line,
            layer="below",
        ),
        # Outer half-court boundary
        dict(type="rect", x0=-250, y0=-47.5, x1=250, y1=422.5, line=line_style, layer=layer),
        # Outer paint outline
        dict(type="rect", x0=-80, y0=-47.5, x1=80, y1=142.5, line=gold_line, layer=layer),
        # Inner paint (12 ft wide)
        dict(type="rect", x0=-60, y0=-47.5, x1=60, y1=142.5, line=dict(color="rgba(255,186,73,0.45)", width=1.2), layer=layer),
        # Backboard
        dict(type="line", x0=-30, y0=-7.5, x1=30, y1=-7.5, line=dict(color="#E8EBF7", width=2.6), layer=layer),
        # Hoop rim in Shot-Clock Red
        dict(type="circle", x0=-7.5, y0=-7.5, x1=7.5, y1=7.5, line=dict(color="#FC2F00", width=2.4), layer=layer),
        # Restricted area arc (4 ft radius)
        dict(type="path", path=_arc_path(0, 0, 40, 0, 180, 50), line=gold_line, layer=layer),
        # Free throw top arc (solid) & bottom arc (dashed)
        dict(type="path", path=_arc_path(0, 142.5, 60, 0, 180, 60), line=gold_line, layer=layer),
        dict(type="path", path=_arc_path(0, 142.5, 60, 180, 360, 60), line=dashed_gold, layer=layer),
        # Corner 3-point lines
        dict(type="line", x0=-220, y0=-47.5, x1=-220, y1=89.48, line=line_style, layer=layer),
        dict(type="line", x0=220, y0=-47.5, x1=220, y1=89.48, line=line_style, layer=layer),
        # 3-point arc (23.75 ft radius)
        dict(
            type="path",
            path=_arc_path(0, 0, 237.5, angle_corner, 180 - angle_corner, 100),
            line=line_style,
            layer=layer,
        ),
        # Center court arcs
        dict(type="path", path=_arc_path(0, 422.5, 60, 180, 360, 60), line=gold_line, layer=layer),
        dict(type="path", path=_arc_path(0, 422.5, 20, 180, 360, 40), line=gold_line, layer=layer),
    ]

    fig.update_layout(
        shapes=shapes,
        plot_bgcolor=court_bg,
        paper_bgcolor=paper_bg,
        font=dict(family="Gotham, Montserrat, sans-serif", color="#E8EBF7"),
        xaxis=dict(
            range=[-255, 255],
            showgrid=False,
            zeroline=False,
            showticklabels=False,
            fixedrange=False,
        ),
        yaxis=dict(
            range=[-52.5, 427.5],
            scaleanchor="x",
            scaleratio=1,
            showgrid=False,
            zeroline=False,
            showticklabels=False,
            fixedrange=False,
        ),
        margin=dict(l=12, r=12, t=54, b=12),
    )
    return fig
