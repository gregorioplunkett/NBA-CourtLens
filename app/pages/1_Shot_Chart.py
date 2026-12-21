"""Page 1: Interactive NBA Shot Chart Explorer."""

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
    get_all_players,
    get_all_teams,
    get_available_seasons_in_db,
    get_cached_players,
    load_player_shots,
    load_team_shots,
    render_page_banner,
)
from src.analytics.metrics import (
    compute_distance_profile,
    compute_shooting_summary,
    compute_zone_splits,
    filter_shots,
)
from src.data import db, etl
from src.viz.shot_charts import (
    plot_distance_distribution,
    plot_shot_density,
    plot_shot_scatter,
    plot_zone_efficiency_court,
)

st.set_page_config(page_title="Shot Chart Explorer | NBA CourtLens", page_icon="🎯", layout="wide")
apply_custom_css()

render_page_banner(
    title="🎯 Mapa de Tiros (Shot Chart)",
    subtitle="Analizá cada lanzamiento sobre la media cancha NBA: aciertos, densidad de tiro, zonas calientes y rendimiento en Clutch Time.",
    badge="Cancha Vectorial Interactiva",
)

with st.sidebar:
    st.header("Selección")
    entity_mode = st.radio("Analizar por", ["Jugador", "Equipo"], horizontal=True)
    seasons = get_available_seasons_in_db()
    season = st.selectbox("Temporada", seasons, index=0)

    selected_label = ""
    raw_shots = None
    auto_fetch_needed = False
    auto_fetch_kind = ""
    auto_fetch_id = 0

    if entity_mode == "Jugador":
        cached = get_cached_players(season)
        all_players = get_all_players()
        only_cached = st.checkbox("Solo jugadores cacheados", value=False)

        if only_cached and not cached.empty:
            opts = {f"{r.player_name} ({r.fga} FGA)": int(r.player_id) for r in cached.itertuples(index=False)}
            default_idx = 0
        else:
            cached_ids = set(cached["player_id"].astype(int).tolist()) if not cached.empty else set()
            opts = {}
            default_idx = 0
            for idx, r in enumerate(all_players.itertuples(index=False)):
                pid = int(r.player_id)
                tag = "✓" if pid in cached_ids else ("★" if r.is_active else "")
                lbl = f"{r.full_name} {tag}".strip()
                opts[lbl] = pid
                if r.full_name == "Stephen Curry":
                    default_idx = idx

        selected_label = st.selectbox("Jugador", list(opts.keys()), index=default_idx)
        player_id = opts[selected_label]
        raw_shots = load_player_shots(player_id, season)
        if raw_shots.empty and not db.is_synced("player_shots", player_id, season):
            auto_fetch_needed = True
            auto_fetch_kind = "player"
            auto_fetch_id = player_id
    else:
        teams_df = get_all_teams()
        opts = {f"{r.full_name} ({r.abbreviation})": int(r.team_id) for r in teams_df.itertuples(index=False)}
        selected_label = st.selectbox("Equipo", list(opts.keys()))
        team_id = opts[selected_label]
        raw_shots = load_team_shots(team_id, season)
        if raw_shots.empty and not db.is_synced("team_shots", team_id, season):
            auto_fetch_needed = True
            auto_fetch_kind = "team"
            auto_fetch_id = team_id

    st.divider()
    st.header("Filtros de Cancha")
    if raw_shots is not None and not raw_shots.empty:
        avail_periods = sorted(raw_shots["period"].unique().tolist())
        sel_periods = st.multiselect("Cuarto / Período", avail_periods, default=avail_periods)
        clutch_only = st.checkbox("Solo Clutch Time (Q4/OT ≤ 5:00)", value=False)
        shot_val_opts = st.multiselect("Valor del tiro", [2, 3], default=[2, 3], format_func=lambda v: f"{v}PT")
        avail_actions = sorted(raw_shots["action_category"].dropna().unique().tolist())
        sel_actions = st.multiselect("Tipo de lanzamiento", avail_actions, default=avail_actions)
        avail_zones = sorted(raw_shots["shot_zone_basic"].dropna().unique().tolist())
        sel_zones = st.multiselect("Zona de la cancha", avail_zones, default=avail_zones)
        max_dist = float(max(35, raw_shots["shot_distance"].max()))
        dist_range = st.slider("Distancia (pies)", 0.0, max_dist, (0.0, max_dist), step=1.0)
        made_filter = st.radio(
            "Resultado",
            ["All", "Made", "Missed"],
            format_func=lambda x: {"All": "Todos", "Made": "Convertidos", "Missed": "Fallados"}[x],
            horizontal=True,
        )
    else:
        sel_periods, clutch_only, shot_val_opts, sel_actions, sel_zones, dist_range, made_filter = (
            None, False, None, None, None, None, "All"
        )

if auto_fetch_needed:
    loader_slot = st.empty()
    loader_slot.markdown(
        f"""
        <div class="fetch-loader">
            <span class="fetch-ball">🏀</span>
            <div>
                <div style="color:#FFBA49; font-weight:500;">Obteniendo datos desde NBA Stats...</div>
                <div style="color:rgba(232,235,247,0.75); font-size:0.88rem;">
                    Descargando y guardando en caché local los tiros de <b>{selected_label}</b> ({season}).
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    try:
        if auto_fetch_kind == "player":
            etl.sync_player_shots(auto_fetch_id, season)
        else:
            etl.sync_team_shots(auto_fetch_id, season)
        clear_all_caches()
        loader_slot.empty()
        st.rerun()
    except Exception as exc:  # noqa: BLE001
        loader_slot.empty()
        st.error(f"No se pudieron obtener los datos desde NBA Stats: {exc}")
        st.stop()

if raw_shots is None or raw_shots.empty:
    st.warning(
        f"No se encontraron lanzamientos registrados para **{selected_label}** en la temporada **{season}**."
    )
    st.stop()

filtered = filter_shots(
    raw_shots,
    periods=sel_periods,
    shot_values=shot_val_opts,
    action_categories=sel_actions,
    zones=sel_zones,
    distance_range=dist_range,
    made_filter=made_filter,
    clutch_only=clutch_only,
)

summary = compute_shooting_summary(filtered)
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("FGM / FGA", f"{summary['fgm']} / {summary['fga']}")
k2.metric("FG%", f"{summary['fg_pct'] * 100:.1f}%")
k3.metric("3P%", f"{summary['fg3_pct'] * 100:.1f}%", delta=f"{summary['three_pt_rate'] * 100:.0f}% 3PA")
k4.metric("eFG%", f"{summary['efg_pct'] * 100:.1f}%")
k5.metric("Pts / Tiro", f"{summary['pps']:.2f}", delta=f"{summary['avg_distance']:.1f} ft")

tab_scatter, tab_density, tab_zones = st.tabs(
    ["📍 Mapa de Tiros", "🔥 Mapa de Calor (Densidad)", "📊 Eficiencia por Zona"]
)

with tab_scatter:
    st.plotly_chart(
        plot_shot_scatter(filtered, title=f"{selected_label} · {season} ({len(filtered)} tiros)"),
        use_container_width=True,
    )

with tab_density:
    st.plotly_chart(
        plot_shot_density(filtered, title=f"{selected_label} · Frecuencia de Tiro ({season})"),
        use_container_width=True,
    )

with tab_zones:
    st.plotly_chart(
        plot_zone_efficiency_court(filtered, title=f"{selected_label} · FG% y Volumen por Zona ({season})"),
        use_container_width=True,
    )

st.divider()
c_left, c_right = st.columns([1.15, 1.0], gap="large")

with c_left:
    dist_df = compute_distance_profile(filtered)
    st.plotly_chart(plot_distance_distribution(dist_df), use_container_width=True)

with c_right:
    st.subheader("Desglose por Zona")
    zone_df = compute_zone_splits(filtered)
    if not zone_df.empty:
        display_z = zone_df.copy()
        display_z["FG%"] = (display_z["fg_pct"] * 100).map("{:.1f}%".format)
        display_z["eFG%"] = (display_z["efg_pct"] * 100).map("{:.1f}%".format)
        display_z["Share"] = (display_z["shot_share"] * 100).map("{:.1f}%".format)
        display_z["PPS"] = display_z["pps"].map("{:.2f}".format)
        st.dataframe(
            display_z.rename(columns={"shot_zone_basic": "Zona", "fga": "FGA", "fgm": "FGM"})[
                ["Zona", "FGM", "FGA", "FG%", "eFG%", "PPS", "Share"]
            ],
            width="stretch",
            hide_index=True,
        )
