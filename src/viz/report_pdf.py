"""PDF and CSV shot-chart report generators styled with the NBA CourtLens palette."""

from __future__ import annotations

import io
import unicodedata
from datetime import date

import matplotlib
import numpy as np
import pandas as pd
from fpdf import FPDF

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Arc, Circle, Rectangle  # noqa: E402

from src.analytics.metrics import (  # noqa: E402
    compute_shooting_summary,
    compute_zone_splits,
    enrich_shots_df,
)

EXPORT_COLUMNS = [
    "game_date",
    "game_id",
    "vtm",
    "htm",
    "player_name",
    "team_name",
    "season",
    "period",
    "minutes_remaining",
    "seconds_remaining",
    "action_type",
    "action_category",
    "shot_type",
    "shot_zone_basic",
    "shot_zone_area",
    "shot_distance",
    "loc_x",
    "loc_y",
    "shot_made_flag",
    "result_label",
    "points_scored",
    "is_clutch",
]


def _clean_str(val: object) -> str:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return ""
    s = str(val).strip()
    return "" if s.lower() in {"none", "nan"} else s


def _format_game_date(raw: object) -> str:
    s = _clean_str(raw)
    if len(s) == 8 and s.isdigit():
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    return s[:10]


def _format_matchup(vtm: object, htm: object) -> str:
    v, h = _clean_str(vtm), _clean_str(htm)
    if v and h:
        return f"{v} @ {h}"
    return v or h or "-"


def _single_game_label(work: pd.DataFrame) -> str | None:
    """Return a concise matchup + date string if all shots belong to a single game."""
    if work.empty or "game_id" not in work.columns:
        return None
    unique_games = work["game_id"].dropna().astype(str).unique()
    if len(unique_games) != 1:
        return None
    first = work.iloc[0]
    matchup = _format_matchup(first.get("vtm"), first.get("htm"))
    gdate = _format_game_date(first.get("game_date"))
    if matchup != "-" and gdate:
        return f"{matchup} ({gdate})"
    if matchup != "-":
        return matchup
    return gdate or None


def _latin_safe(text: object) -> str:
    """Convert text safely to Latin-1 for standard PDF core fonts (handles Jokić, Dončić, etc.)."""
    s = "" if text is None or (isinstance(text, float) and np.isnan(text)) else str(text)
    nfkd = unicodedata.normalize("NFKD", s)
    stripped = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return stripped.encode("latin-1", "replace").decode("latin-1")


def generate_shots_csv_bytes(df: pd.DataFrame) -> bytes:
    """Export enriched shots DataFrame as UTF-8-SIG CSV bytes (Excel-friendly)."""
    work = enrich_shots_df(df)
    cols = [c for c in EXPORT_COLUMNS if c in work.columns]
    return work[cols].to_csv(index=False).encode("utf-8-sig")


def render_shot_chart_png(df: pd.DataFrame, title: str = "NBA Shot Chart") -> bytes:
    """Render a crisp NBA half-court scatter plot as PNG bytes using the arena palette."""
    work = enrich_shots_df(df)
    fig, ax = plt.subplots(figsize=(6.4, 5.9), dpi=180)
    fig.patch.set_facecolor("#090C0A")
    ax.set_facecolor("#090C0A")

    # Paint fill & court lines
    ax.add_patch(Rectangle((-80, -47.5), 160, 190, facecolor="#FFBA49", alpha=0.10, edgecolor="#FFBA49", lw=1.4, zorder=1))
    ax.add_patch(Rectangle((-250, -47.5), 500, 470, fill=False, edgecolor="#E8EBF7", lw=1.5, zorder=2))
    ax.add_patch(Rectangle((-60, -47.5), 120, 190, fill=False, edgecolor="#FFBA49", alpha=0.45, lw=1.0, zorder=2))
    ax.plot([-30, 30], [-7.5, -7.5], color="#E8EBF7", lw=2.4, zorder=3)
    ax.add_patch(Circle((0, 0), radius=7.5, fill=False, edgecolor="#FC2F00", lw=2.2, zorder=3))
    ax.add_patch(Arc((0, 0), 80, 80, theta1=0, theta2=180, edgecolor="#FFBA49", lw=1.3, zorder=2))
    ax.add_patch(Arc((0, 142.5), 120, 120, theta1=0, theta2=180, edgecolor="#FFBA49", lw=1.3, zorder=2))
    ax.add_patch(Arc((0, 142.5), 120, 120, theta1=180, theta2=360, edgecolor="#FFBA49", lw=1.2, ls="--", zorder=2))

    # 3-point lines & arc
    angle_corner = float(np.degrees(np.arccos(220.0 / 237.5)))
    ax.plot([-220, -220], [-47.5, 89.48], color="#E8EBF7", lw=1.5, zorder=2)
    ax.plot([220, 220], [-47.5, 89.48], color="#E8EBF7", lw=1.5, zorder=2)
    ax.add_patch(
        Arc((0, 0), 475, 475, theta1=angle_corner, theta2=180 - angle_corner, edgecolor="#E8EBF7", lw=1.5, zorder=2)
    )
    ax.add_patch(Arc((0, 422.5), 120, 120, theta1=180, theta2=360, edgecolor="#FFBA49", lw=1.3, zorder=2))

    # Plot missed & made shots
    missed = work[work["shot_made_flag"] == 0]
    made = work[work["shot_made_flag"] == 1]

    if not missed.empty:
        ax.scatter(
            missed["loc_x"],
            missed["loc_y"],
            c="#FC2F00",
            marker="x",
            s=22,
            alpha=0.62,
            linewidths=1.1,
            label=f"Fallados ({len(missed)})",
            zorder=4,
        )
    if not made.empty:
        ax.scatter(
            made["loc_x"],
            made["loc_y"],
            c="#27FB6B",
            marker="o",
            s=26,
            alpha=0.88,
            edgecolors="#020402",
            linewidths=0.45,
            label=f"Convertidos ({len(made)})",
            zorder=5,
        )

    ax.set_xlim(-255, 255)
    ax.set_ylim(-52.5, 427.5)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(title, color="#E8EBF7", fontsize=11.5, pad=10, fontweight="light")
    leg = ax.legend(loc="upper right", frameon=True, facecolor="#020402", edgecolor="#FFBA49", fontsize=8.5)
    for txt in leg.get_texts():
        txt.set_color("#E8EBF7")

    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", facecolor=fig.get_facecolor(), dpi=180)
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()


class _CourtLensPDF(FPDF):
    def footer(self) -> None:
        self.set_y(-12)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(120, 128, 140)
        self.cell(
            0,
            6,
            _latin_safe(f"NBA CourtLens · Reporte generado el {date.today().isoformat()} · Pagina {self.page_no()}"),
            align="C",
        )


def generate_shots_pdf_bytes(
    df: pd.DataFrame,
    entity_name: str,
    season: str,
    entity_type: str = "Jugador",
    max_shot_rows: int = 40,
) -> bytes:
    """Build a polished multi-section PDF shot report (KPIs, Shot Chart PNG, Zone Splits, Shot Log)."""
    work = enrich_shots_df(df)
    summary = compute_shooting_summary(work)
    zones = compute_zone_splits(work)

    pdf = _CourtLensPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Dark Arena Header Banner (#020402 + #FC2F00 / #FFBA49 accent bar)
    pdf.set_fill_color(2, 4, 2)
    pdf.rect(0, 0, 210, 34, style="F")
    pdf.set_fill_color(252, 47, 0)
    pdf.rect(0, 0, 105, 2.5, style="F")
    pdf.set_fill_color(255, 186, 73)
    pdf.rect(105, 0, 70, 2.5, style="F")
    pdf.set_fill_color(39, 251, 107)
    pdf.rect(175, 0, 35, 2.5, style="F")

    pdf.set_xy(14, 8)
    pdf.set_font("Helvetica", "B", 17)
    pdf.set_text_color(232, 235, 247)
    pdf.cell(0, 8, _latin_safe(f"NBA CourtLens  |  {entity_name}"), new_x="LMARGIN", new_y="NEXT")

    single_game = _single_game_label(work)
    n_games = int(work["game_id"].dropna().astype(str).nunique()) if "game_id" in work.columns else 0
    if single_game:
        subtitle = f"Planilla de Tiros ({entity_type}) · Temp. {season} · Partido: {single_game} · {summary['fga']:,} tiros"
        chart_title = f"{entity_name} · {single_game}"
    elif n_games > 1:
        subtitle = f"Planilla de Tiros ({entity_type}) · Temp. {season} · {n_games} partidos · {summary['fga']:,} tiros"
        chart_title = f"{entity_name} · {season}"
    else:
        subtitle = f"Planilla de Tiros ({entity_type}) · Temporada {season} · {summary['fga']:,} lanzamientos"
        chart_title = f"{entity_name} · {season}"

    pdf.set_x(14)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(255, 186, 73)
    pdf.cell(
        0,
        6,
        _latin_safe(subtitle),
        new_x="LMARGIN",
        new_y="NEXT",
    )

    # KPI Scoreboard Strip
    kpis = [
        ("FGM / FGA", f"{summary['fgm']} / {summary['fga']}"),
        ("FG%", f"{summary['fg_pct'] * 100:.1f}%"),
        ("3P%", f"{summary['fg3_pct'] * 100:.1f}%"),
        ("eFG%", f"{summary['efg_pct'] * 100:.1f}%"),
        ("Pts / Tiro", f"{summary['pps']:.2f}"),
    ]
    start_x = 14
    card_y = 40
    card_w = 34.4
    card_gap = 2.5
    for idx, (lbl, val) in enumerate(kpis):
        x = start_x + idx * (card_w + card_gap)
        pdf.set_fill_color(14, 18, 15)
        pdf.set_draw_color(255, 186, 73)
        pdf.rect(x, card_y, card_w, 19, style="FD")
        pdf.set_xy(x + 2, card_y + 2.5)
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(180, 188, 200)
        pdf.cell(card_w - 4, 4.5, _latin_safe(lbl), align="C")
        pdf.set_xy(x + 2, card_y + 9)
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(232, 235, 247)
        pdf.cell(card_w - 4, 7, _latin_safe(val), align="C")

    # Shot Chart PNG centered with safe spacing above Zone Splits Table
    chart_png = render_shot_chart_png(work, title=chart_title)
    chart_stream = io.BytesIO(chart_png)
    chart_y = 63
    chart_w = 112
    chart_x = (210 - chart_w) / 2
    img_info = pdf.image(chart_stream, x=chart_x, y=chart_y, w=chart_w)
    rendered_h = float(getattr(img_info, "rendered_height", 108.0))

    # Zone Splits Table positioned dynamically below the chart image
    zone_y = max(176.0, chart_y + rendered_h + 7.0)
    pdf.set_xy(14, zone_y)
    pdf.set_font("Helvetica", "B", 11.5)
    pdf.set_text_color(2, 4, 2)
    pdf.cell(0, 7, _latin_safe("Desglose de Eficiencia por Zona"), new_x="LMARGIN", new_y="NEXT")

    headers = ["Zona", "FGM", "FGA", "FG%", "eFG%", "PPS", "Share"]
    widths = [64, 18, 18, 20, 20, 20, 22]

    pdf.set_x(14)
    pdf.set_fill_color(2, 4, 2)
    pdf.set_text_color(255, 186, 73)
    pdf.set_font("Helvetica", "B", 8.5)
    for h, w in zip(headers, widths):
        pdf.cell(w, 7, _latin_safe(h), border=0, align="C" if h != "Zona" else "L", fill=True)
    pdf.ln()

    pdf.set_font("Helvetica", "", 8.5)
    for idx, row in enumerate(zones.itertuples(index=False)):
        pdf.set_x(14)
        fill = idx % 2 == 1
        pdf.set_fill_color(232, 235, 247)
        pdf.set_text_color(20, 24, 22)
        vals = [
            _latin_safe(row.shot_zone_basic),
            str(int(row.fgm)),
            str(int(row.fga)),
            f"{row.fg_pct * 100:.1f}%",
            f"{row.efg_pct * 100:.1f}%",
            f"{row.pps:.2f}",
            f"{row.shot_share * 100:.1f}%",
        ]
        for j, (v, w) in enumerate(zip(vals, widths)):
            pdf.cell(w, 6.5, v, border="B", align="L" if j == 0 else "C", fill=fill)
        pdf.ln()

    # Page 2: Recent Shot Log Table
    pdf.add_page()
    pdf.set_fill_color(2, 4, 2)
    pdf.rect(0, 0, 210, 18, style="F")
    pdf.set_xy(14, 5)
    pdf.set_font("Helvetica", "B", 11.5)
    pdf.set_text_color(255, 186, 73)
    page2_title = f"Planilla de Lanzamientos · {entity_name} ({season})"
    if single_game:
        page2_title += f" · {single_game}"
    page2_title += f" — Ultimos {min(len(work), max_shot_rows)} tiros"
    pdf.cell(0, 8, _latin_safe(page2_title))

    pdf.set_y(24)
    log_headers = ["Fecha", "Partido", "Q", "Reloj", "Jugador", "Accion", "Zona", "Dist.", "Res."]
    log_widths = [18, 19, 7, 12, 30, 38, 32, 12, 14]

    pdf.set_x(14)
    pdf.set_fill_color(2, 4, 2)
    pdf.set_text_color(232, 235, 247)
    pdf.set_font("Helvetica", "B", 7.5)
    for h, w in zip(log_headers, log_widths):
        pdf.cell(w, 6.5, _latin_safe(h), align="C" if h in {"Partido", "Q", "Reloj", "Dist.", "Res."} else "L", fill=True)
    pdf.ln()

    recent = work.sort_values(["game_date", "game_id", "period", "minutes_remaining"], ascending=[False, False, True, False]).head(max_shot_rows)
    pdf.set_font("Helvetica", "", 7.2)
    for idx, r in enumerate(recent.itertuples(index=False)):
        pdf.set_x(14)
        fill = idx % 2 == 1
        pdf.set_fill_color(238, 240, 248)
        pdf.set_text_color(20, 24, 22)
        clock = f"{int(r.minutes_remaining):02d}:{int(r.seconds_remaining):02d}"
        res_txt = "MADE" if int(r.shot_made_flag) == 1 else "MISS"
        matchup_txt = _format_matchup(getattr(r, "vtm", None), getattr(r, "htm", None))
        vals = [
            _latin_safe(_format_game_date(r.game_date)),
            _latin_safe(matchup_txt)[:12],
            f"Q{int(r.period)}",
            clock,
            _latin_safe(str(r.player_name))[:18],
            _latin_safe(str(r.action_type))[:23],
            _latin_safe(str(r.shot_zone_basic))[:19],
            f"{float(r.shot_distance):.0f} ft",
            res_txt,
        ]
        for j, (v, w) in enumerate(zip(vals, log_widths)):
            if j == 8:
                if res_txt == "MADE":
                    pdf.set_text_color(12, 145, 58)
                else:
                    pdf.set_text_color(210, 38, 0)
            else:
                pdf.set_text_color(20, 24, 22)
            pdf.cell(w, 5.6, v, border="B", align="C" if j in {1, 2, 3, 7, 8} else "L", fill=fill)
        pdf.ln()

    return bytes(pdf.output())
