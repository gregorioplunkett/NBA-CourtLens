"""Page 2: Play-by-Play Game Center & Lead Tracker."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import streamlit as st

from app.ui_helpers import (
    apply_custom_css,
    clear_all_caches,
    get_available_seasons_in_db,
    load_game_pbp,
    load_game_shots,
    load_games_list,
    render_page_banner,
)
from src.analytics.pbp_metrics import (
    compute_game_flow_summary,
    compute_quarter_scores,
    detect_scoring_runs,
    filter_pbp,
)
from src.data import etl
from src.viz.pbp_charts import plot_lead_tracker, plot_quarter_scoring
from src.viz.shot_charts import plot_shot_scatter

st.set_page_config(page_title="Play-by-Play Center | NBA CourtLens", page_icon="⏱️", layout="wide")
apply_custom_css()

render_page_banner(
    title="⏱️ Centro de Partido (Play-by-Play)",
    subtitle="Seguí la evolución del marcador minuto a minuto, detectá rachas decisivas, revisá los cuartos y explorá cada jugada y tiro del partido.",
    badge="Game Flow & Lead Tracker",
)

with st.sidebar:
    st.header("Selección de Partido")
    seasons = get_available_seasons_in_db()
    season = st.selectbox("Temporada", seasons, index=0)
    games_df = load_games_list(season)

    if games_df.empty:
        if st.button("Sincronizar calendario de temporada", type="primary", width="stretch"):
            with st.spinner(f"Descargando calendario {season}..."):
                n = etl.sync_season_games(season)
                clear_all_caches()
                st.success(f"Se indexaron {n} partidos.")
                st.rerun()
        st.stop()

    only_cached_pbp = st.checkbox("Solo partidos con PBP cacheado", value=bool((games_df["has_pbp"] == 1).any()))
    view_games = games_df[games_df["has_pbp"] == 1] if only_cached_pbp and (games_df["has_pbp"] == 1).any() else games_df

    game_labels = {}
    for r in view_games.itertuples(index=False):
        badge = "✓ " if r.has_pbp else ""
        home_abbr = r.home_team_abbr or "LOC"
        away_abbr = r.away_team_abbr or "VIS"
        score_str = f"{int(r.away_pts)}-{int(r.home_pts)}" if (r.home_pts is not None and r.away_pts is not None) else ""
        label = f"{badge}{r.game_date} · {away_abbr} @ {home_abbr} {score_str}".strip()
        game_labels[label] = r

    selected_game_label = st.selectbox("Elegir Partido", list(game_labels.keys()))
    game_row = game_labels[selected_game_label]
    game_id = str(game_row.game_id)
    home_label = str(game_row.home_team_abbr or "Local")
    away_label = str(game_row.away_team_abbr or "Visitante")

pbp_df = load_game_pbp(game_id)
game_shots = load_game_shots(game_id)

if pbp_df.empty:
    st.info(f"El Play-by-Play de **{selected_game_label}** todavía no está guardado localmente.")
    if st.button("Descargar Play-by-Play y Tiros del Partido", type="primary"):
        with st.spinner("Descargando jugadas y mapa de tiros desde NBA API..."):
            try:
                res = etl.sync_game_detail(game_id, season)
                clear_all_caches()
                st.success(f"Se descargaron {res['pbp_events']} jugadas y {res['shots']} tiros.")
                st.rerun()
            except Exception as exc:  # noqa: BLE001
                st.error(f"Error al descargar los datos del partido: {exc}")
    st.stop()

flow = compute_game_flow_summary(pbp_df)
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric(f"{away_label} @ {home_label}", f"{flow['final_away_score']} - {flow['final_home_score']}")
k2.metric(f"Máx. {home_label}", f"+{flow['max_home_lead']}")
k3.metric(f"Máx. {away_label}", f"+{flow['max_away_lead']}")
k4.metric("Cambios Líder", f"{flow['lead_changes']}")
k5.metric("Empates", f"{flow['times_tied']}")

st.plotly_chart(
    plot_lead_tracker(
        pbp_df,
        home_label=home_label,
        away_label=away_label,
        title=f"Lead Tracker · {away_label} @ {home_label} ({game_row.game_date})",
    ),
    use_container_width=True,
)

c_q, c_runs = st.columns([1.1, 1.0], gap="large")
with c_q:
    q_df = compute_quarter_scores(pbp_df)
    st.plotly_chart(plot_quarter_scoring(q_df, home_label=home_label, away_label=away_label), use_container_width=True)

with c_runs:
    st.subheader("Rachas Decisivas (≥ +8 pts)")
    runs_df = detect_scoring_runs(pbp_df, min_net_swing=8)
    if runs_df.empty:
        st.caption("No se detectaron rachas de +8 o más en ventanas de 4 minutos.")
    else:
        st.dataframe(
            runs_df.rename(
                columns={
                    "side": "Lado",
                    "period": "Q",
                    "start_clock": "Inicio",
                    "end_clock": "Fin",
                    "run_margin": "Parcial Neto",
                    "summary": "Racha",
                }
            ),
            width="stretch",
            hide_index=True,
        )

st.divider()
tab_pbp, tab_court = st.tabs(["📋 Registro Play-by-Play", "🏀 Mapa de Tiros del Partido"])

with tab_pbp:
    f1, f2, f3, f4 = st.columns(4)
    avail_periods = sorted(pbp_df["period"].unique().tolist())
    sel_periods = f1.multiselect("Cuarto", avail_periods, default=avail_periods)
    avail_events = sorted([e for e in pbp_df["event_type"].dropna().unique().tolist() if e])
    sel_events = f2.multiselect("Tipo de Evento", avail_events, default=[])
    tricodes = ["All"] + sorted([t for t in pbp_df["team_tricode"].dropna().unique().tolist() if t])
    sel_team = f3.selectbox("Equipo", tricodes, format_func=lambda x: "Todos" if x == "All" else x)
    search_q = f4.text_input("Buscar jugador / jugada", placeholder="ej: 3PT, Dunk, Curry...")

    filtered_pbp = filter_pbp(
        pbp_df,
        periods=sel_periods,
        event_types=sel_events if sel_events else None,
        team_tricode=sel_team,
        search_text=search_q,
    )
    st.caption(f"Mostrando {len(filtered_pbp):,} de {len(pbp_df):,} eventos")
    st.dataframe(
        filtered_pbp[
            ["period", "clock", "team_tricode", "event_type", "description", "away_score", "home_score", "score_margin"]
        ].rename(
            columns={
                "period": "Q",
                "clock": "Reloj",
                "team_tricode": "Equipo",
                "event_type": "Evento",
                "description": "Descripción de la jugada",
                "away_score": away_label,
                "home_score": home_label,
                "score_margin": "Dif.",
            }
        ),
        width="stretch",
        hide_index=True,
        height=420,
    )

with tab_court:
    if game_shots.empty:
        st.info("No hay coordenadas de tiro cacheadas para este partido.")
    else:
        sc1, sc2 = st.columns(2)
        team_names = ["Todos los equipos"] + sorted(game_shots["team_name"].dropna().unique().tolist())
        pick_team = sc1.selectbox("Filtrar por Equipo", team_names)
        pick_q = sc2.multiselect(
            "Filtrar por Cuarto",
            sorted(game_shots["period"].unique().tolist()),
            default=sorted(game_shots["period"].unique().tolist()),
        )
        sub_shots = game_shots[game_shots["period"].isin(pick_q)]
        if pick_team != "Todos los equipos":
            sub_shots = sub_shots[sub_shots["team_name"] == pick_team]
        st.plotly_chart(
            plot_shot_scatter(sub_shots, title=f"Tiros del Partido · {pick_team} ({len(sub_shots)} FGA)"),
            use_container_width=True,
        )
