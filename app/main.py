"""NBA CourtLens — Main Entrypoint & Data Hub."""

from __future__ import annotations

import re
import sys
from pathlib import Path

_ROOT = str(Path(__file__).resolve().parent.parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import streamlit as st

from app.ui_helpers import (
    apply_custom_css,
    clear_all_caches,
    ensure_db_ready,
    get_all_players,
    get_all_teams,
    get_available_seasons_in_db,
    get_cached_players,
    get_db_counts,
    load_player_shots,
    load_team_shots,
    render_home_hero,
)
from src.data import db, etl
from src.viz.report_pdf import generate_shots_csv_bytes, generate_shots_pdf_bytes

st.set_page_config(
    page_title="NBA CourtLens | Analítica de Tiros y Play-by-Play",
    page_icon="🏀",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_custom_css()
ensure_db_ready()


def _safe_slug(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", name).strip("_").lower()


@st.cache_data(ttl=300, show_spinner=False)
def _cached_player_pdf(player_id: int, entity_name: str, season: str) -> bytes:
    df = load_player_shots(player_id, season)
    return generate_shots_pdf_bytes(df, entity_name=entity_name, season=season, entity_type="Jugador")


@st.cache_data(ttl=300, show_spinner=False)
def _cached_team_pdf(team_id: int, entity_name: str, season: str) -> bytes:
    df = load_team_shots(team_id, season)
    return generate_shots_pdf_bytes(df, entity_name=entity_name, season=season, entity_type="Equipo")


counts = get_db_counts()
seasons = get_available_seasons_in_db()
active_season = seasons[0] if seasons else "2026-27"

render_home_hero(
    season=active_season,
    total_shots=counts["shots"],
    total_games=counts["games"],
)

# Persistent feedback from the last sync action across st.rerun()
if "sync_feedback" in st.session_state:
    level, msg = st.session_state.pop("sync_feedback")
    if level == "success":
        st.success(msg)
    elif level == "warning":
        st.warning(msg)
    else:
        st.error(msg)

# Arena Scoreboard KPIs
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Equipos", f"{counts['teams']:,}")
c2.metric("Jugadores", f"{counts['players']:,}")
c3.metric("Partidos", f"{counts['games']:,}")
c4.metric("Tiros", f"{counts['shots']:,}")
c5.metric("Play-by-Play", f"{counts['play_by_play']:,}")

st.markdown("<br>", unsafe_allow_html=True)
st.subheader("Explorá la cancha")

# Interactive 4-module court cards
m1, m2, m3, m4 = st.columns(4, gap="medium")
with m1:
    st.markdown(
        """
        <div class="nav-card">
            <div class="nav-card-title">🎯 Mapa de Tiros</div>
            <p class="nav-card-desc">Aciertos, mapas de calor y zonas calientes sobre media cancha NBA vectorial con filtro de Clutch Time.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.page_link("pages/1_Shot_Chart.py", label="Abrir Shot Chart", width="stretch")

with m2:
    st.markdown(
        """
        <div class="nav-card">
            <div class="nav-card-title">⏱️ Centro de Partido</div>
            <p class="nav-card-desc">Lead Tracker minuto a minuto, parciales por cuarto, rachas de puntos y tabla jugada a jugada.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.page_link("pages/2_Play_by_Play.py", label="Abrir Play-by-Play", width="stretch")

with m3:
    st.markdown(
        """
        <div class="nav-card">
            <div class="nav-card-title">⚔️ Duelo Cara a Cara</div>
            <p class="nav-card-desc">Enfrentá dos estrellas o dos equipos con canchas en paralelo, deltas de eFG% y barras por zona.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.page_link("pages/3_Head_to_Head.py", label="Comparar Jugadores", width="stretch")

with m4:
    st.markdown(
        """
        <div class="nav-card">
            <div class="nav-card-title">🧠 Laboratorio xFG%</div>
            <p class="nav-card-desc">Modelos de Regresión Logística y Random Forest para medir calidad de tiro y Shot Making Over Expected.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.page_link("pages/4_Shot_Quality.py", label="Abrir Lab xFG%", width="stretch")

st.divider()

col_left, col_right = st.columns([1.15, 1.05], gap="large")

with col_left:
    cached_players = get_cached_players(active_season)
    cached_teams = db.query_df(
        """
        SELECT team_id, team_name AS Equipo, COUNT(*) AS "Tiros (FGA)"
        FROM shots
        WHERE season = ?
        GROUP BY team_id, team_name
        ORDER BY "Tiros (FGA)" DESC
        """,
        (active_season,),
    )

    st.subheader(f"Datos listos en SQLite ({active_season})")
    tab_p, tab_t = st.tabs([f"Jugadores ({len(cached_players)})", f"Equipos ({len(cached_teams)})"])
    with tab_p:
        if cached_players.empty:
            st.caption("Todavía no hay jugadores cacheados en esta temporada.")
        else:
            st.dataframe(
                cached_players.rename(columns={"player_name": "Jugador", "fga": "Tiros (FGA)"})[
                    ["Jugador", "Tiros (FGA)"]
                ],
                width="stretch",
                hide_index=True,
                height=340,
            )
    with tab_t:
        if cached_teams.empty:
            st.caption("Todavía no hay equipos cacheados en esta temporada.")
        else:
            st.dataframe(
                cached_teams[["Equipo", "Tiros (FGA)"]],
                width="stretch",
                hide_index=True,
                height=340,
            )

with col_right:
    st.subheader("Sincronizar y Exportar Planillas")
    st.caption(
        "Sincronizá cualquier jugador o equipo en SQLite y descargá su planilla completa de tiros en PDF o CSV."
    )

    selected_season = st.selectbox("Temporada", seasons, index=0, key="home_season")

    # --- PLAYER SYNC & EXPORT ---
    players_df = get_all_players()
    if not players_df.empty:
        cached_ids = set(cached_players["player_id"].astype(int).tolist()) if not cached_players.empty else set()
        player_options: dict[str, tuple[int, str]] = {}
        default_p_idx = 0
        for idx, r in enumerate(players_df.itertuples(index=False)):
            pid = int(r.player_id)
            tag = "✓ En DB" if pid in cached_ids else ("Activo" if r.is_active else "Histórico")
            lbl = f"{r.full_name} ({tag})"
            player_options[lbl] = (pid, str(r.full_name))
            if r.full_name == "Stephen Curry":
                default_p_idx = idx

        chosen_player_label = st.selectbox(
            "Jugador",
            list(player_options.keys()),
            index=default_p_idx,
            help="Escribí para buscar cualquier jugador NBA (los marcados con '✓ En DB' ya tienen planilla lista).",
        )
        pid, player_clean_name = player_options[chosen_player_label]

        if st.button("Sincronizar jugador en DB", type="primary", width="stretch"):
            with st.spinner(f"Sincronizando tiros de {player_clean_name} ({selected_season})..."):
                try:
                    n = etl.sync_player_shots(pid, selected_season, force=True)
                    clear_all_caches()
                    if n == 0:
                        st.session_state["sync_feedback"] = (
                            "warning",
                            f"Se encontraron 0 tiros para {player_clean_name} en {selected_season}.",
                        )
                    else:
                        st.session_state["sync_feedback"] = (
                            "success",
                            f"¡Listo! Se guardaron {n:,} tiros de {player_clean_name} ({selected_season}) en SQLite.",
                        )
                    st.rerun()
                except Exception as exc:  # noqa: BLE001
                    st.error(f"Error al sincronizar jugador: {exc}")

        p_shots = load_player_shots(pid, selected_season)
        if not p_shots.empty:
            dl_p1, dl_p2 = st.columns(2)
            p_slug = f"{_safe_slug(player_clean_name)}_{selected_season}"
            with dl_p1:
                st.download_button(
                    label=f"📄 Planilla PDF ({len(p_shots)} tiros)",
                    data=_cached_player_pdf(pid, player_clean_name, selected_season),
                    file_name=f"shot_report_{p_slug}.pdf",
                    mime="application/pdf",
                    width="stretch",
                    key=f"dl_pdf_player_{pid}_{selected_season}",
                )
            with dl_p2:
                st.download_button(
                    label="📊 Planilla CSV",
                    data=generate_shots_csv_bytes(p_shots),
                    file_name=f"shots_{p_slug}.csv",
                    mime="text/csv",
                    width="stretch",
                    key=f"dl_csv_player_{pid}_{selected_season}",
                )
        else:
            st.caption("Sincronizá este jugador en la DB para habilitar la descarga de su planilla PDF y CSV.")

    st.divider()

    # --- TEAM SYNC & EXPORT ---
    teams_df = get_all_teams()
    if not teams_df.empty:
        cached_team_ids = set(cached_teams["team_id"].dropna().astype(int).tolist()) if not cached_teams.empty else set()
        team_options: dict[str, tuple[int, str]] = {}
        default_t_idx = 0
        for idx, r in enumerate(teams_df.itertuples(index=False)):
            tid = int(r.team_id)
            tag = " · ✓ En DB" if tid in cached_team_ids else ""
            lbl = f"{r.full_name} ({r.abbreviation}){tag}"
            team_options[lbl] = (tid, str(r.full_name))
            if tid in cached_team_ids and default_t_idx == 0:
                default_t_idx = idx

        chosen_team_label = st.selectbox("Equipo", list(team_options.keys()), index=default_t_idx)
        tid, team_clean_name = team_options[chosen_team_label]

        if st.button("Sincronizar equipo en DB", type="primary", width="stretch"):
            with st.spinner(f"Sincronizando tiros de {team_clean_name} ({selected_season})..."):
                try:
                    n = etl.sync_team_shots(tid, selected_season, force=True)
                    clear_all_caches()
                    if n == 0:
                        st.session_state["sync_feedback"] = (
                            "warning",
                            f"Se encontraron 0 tiros para {team_clean_name} en {selected_season}.",
                        )
                    else:
                        st.session_state["sync_feedback"] = (
                            "success",
                            f"¡Listo! Se guardaron {n:,} tiros de {team_clean_name} ({selected_season}) en SQLite.",
                        )
                    st.rerun()
                except Exception as exc:  # noqa: BLE001
                    st.error(f"Error al sincronizar equipo: {exc}")

        t_shots = load_team_shots(tid, selected_season)
        if not t_shots.empty:
            dl_t1, dl_t2 = st.columns(2)
            t_slug = f"{_safe_slug(team_clean_name)}_{selected_season}"
            with dl_t1:
                st.download_button(
                    label=f"📄 Planilla PDF ({len(t_shots)} tiros)",
                    data=_cached_team_pdf(tid, team_clean_name, selected_season),
                    file_name=f"shot_report_{t_slug}.pdf",
                    mime="application/pdf",
                    width="stretch",
                    key=f"dl_pdf_team_{tid}_{selected_season}",
                )
            with dl_t2:
                st.download_button(
                    label="📊 Planilla CSV",
                    data=generate_shots_csv_bytes(t_shots),
                    file_name=f"shots_{t_slug}.csv",
                    mime="text/csv",
                    width="stretch",
                    key=f"dl_csv_team_{tid}_{selected_season}",
                )
        else:
            st.caption("Sincronizá este equipo en la DB para habilitar la descarga de su planilla PDF y CSV.")
