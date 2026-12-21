"""Page 3: Head-to-Head Player or Team Comparison."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import pandas as pd
import streamlit as st

from app.ui_helpers import (
    apply_custom_css,
    get_all_teams,
    get_available_seasons_in_db,
    get_cached_players,
    load_player_shots,
    load_team_shots,
    render_page_banner,
)
from src.analytics.metrics import compute_shooting_summary, compute_zone_splits
from src.viz.shot_charts import (
    plot_shot_density,
    plot_shot_scatter,
    plot_zone_comparison_bar,
    plot_zone_efficiency_court,
)

st.set_page_config(page_title="Duelo Cara a Cara | NBA CourtLens", page_icon="⚔️", layout="wide")
apply_custom_css()

render_page_banner(
    title="⚔️ Duelo Cara a Cara (Head-to-Head)",
    subtitle="Enfrentá los mapas de tiro, zonas de dominio y eficiencia real de dos jugadores o dos equipos en paralelo.",
    badge="Comparador 1 vs 1",
)

seasons = get_available_seasons_in_db()
top1, top2, top3 = st.columns([1, 1, 1])
season = top1.selectbox("Temporada", seasons, index=0)
mode = top2.radio("Comparar", ["Jugadores", "Equipos"], horizontal=True)
chart_style = top3.selectbox("Estilo de Cancha", ["Tiros (Convertidos/Fallados)", "Mapa de Calor", "Eficiencia por Zona"])

if mode == "Jugadores":
    cached_p = get_cached_players(season)
    if len(cached_p) < 2:
        st.warning("Descargá al menos 2 jugadores en la página principal para usar el comparador.")
        st.stop()
    p_opts = {f"{r.player_name} ({r.fga} FGA)": int(r.player_id) for r in cached_p.itertuples(index=False)}
    names = list(p_opts.keys())
    c_sel_a, c_sel_b = st.columns(2)
    label_a = c_sel_a.selectbox("Jugador A", names, index=0)
    label_b = c_sel_b.selectbox("Jugador B", names, index=min(1, len(names) - 1))

    shots_a = load_player_shots(p_opts[label_a], season)
    shots_b = load_player_shots(p_opts[label_b], season)
    short_a = label_a.split(" (")[0]
    short_b = label_b.split(" (")[0]
else:
    teams_df = get_all_teams()
    t_opts = {f"{r.full_name} ({r.abbreviation})": int(r.team_id) for r in teams_df.itertuples(index=False)}
    names = list(t_opts.keys())
    c_sel_a, c_sel_b = st.columns(2)
    label_a = c_sel_a.selectbox("Equipo A", names, index=0)
    label_b = c_sel_b.selectbox("Equipo B", names, index=min(1, len(names) - 1))

    shots_a = load_team_shots(t_opts[label_a], season)
    shots_b = load_team_shots(t_opts[label_b], season)
    short_a = label_a
    short_b = label_b

if shots_a.empty or shots_b.empty:
    st.info("Uno de los perfiles elegidos todavía no tiene tiros cacheados. Descargalo desde el Home o Shot Chart.")
    st.stop()

sum_a = compute_shooting_summary(shots_a)
sum_b = compute_shooting_summary(shots_b)


def _render_court(df: pd.DataFrame, title: str):
    if chart_style == "Mapa de Calor":
        return plot_shot_density(df, title=title, height=490)
    if chart_style == "Eficiencia por Zona":
        return plot_zone_efficiency_court(df, title=title, height=490)
    return plot_shot_scatter(df, title=title, height=490)


col_a, col_b = st.columns(2, gap="large")
with col_a:
    m1, m2, m3 = st.columns(3)
    m1.metric("FG%", f"{sum_a['fg_pct']*100:.1f}%", delta=f"{(sum_a['fg_pct']-sum_b['fg_pct'])*100:+.1f}%")
    m2.metric("eFG%", f"{sum_a['efg_pct']*100:.1f}%", delta=f"{(sum_a['efg_pct']-sum_b['efg_pct'])*100:+.1f}%")
    m3.metric("PPS", f"{sum_a['pps']:.2f}", delta=f"{sum_a['pps']-sum_b['pps']:+.2f}")
    st.plotly_chart(_render_court(shots_a, f"{short_a} ({sum_a['fga']} FGA)"), use_container_width=True)

with col_b:
    m1, m2, m3 = st.columns(3)
    m1.metric("FG%", f"{sum_b['fg_pct']*100:.1f}%", delta=f"{(sum_b['fg_pct']-sum_a['fg_pct'])*100:+.1f}%")
    m2.metric("eFG%", f"{sum_b['efg_pct']*100:.1f}%", delta=f"{(sum_b['efg_pct']-sum_a['efg_pct'])*100:+.1f}%")
    m3.metric("PPS", f"{sum_b['pps']:.2f}", delta=f"{sum_b['pps']-sum_a['pps']:+.2f}")
    st.plotly_chart(_render_court(shots_b, f"{short_b} ({sum_b['fga']} FGA)"), use_container_width=True)

st.divider()
zones_a = compute_zone_splits(shots_a)
zones_b = compute_zone_splits(shots_b)
st.plotly_chart(
    plot_zone_comparison_bar(zones_a, short_a, zones_b, short_b, metric="efg_pct"),
    use_container_width=True,
)

comp_table = pd.DataFrame(
    [
        {"Métrica": "Tiros Intentados (FGA)", short_a: sum_a["fga"], short_b: sum_b["fga"]},
        {"Métrica": "FG%", short_a: f"{sum_a['fg_pct']*100:.1f}%", short_b: f"{sum_b['fg_pct']*100:.1f}%"},
        {"Métrica": "2P%", short_a: f"{sum_a['fg2_pct']*100:.1f}%", short_b: f"{sum_b['fg2_pct']*100:.1f}%"},
        {"Métrica": "3P%", short_a: f"{sum_a['fg3_pct']*100:.1f}%", short_b: f"{sum_b['fg3_pct']*100:.1f}%"},
        {"Métrica": "eFG%", short_a: f"{sum_a['efg_pct']*100:.1f}%", short_b: f"{sum_b['efg_pct']*100:.1f}%"},
        {"Métrica": "Puntos por Tiro (PPS)", short_a: f"{sum_a['pps']:.2f}", short_b: f"{sum_b['pps']:.2f}"},
        {"Métrica": "Tasa de Triples (3PA%)", short_a: f"{sum_a['three_pt_rate']*100:.1f}%", short_b: f"{sum_b['three_pt_rate']*100:.1f}%"},
        {"Métrica": "Distancia Promedio (ft)", short_a: f"{sum_a['avg_distance']:.1f}", short_b: f"{sum_b['avg_distance']:.1f}"},
    ]
)
st.dataframe(comp_table, width="stretch", hide_index=True)
